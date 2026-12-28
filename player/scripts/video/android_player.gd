class_name AndroidPlayer
extends RefCounted
## Android's MediaPlayer - the headset's hardware decoder - as TextureBackend and CompositorBackend use
## it. It is called through Godot's JavaClassWrapper: no Android plug-in has to be built. Also here: what
## Android says about a film, and a still of it, for the list of films.
## Without a headset nothing of this runs: every call is guarded, and says what went wrong as text.

const SEEK_CLOSEST := 3  # MediaPlayer.SEEK_CLOSEST (API 26)
const RATE_STEP := 0.004  # each change of speed can be heard: smaller ones are not worth it
const OPTION_CLOSEST_SYNC := 2  # MediaMetadataRetriever
const KEY_DURATION := 9
const KEY_HAS_AUDIO := 16
const KEY_WIDTH := 18
const KEY_HEIGHT := 19
const KEY_ROTATION := 24

var duration_s := 0.0
var error_message := ""
var _player: Variant = null
var _playing := false
var _rate := 1.0
var _applied_rate := 1.0
var _volume := 1.0


## Opens a film and lets it draw into an android.view.Surface. Returns "" or what went wrong.
func open(path: String, surface: Variant, loop: bool, volume: float) -> String:
	close()
	var wrapper: Variant = JavaClassWrapper.wrap("android.media.MediaPlayer")
	if wrapper == null:
		return "this device has no MediaPlayer"
	_player = wrapper.MediaPlayer()
	var problem := complaint()
	if problem.is_empty() and _player == null:
		problem = "MediaPlayer could not be created"
	for step: Array in [["setDataSource", path], ["setSurface", surface], ["setLooping", loop], ["prepare"]]:
		if problem.is_empty():
			_player.callv(step[0], step.slice(1))
			problem = complaint()
	if not problem.is_empty():
		close()
		return "the headset's decoder cannot open %s: %s" % [path.get_file(), problem]
	duration_s = float(_player.call("getDuration")) / 1000.0
	set_volume(volume)
	return ""


func is_open() -> bool:
	return _player != null


func close() -> void:
	if _player != null:
		_player.call("release")
		complaint()
	_player = null
	_playing = false
	_rate = 1.0
	_applied_rate = 1.0


func play() -> void:
	if _player == null:
		return
	_player.call("start")
	_playing = complaint().is_empty()
	_applied_rate = 1.0
	if _playing:
		_apply_rate()


func pause() -> void:
	if _player != null and _playing:
		_player.call("pause")
		complaint()
	_playing = false


func is_playing() -> bool:
	return _playing and _player != null and bool(_player.call("isPlaying"))


## The player was started and has stopped by itself: the end of a film that does not repeat.
func has_ended() -> bool:
	return _playing and _player != null and not bool(_player.call("isPlaying"))


func seek(position_s: float) -> void:
	if _player == null:
		return
	var ms := int(roundf(clampf(position_s, 0.0, maxf(duration_s - 0.001, 0.0)) * 1000.0))
	_player.call("seekTo", ms, SEEK_CLOSEST)
	if not complaint().is_empty():
		_player.call("seekTo", ms)
		complaint()


func get_position() -> float:
	return float(_player.call("getCurrentPosition")) / 1000.0 if _player != null else 0.0


func set_loop(on: bool) -> void:
	if _player != null:
		_player.call("setLooping", on)
		complaint()


func set_volume(volume: float) -> void:
	_volume = clampf(volume, 0.0, 1.0)
	if _player != null:
		_player.call("setVolume", _volume, _volume)
		complaint()


## Faster or slower. A player that is paused must not get it: that would start it.
func set_rate(rate: float) -> void:
	_rate = rate
	if _playing:
		_apply_rate()


func get_rate() -> float:
	return _rate


func _apply_rate() -> void:
	var small := absf(_rate - _applied_rate) < RATE_STEP and not is_equal_approx(_rate, 1.0)
	if small or is_equal_approx(_rate, _applied_rate):
		return
	var params: Variant = _player.call("getPlaybackParams")
	if params == null or not complaint().is_empty():
		return
	params = params.call("setSpeed", _rate)
	_player.call("setPlaybackParams", params)
	var problem := complaint()
	if problem.is_empty():
		_applied_rate = _rate
	else:
		error_message = "this headset cannot play faster or slower: %s" % problem


# ------------------------------------------------------------------ the list of films
## What Android says about a film, with the keys of FfmpegTool.parse_info.
static func look_at_film(path: String) -> Dictionary:
	var info := FfmpegTool.parse_info("")
	info["error"] = ""
	var reader: Variant = _reader(path)
	if reader == null:
		info["error"] = "Android cannot read this file"
		return info
	info["width"] = _number(reader, KEY_WIDTH)
	info["height"] = _number(reader, KEY_HEIGHT)
	info["duration_s"] = _number(reader, KEY_DURATION) / 1000.0
	info["rotation"] = _number(reader, KEY_ROTATION)
	info["sound"] = str(reader.call("extractMetadata", KEY_HAS_AUDIO)) == "yes"
	complaint()
	if int(info["rotation"]) % 180 != 0:
		var width: int = info["width"]
		info["width"] = info["height"]
		info["height"] = width
	info["ok"] = int(info["width"]) > 0 and int(info["height"]) > 0
	reader.call("release")
	complaint()
	return info


## Saves a small still of a film (straight ahead, one eye) as a JPEG.
static func still(film: Dictionary, path: String, to: String, width: int = 480) -> bool:
	var reader: Variant = _reader(path)
	if reader == null:
		return false
	var at := int(clampf(float(film.get("duration_s", 0.0)) * 0.1, 0.0, 60.0) * 1e6)
	var part := _seen_part(str(film.get("projection", "flat")), str(film.get("stereo", "mono")))
	var full := Vector2(float(film.get("width", 0)), float(film.get("height", 0)))
	var scale := width / maxf(full.x * part.size.x, 1.0)
	var frame: Variant = reader.call(
		"getScaledFrameAtTime", at, OPTION_CLOSEST_SYNC, maxi(int(full.x * scale), 16), maxi(int(full.y * scale), 16)
	)
	var ok := complaint().is_empty() and frame != null
	if ok:
		var size := Vector2(float(frame.call("getWidth")), float(frame.call("getHeight")))
		var from := Vector2i(part.position * size)
		var cut := Vector2i(part.size * size)
		frame = JavaClassWrapper.wrap("android.graphics.Bitmap").createBitmap(frame, from.x, from.y, cut.x, cut.y)
		var kind: Variant = JavaClassWrapper.wrap("android.graphics.Bitmap$CompressFormat").valueOf("JPEG")
		var file: Variant = JavaClassWrapper.wrap("java.io.FileOutputStream").FileOutputStream(to)
		ok = complaint().is_empty() and frame != null and kind != null and file != null
		if ok:
			frame.call("compress", kind, 85, file)
			file.call("close")
			ok = complaint().is_empty()
	reader.call("release")
	complaint()
	return ok and FileAccess.file_exists(to)


## The part of a film's picture that is straight ahead, for one eye (0..1).
static func _seen_part(projection: String, stereo: String) -> Rect2:
	var eye := Rect2(0.0, 0.0, 1.0, 1.0)
	if stereo == "sbs":
		eye.size.x = 0.5
	elif stereo == "ou":
		eye.size.y = 0.5
	var view := Vector2(1.0, 1.0)
	if projection == "360":
		view = Vector2(0.278, 0.311)
	elif projection == "180":
		view = Vector2(0.556, 0.311)
	return Rect2(eye.position + eye.size * (Vector2.ONE - view) * 0.5, eye.size * view)


static func _reader(path: String) -> Variant:
	var wrapper: Variant = JavaClassWrapper.wrap("android.media.MediaMetadataRetriever")
	if wrapper == null:
		return null
	var reader: Variant = wrapper.MediaMetadataRetriever()
	if reader == null or not complaint().is_empty():
		return null
	reader.call("setDataSource", path)
	if not complaint().is_empty():
		reader.call("release")
		return null
	return reader


static func _number(reader: Variant, key: int) -> int:
	var text: Variant = reader.call("extractMetadata", key)
	return str(text).to_int() if text != null else 0


## Returns "" or the text of the Java exception thrown by the last JavaClassWrapper call.
static func complaint() -> String:
	if not JavaClassWrapper.has_method("get_exception"):
		return ""
	var exc: Variant = JavaClassWrapper.call("get_exception")
	if exc == null:
		return ""
	return str(exc.call("toString"))
