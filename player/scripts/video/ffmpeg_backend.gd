class_name FfmpegBackend
extends VideoBackend
## Plays a film on a PC through the FFmpeg program: every layout, nearly every film.
##
## The film runs on a clock of its own (this computer's, times the playback rate); pictures and sound
## follow it: the picture due now is shown, late ones are skipped, and the sound card, whose clock is
## never exactly the computer's, is kept in step by playing up to 1 % faster or slower. A jump starts
## FFmpeg again at the new place. A film that repeats has its next round started in time, so there is
## no gap. If this computer cannot keep up, the picture is made smaller, step by step.
##
## Times: "running time" goes on through the rounds of a repeating film; a round knows from which
## running time it shows which part of the film.

const NEXT_ROUND_S := 2.5  # how early a repeating film's next round is started
const SOUND_BUFFER_S := 0.25
const OUT_OF_STEP_S := 0.12  # sound further away than this is set right with a jump, else by its speed
const SOUND_PULL := 0.01
const READY_TIMEOUT_MS := 20000
const WAIT_LIMIT_MS := 6000
const SKIP_AHEAD_S := 1.5  # a jump this short is not worth a new start: the pictures between are dropped
const SIZE_STEP := 0.75
const SMALLEST_WIDTH := 1280
const JUDGE_S := 4.0


## A stretch of the film: from start_s at running time from_r to the film's end at to_r.
class FilmRound:
	extends RefCounted
	var feed: FfmpegFeed
	var from_r := 0.0
	var to_r := 0.0

	func film_time(running: float) -> float:
		return feed.start_s + (running - from_r)


var cfg: AppConfig
var program := ""
var rig := VideoScreen.new()
var _speaker := AudioStreamPlayer.new()
var _generator := AudioStreamGenerator.new()
var _sound: AudioStreamGeneratorPlayback = null
var _sound_room := 0  # samples the empty sound buffer takes
var _sound_r := 0.0  # running time of the next sample to hand over
var _path := ""
var _film := {}
var _size := Vector2i.ZERO
var _length := 0.0
var _state := "closed"
var _playing := false
var _waiting := false
var _ended := false
var _visible := false
var _loop := true
var _rate := 1.0
var _volume := 1.0
var _hardware := false
var _running := 0.0  # running time at _clock_usec
var _clock_usec := 0
var _rounds: Array[FilmRound] = []
var _retired: Array[FfmpegFeed] = []
var _tex_y: ImageTexture = null
var _tex_uv: ImageTexture = null
var _shown_time := -1.0
var _since_msec := 0
var _judged_usec := 0
var _due := 0
var _late := 0
var _note := ""


func setup(config: AppConfig, xr_origin: Node3D, xr_camera: Node3D, ffmpeg: String) -> void:
	cfg = config
	program = ffmpeg
	name = "FfmpegBackend"
	rig.setup(config, xr_camera, VideoScreen.SHADER_NV12)
	xr_origin.add_child(rig)
	_generator.mix_rate = FfmpegFeed.SOUND_RATE
	_generator.buffer_length = SOUND_BUFFER_S
	_speaker.name = "Speaker"
	_speaker.stream = _generator
	add_child(_speaker)


func kind() -> String:
	return VideoFormat.BACKEND_FFMPEG


func open(path: String, new_asset: Dictionary) -> String:
	close()
	if not FileAccess.file_exists(path):
		return "video file missing: %s" % path
	var known: Variant = new_asset.get("film")
	_film = (known as Dictionary).duplicate() if typeof(known) == TYPE_DICTIONARY else {}
	if not bool(_film.get("ok", false)):
		_film = FfmpegTool.look_at_film(program, path)
	if not bool(_film.get("ok", false)):
		return "FFmpeg cannot read %s: %s" % [path.get_file(), str(_film.get("error", ""))]
	asset = new_asset
	_path = path
	_length = float(_film["duration_s"])
	if _length <= 0.0:
		_length = float(new_asset.get("duration_s", 0.0))
	elif float(new_asset.get("duration_s", 0.0)) > 0.0:
		_length = float(new_asset["duration_s"])  # the theatre's word: all players come round together
	_loop = bool(new_asset.get("loop", true)) and _length > 0.0
	_size = _fitting_size(Vector2i(int(_film["width"]), int(_film["height"])), cfg.max_picture_width)
	_hardware = _wants_hardware()
	_note = ""
	rig.configure(new_asset, Vector2i(int(_film["width"]), int(_film["height"])))
	var weights: Vector2 = FfmpegTool.LUMA_WEIGHTS.get(_film["matrix"], FfmpegTool.LUMA_WEIGHTS["bt709"])
	rig.material.set_shader_parameter("luma_weights", weights)
	rig.material.set_shader_parameter("full_range", false)  # FFmpeg is asked for 16-235 whatever the film has
	_rate = 1.0
	_state = "loading"
	_since_msec = Time.get_ticks_msec()
	_begin(0.0)
	return ""


func open_state() -> String:
	return _state


func close() -> void:
	_speaker.stop()
	_sound = null
	for film_round in _rounds:
		_retire(film_round.feed)
	_rounds.clear()
	_playing = false
	_waiting = false
	_ended = false
	_state = "closed"
	_shown_time = -1.0
	rig.set_shown(false)


func play() -> void:
	if _state != "ready":
		return
	if _ended:
		_begin(0.0)
	if not _playing:
		_set_clock(_running)
		_playing = true
		_waiting = wait_for_picture and not _is_ready_to_go()
		_since_msec = Time.get_ticks_msec()
		_judge_again()


func pause() -> void:
	if _state != "ready":
		return
	_set_clock(_now())
	_playing = false
	_waiting = false


func is_playing() -> bool:
	return _playing and not _ended


func is_waiting() -> bool:
	return _playing and _waiting


func seek(position_s: float) -> void:
	if not _state in ["ready", "loading"]:
		return
	var target := clampf(position_s, 0.0, maxf(_length - 0.05, 0.0))
	var ahead := target - get_position()
	if not _ended and not _rounds.is_empty() and ahead >= 0.0 and ahead < SKIP_AHEAD_S and not _waiting:
		_set_clock(_now() + ahead)
		return
	_begin(target)
	_since_msec = Time.get_ticks_msec()
	_waiting = _playing and wait_for_picture


func get_position() -> float:
	if _ended:
		return _length
	var r := _now()
	if _length <= 0.0:
		return r
	return fposmod(r, _length) if _loop else minf(r, _length)


func get_duration() -> float:
	return _length


func set_rate(rate: float) -> void:
	if absf(rate - _rate) < 0.00001:
		return
	_set_clock(_now())
	_rate = clampf(rate, 0.5, 2.0)


func get_rate() -> float:
	return _rate


func seek_latency_s(_default_s: float) -> float:
	return 0.0  # the clock is where it should be at once; the picture catches up


func start_latency_s(_default_s: float) -> float:
	return 0.0


func set_layout(projection: String, stereo: String, swap_eyes: bool) -> bool:
	asset["projection"] = projection
	asset["stereo"] = stereo
	asset["swap_eyes"] = swap_eyes
	rig.set_layout(projection, stereo, swap_eyes)
	return true


func set_loop(on: bool) -> bool:
	if on == _loop or _length <= 0.0:
		return true
	# running time counts rounds only for a repeating film: start counting afresh from here
	var position := get_position()
	asset["loop"] = on
	_loop = on
	if not _rounds.is_empty() and not _ended:
		var moved := position - _now()
		for film_round in _rounds:
			film_round.from_r += moved
			film_round.to_r += moved
		_sound_r += moved
		_set_clock(position)
		if not on:
			while _rounds.size() > 1:
				_retire((_rounds.pop_back() as FilmRound).feed)
	return true


func set_video_visible(on: bool) -> void:
	_visible = on
	rig.set_shown(on and _state == "ready" and _shown_time >= 0.0)


func set_volume(volume: float) -> void:
	_volume = clampf(volume, 0.0, 1.0)
	_speaker.volume_linear = _volume


func set_rig_transform(t: Transform3D) -> void:
	rig.transform = t


func info() -> Dictionary:
	var full := Vector2i(int(_film.get("width", 0)), int(_film.get("height", 0)))
	var picture := "%d x %d" % [full.x, full.y]
	if _size != full:
		picture += " shown at %d x %d" % [_size.x, _size.y]
	var out := {
		"backend": kind(),
		"state": _state,
		"projection": rig.projection,
		"decoder": "FFmpeg, %s%s" % [str(_film.get("codec", "")), " (graphics card if it can)" if _hardware else ""],
		"picture": "%s, %.2f pictures a second" % [picture, float(_film.get("fps", 0.0))],
		"rate": _rate,
	}
	if not _note.is_empty():
		out["note"] = _note
	return out


func dispose() -> void:
	close()
	rig.queue_free()
	queue_free()


func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE:
		for film_round in _rounds:
			film_round.feed.finish()
		for feed in _retired:
			feed.finish()


func _process(_delta: float) -> void:
	_tidy_up()
	if _state in ["closed", "error"]:
		return
	rig.refresh()
	if _state == "loading":
		_load()
		return
	if _playing and _waiting:
		if _is_ready_to_go() or Time.get_ticks_msec() - _since_msec > WAIT_LIMIT_MS:
			_set_clock(_running)
			_waiting = false
			_judge_again()
	var r := _now()
	if _playing and not _waiting:
		_turn_rounds(r)
	if not _ended:
		_show_picture(r)
	_play_sound(r)


# ------------------------------------------------------------------ the clock
func _now() -> float:
	if not _playing or _waiting:
		return _running
	return _running + (Time.get_ticks_usec() - _clock_usec) / 1e6 * _rate


func _set_clock(running: float) -> void:
	_running = running
	_clock_usec = Time.get_ticks_usec()


# ------------------------------------------------------------------ rounds
## Starts the film at a position (seconds): running time is that position again.
func _begin(position_s: float) -> void:
	for film_round in _rounds:
		_retire(film_round.feed)
	_rounds.clear()
	_ended = false
	_set_clock(position_s)
	_add_round(position_s, position_s)
	_silence()


func _add_round(film_s: float, from_r: float) -> void:
	var feed := FfmpegFeed.new(program, _path, _film, film_s, _size)
	feed.hardware = _hardware
	feed.start()
	var film_round := FilmRound.new()
	film_round.feed = feed
	film_round.from_r = from_r
	film_round.to_r = from_r + (_length - film_s if _length > 0.0 else 1e12)
	_rounds.append(film_round)


func _retire(feed: FfmpegFeed) -> void:
	feed.stop()
	_retired.append(feed)


func _tidy_up() -> void:
	var left: Array[FfmpegFeed] = []
	for feed in _retired:
		if not feed.is_over():
			left.append(feed)
	_retired = left


## The end of the film: the next round takes over, or it stops there.
func _turn_rounds(r: float) -> void:
	if _rounds.is_empty():
		return
	var last: FilmRound = _rounds[_rounds.size() - 1]
	if _loop and _rounds.size() < 3 and last.to_r - r < NEXT_ROUND_S:
		_add_round(0.0, last.to_r)
	while _rounds.size() > 1 and r >= _rounds[0].to_r and _sound_r >= _rounds[0].to_r:
		_retire((_rounds.pop_front() as FilmRound).feed)
	if not _loop and r >= last.to_r:
		_set_clock(last.to_r)
		_playing = false
		_ended = true


func _round_at(r: float) -> FilmRound:
	for film_round in _rounds:
		if r < film_round.to_r:
			return film_round
	return null if _rounds.is_empty() else _rounds[_rounds.size() - 1]


# ------------------------------------------------------------------ getting ready
func _load() -> void:
	var feed := _rounds[0].feed
	var picture := feed.first_picture()
	if not picture.is_empty():
		_upload(picture)
		_state = "ready"
		rig.set_shown(_visible)
		return
	var too_long := Time.get_ticks_msec() - _since_msec > READY_TIMEOUT_MS
	if not feed.pictures_ended() and not too_long:
		return
	if _hardware:  # the graphics card's decoder may not know this film: once more with the processor
		_hardware = false
		_note = "the graphics card cannot decode this film: the processor does"
		_since_msec = Time.get_ticks_msec()
		_begin(_running)
		return
	_state = "error"
	var why := "no picture after %d s" % (READY_TIMEOUT_MS / 1000) if too_long else FfmpegTool.complaint(program, _path)
	_fail("FFmpeg cannot show %s: %s" % [_path.get_file(), why])


## Enough has been read to play from here without a stop.
func _is_ready_to_go() -> bool:
	var film_round := _round_at(_running)
	if film_round == null:
		return false
	var feed := film_round.feed
	var pictures := feed.pictures_waiting() >= 2 or feed.pictures_ended()
	return pictures and (not feed.with_sound or feed.sound_ended() or feed.sound_waiting() > SOUND_BUFFER_S)


# ------------------------------------------------------------------ pictures
func _show_picture(r: float) -> void:
	var film_round := _round_at(r)
	if film_round == null:
		return
	var time := film_round.film_time(r)
	var picture := film_round.feed.take_picture(time)
	if picture.is_empty() and not _playing and _shown_time < 0.0:
		picture = film_round.feed.first_picture()
	if not picture.is_empty():
		_upload(picture)
		if _visible and not rig.is_shown():
			rig.set_shown(true)
	if _playing and not _waiting:
		_judge(film_round, time, not picture.is_empty())


func _upload(picture: Dictionary) -> void:
	var y: Image = picture["y"]
	var uv: Image = picture["uv"]
	if _tex_y == null or Vector2i(_tex_y.get_size()) != y.get_size():
		_tex_y = ImageTexture.create_from_image(y)
		_tex_uv = ImageTexture.create_from_image(uv)
		rig.material.set_shader_parameter("tex_y", _tex_y)
		rig.material.set_shader_parameter("tex_uv", _tex_uv)
	else:
		_tex_y.update(y)
		_tex_uv.update(uv)
	_shown_time = float(picture["time"])


func _judge_again() -> void:
	_judged_usec = Time.get_ticks_usec()
	_due = 0
	_late = 0


## Is this computer fast enough? When a quarter of the time the picture is late, a smaller one is asked for.
func _judge(film_round: FilmRound, time: float, fresh: bool) -> void:
	_due += 1
	var behind := time - _shown_time > film_round.feed.frame_s * 2.0
	if behind and not fresh and time > film_round.feed.start_s + 1.5:
		_late += 1
	if Time.get_ticks_usec() - _judged_usec < JUDGE_S * 1e6:
		return
	var share := float(_late) / maxf(_due, 1.0)
	_judge_again()
	if share < 0.25 or film_round.feed.pictures_ended() or _size.x <= SMALLEST_WIDTH:
		return
	_size = _fitting_size(_size, maxi(int(_size.x * SIZE_STEP), SMALLEST_WIDTH))
	_note = "this computer cannot keep up with the full picture: shown at %d x %d" % [_size.x, _size.y]
	print("%s: %s" % [_path.get_file(), _note])
	var position := get_position()
	_begin(position)
	_waiting = wait_for_picture
	_since_msec = Time.get_ticks_msec()


## The size of the pictures asked for: the film's, or as wide as allowed.
static func _fitting_size(size: Vector2i, widest: int) -> Vector2i:
	if widest <= 0 or size.x <= widest:
		return Vector2i(size.x & ~1, size.y & ~1)
	return Vector2i(widest & ~1, roundi(float(size.y) * widest / size.x) & ~1)


## The graphics card is worth its slower start only for films that keep a processor busy.
func _wants_hardware() -> bool:
	match cfg.hardware_decoding:
		"on":
			return true
		"off":
			return false
	var pixels := float(_film["width"]) * float(_film["height"]) * float(_film["fps"])
	return str(_film["codec"]) in ["hevc", "av1", "vp9"] and pixels > 3840.0 * 2160.0 * 40.0


# ------------------------------------------------------------------ sound
func _silence() -> void:
	_speaker.stop()
	_sound = null


## Hands over the sound that will be heard next, so that what is heard now belongs to running time r.
func _play_sound(r: float) -> void:
	if not _playing or _waiting or _rounds.is_empty() or not _rounds[0].feed.with_sound:
		_speaker.stream_paused = true
		return
	_speaker.stream_paused = false
	# the sound card takes sound in blocks: what is heard now is what it took last, plus the time since
	var latency := (AudioServer.get_output_latency() - minf(AudioServer.get_time_since_last_mix(), 0.2)) * _rate
	if _sound != null:
		var waiting := float(_sound_room - _sound.get_frames_available()) / FfmpegFeed.SOUND_RATE
		var off := _sound_r - waiting - latency - r  # > 0: what is heard is ahead of the film
		if absf(off) > OUT_OF_STEP_S:
			_silence()
		else:
			_speaker.pitch_scale = _rate * (1.0 - clampf(off, -SOUND_PULL, SOUND_PULL)) if absf(off) > 0.004 else _rate
	if _sound == null:
		_speaker.pitch_scale = _rate
		_speaker.volume_linear = _volume
		_speaker.play()
		_sound = _speaker.get_stream_playback() as AudioStreamGeneratorPlayback
		if _sound == null:
			return
		_sound_room = _sound.get_frames_available()
		_sound_r = r + latency
	while _sound.get_frames_available() > FfmpegFeed.SOUND_BLOCK * 2:
		var block := _next_sound()
		if block.is_empty():
			break
		_sound.push_buffer(block)
		_sound_r += float(block.size()) / FfmpegFeed.SOUND_RATE


## The sound from running time _sound_r on, a block at most (empty: not there yet).
func _next_sound() -> PackedVector2Array:
	var film_round := _round_at(_sound_r + 0.0001)
	if film_round == null or _sound_r >= film_round.to_r:
		return PackedVector2Array()  # the next round is not there yet, or there is none
	var feed := film_round.feed
	var left := roundi((film_round.to_r - _sound_r) * FfmpegFeed.SOUND_RATE)
	for i in FfmpegFeed.SOUND_BLOCKS + 1:
		var behind := roundi((film_round.film_time(_sound_r) - feed.sound_time()) * FfmpegFeed.SOUND_RATE)
		if behind < 0:  # this round's sound begins a little later: silence until then
			return _still(mini(-behind, left))
		var block := feed.take_sound()
		if block.is_empty():
			return _still(left) if feed.sound_ended() else block  # the sound is shorter than the film
		if behind < block.size():
			return block.slice(behind, mini(block.size(), behind + left))
	return PackedVector2Array()


func _still(samples: int) -> PackedVector2Array:
	var out := PackedVector2Array()
	out.resize(clampi(samples, 1, FfmpegFeed.SOUND_BLOCK))
	return out
