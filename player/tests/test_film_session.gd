extends "res://tests/test_suite.gd"
## A film of this device from opening to its end, with a simulated decoder: which way of playing is
## taken, what the buttons do, where a film goes on.

const FakeBackend := preload("res://tests/fake_backend.gd")

var fake: FakeBackend = FakeBackend.new()
var made: Array[String] = []
var messages: Array[String] = []


func cleanup() -> void:
	fake.free()


func _make(kind: String) -> VideoBackend:
	made.append(kind)
	fake.kind_name = kind
	return fake


func _session(with: Dictionary) -> FilmSession:
	var session := FilmSession.new(_make, with, "auto")
	session.failed.connect(func(message: String) -> void: messages.append(message))
	session.loop = false
	return session


func _film(name: String, stereo: String = "mono") -> Film:
	var film := Film.new("/films/" + name)
	film.choose("360", stereo, false)
	film.info = {"duration_s": 30.0}
	return film


func _run(session: FilmSession, seconds: float) -> void:
	for i in int(seconds / 0.05):
		fake.now += 0.05
		session.process()


func test_a_film_from_start_to_end() -> void:
	var session := _session({"ffmpeg": true})
	session.open(_film("a.mp4"))
	check_eq(made, ["ffmpeg"], "a PC plays it with FFmpeg")
	check(session.is_open() and session.is_waiting(), "opening")
	_run(session, 2.0)
	check(session.is_playing() and fake.visible_video, "playing")
	check_near(session.position(), 1.9, 0.12, "it runs")
	session.toggle()
	check(not session.is_playing() and not fake.playing, "held")
	session.seek_by(10.0)
	check_near(session.position(), 11.9, 0.12, "ten seconds on")
	session.toggle()
	_run(session, 1.0)
	check_near(session.position(), 12.7, 0.2, "and on it goes")
	session.set_volume(0.5)
	check_near(fake.volume, 0.5, 1e-9, "volume")
	session.set_muted(true)
	check_near(fake.volume, 0.0, 1e-9, "silent")
	_run(session, 20.0)
	check_eq(session.state, FilmSession.ENDED, "the end")
	session.play()
	_run(session, 0.5)
	check(session.is_playing() and session.position() < 1.0, "again from its start")
	session.close()
	check(not session.is_open() and fake.disposed > 0, "closed")


func test_again_and_again() -> void:
	var session := _session({"ffmpeg": true})
	session.open(_film("a.mp4"))
	_run(session, 1.0)
	session.set_loop(true)
	_run(session, 40.0)
	check(session.is_playing(), "a film that starts over does not end")


func test_it_goes_on_where_it_was_left() -> void:
	var film := _film("a.mp4")
	film.info["duration_s"] = 600.0
	fake.duration = 600.0
	var session := _session({"ffmpeg": true})
	session.open(film)
	_run(session, 1.0)
	session.seek(300.0)
	_run(session, 1.0)
	session.close()
	check_near(film.position_s, 300.8, 0.3, "the place is kept with the film")
	check_near(FilmSession.resume_position(film), film.position_s, 1e-9, "there it goes on")
	film.position_s = 5.0
	check_near(FilmSession.resume_position(film), 0.0, 1e-9, "hardly begun: from the start")
	film.position_s = 590.0
	check_near(FilmSession.resume_position(film), 0.0, 1e-9, "as good as over: from the start")


func test_the_next_way_is_tried() -> void:
	fake.refuses = ["texture"]
	var session := _session({"android": true, "layers": true})
	session.open(_film("a.mp4"))
	_run(session, 0.5)
	check_eq(made, ["texture", "compositor"], "OpenXR's layer after the picture of the player's own failed")
	check(session.is_playing(), "and it plays")
	made.clear()
	session.open(_film("b.mp4", "sbs"))
	check(not session.is_open(), "a 3D film has no second way")
	check_eq(messages.size(), 1, "the viewer is told once")
	check(messages[0].contains("does not like"), "why: %s" % messages[0])


func test_a_film_nothing_can_play() -> void:
	var session := _session({"ffmpeg": false, "android": false, "layers": false})
	session.open(_film("a.mp4"))
	check(not session.is_open() and messages.size() == 1 and messages[0].contains("FFmpeg program"), "says why")


func test_another_layout_while_it_plays() -> void:
	var session := _session({"ffmpeg": true})
	var film := _film("a.mp4")
	session.open(film)
	_run(session, 5.0)
	session.set_layout("180", "sbs", true)
	check_eq([film.projection, film.stereo, film.swap_eyes, film.chosen], ["180", "sbs", true, true], "kept with the film")
	check_eq(fake.opened, 1, "without a new start")
	fake.keeps_layout = false
	session.set_layout("360", "ou", false)
	_run(session, 0.5)
	check_eq(fake.opened, 2, "a backend that cannot do that opens the film again")
	check(session.is_playing() and session.position() > 4.5, "at the same place")
