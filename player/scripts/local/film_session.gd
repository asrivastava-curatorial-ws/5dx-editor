class_name FilmSession
extends RefCounted
## Plays a film of this device (not one of the theatre's): opens it with the first backend that shows
## it, and does what the viewer's buttons say.

signal changed  # another film, another state, another layout
signal failed(message: String)

const RESUME_AFTER_S := 20.0  # a film left before that starts from the beginning ...
const RESUME_BEFORE_END_S := 20.0  # ... and so does one that was as good as over
const CLOSED := "closed"
const OPENING := "opening"
const PLAYING := "playing"
const PAUSED := "paused"
const ENDED := "ended"

var film: Film = null
var backend: VideoBackend = null
var state := CLOSED
var loop := true
var volume := 1.0
var muted := false
var error_message := ""
var preference := "auto"
var device := {}
var _factory: Callable
var _left: Array[String] = []  # backends still to be tried
var _start_at := 0.0
var _play_when_ready := true
var _visible := true


## factory: kind of backend -> VideoBackend, added to the scene. with: VideoFormat.device().
func _init(factory: Callable, with: Dictionary, video_backend: String) -> void:
	_factory = factory
	device = with
	preference = video_backend


func is_open() -> bool:
	return state != CLOSED


func is_playing() -> bool:
	return state == PLAYING


## Opens a film and plays it. from_s: where to start.
func open(new_film: Film, from_s: float = 0.0, play_it: bool = true) -> void:
	close()
	film = new_film
	error_message = ""
	_start_at = from_s
	_play_when_ready = play_it
	var choice := VideoFormat.candidates(preference, film.projection, film.stereo, film.container(), device)
	_left.assign(choice["backends"])
	if _left.is_empty():
		_give_up(str(choice["reason"]))
		return
	state = OPENING
	_try_next("")
	changed.emit()


## Where a film would go on: where it was left, unless that is near its start or its end.
static func resume_position(of: Film) -> float:
	var length := of.duration_s()
	if of.position_s < RESUME_AFTER_S or (length > 0.0 and of.position_s > length - RESUME_BEFORE_END_S):
		return 0.0
	return of.position_s


func close() -> void:
	if film != null and state in [PLAYING, PAUSED, ENDED]:
		film.position_s = 0.0 if state == ENDED else position()
	_drop_backend()
	if state == CLOSED:
		return
	state = CLOSED
	changed.emit()


func play() -> void:
	if state == OPENING:
		_play_when_ready = true
	elif state in [PAUSED, ENDED]:
		if state == ENDED:
			backend.seek(0.0)
		backend.play()
		state = PLAYING
		changed.emit()


func pause() -> void:
	if state == OPENING:
		_play_when_ready = false
	elif state == PLAYING:
		backend.pause()
		state = PAUSED
		changed.emit()


func toggle() -> void:
	if state == PLAYING or (state == OPENING and _play_when_ready):
		pause()
	else:
		play()


func seek(position_s: float) -> void:
	if backend == null or not state in [PLAYING, PAUSED, ENDED]:
		return
	var target := clampf(position_s, 0.0, maxf(duration() - 0.05, 0.0))
	backend.seek(target)
	if state == ENDED:
		state = PAUSED
		changed.emit()


func seek_by(seconds: float) -> void:
	seek(position() + seconds)


func position() -> float:
	if state == OPENING:
		return _start_at
	return backend.get_position() if backend != null else 0.0


func duration() -> float:
	var length := backend.get_duration() if backend != null else 0.0
	return length if length > 0.0 or film == null else film.duration_s()


## The film is being opened, or waits for its picture after a jump.
func is_waiting() -> bool:
	return state == OPENING or (backend != null and backend.is_waiting())


func set_volume(new_volume: float) -> void:
	volume = clampf(new_volume, 0.0, 1.0)
	muted = muted and is_zero_approx(volume)
	_apply_volume()


func set_muted(on: bool) -> void:
	muted = on
	_apply_volume()


func set_loop(on: bool) -> void:
	loop = on
	if backend != null and not backend.set_loop(on):
		_reopen()
	changed.emit()


## The viewer says how the film is shown. It is remembered with the film.
func set_layout(projection: String, stereo: String, swap_eyes: bool) -> void:
	if film == null:
		return
	film.choose(projection, stereo, swap_eyes)
	_show_layout()


func guess_layout() -> void:
	if film != null:
		film.guess()
		_show_layout()


func set_visible(on: bool) -> void:
	_visible = on
	if backend != null:
		backend.set_video_visible(on)


## Call every frame.
func process() -> void:
	if backend == null:
		return
	match state:
		OPENING:
			match backend.open_state():
				"ready":
					_begin()
				"error", "closed":
					_try_next(backend.error_message)
		PLAYING:
			if backend.open_state() == "error":
				_start_at = position()
				state = OPENING
				_try_next(backend.error_message)
			elif not backend.is_playing() and not loop and backend.get_position() >= duration() - 0.5:
				state = ENDED
				changed.emit()


func info() -> Dictionary:
	return backend.info() if backend != null else {}


func _begin() -> void:
	backend.set_video_visible(_visible)
	_apply_volume()
	if _start_at > 0.0:
		backend.seek(_start_at)
	if _play_when_ready:
		backend.play()
	state = PLAYING if _play_when_ready else PAUSED
	var facts := backend.info()
	print("%s: %s, %s, %s" % [
		film.title, VideoFormat.label(film.projection, film.stereo), facts.get("decoder", backend.kind()),
		facts.get("picture", "")])
	changed.emit()


func _apply_volume() -> void:
	if backend != null:
		backend.set_volume(0.0 if muted else volume)


func _show_layout() -> void:
	if backend != null and not backend.set_layout(film.projection, film.stereo, film.swap_eyes):
		_reopen()
	changed.emit()


func _reopen() -> void:
	open(film, position(), state != PAUSED)


## The next backend, or the end of the attempts.
func _try_next(why: String) -> void:
	if not why.is_empty():
		error_message = why
		push_warning(why)
	_drop_backend()
	while not _left.is_empty():
		var kind: String = _left.pop_front()
		backend = _factory.call(kind)
		if backend == null:
			continue
		backend.wait_for_picture = true
		var problem := backend.open(film.path, film.asset(loop))
		if problem.is_empty():
			return
		error_message = problem
		push_warning(problem)
		_drop_backend()
	_give_up(error_message)


func _give_up(message: String) -> void:
	_drop_backend()
	error_message = message if not message.is_empty() else "this film cannot be played here"
	state = CLOSED
	failed.emit(error_message)
	changed.emit()


func _drop_backend() -> void:
	if backend != null:
		backend.dispose()
		backend = null
