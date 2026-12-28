extends VideoBackend
## Simulated video backend for PlaybackController tests. Its position advances with the test clock
## ("now"), with a start latency and an asynchronous seek latency like the Android MediaPlayer
## (after a seek, frames continue only once the seek has completed), and wraps on looping videos.

var now := 0.0
var start_latency := 0.03
var seek_latency := 0.12
var duration := 30.0
var loop := true
var playing := false
var rate := 1.0
var visible_video := false
var volume := 1.0
var opened := 0
var seeks := 0
var rig := Transform3D.IDENTITY
var kind_name := "builtin"
var refuses: Array[String] = []  # kinds that cannot open anything
var keeps_layout := true  # false: another layout or loop needs a new start, like an OpenXR layer
var disposed := 0
var _state := "closed"
var _base_pos := 0.0
var _base_time := 0.0
var _seek_ready := -1e9


func kind() -> String:
	return kind_name


func open(_path: String, new_asset: Dictionary) -> String:
	opened += 1
	if kind_name in refuses:
		return "%s does not like this film" % kind_name
	asset = new_asset
	if float(new_asset.get("duration_s", 0.0)) > 0.0:
		duration = float(new_asset["duration_s"])
	loop = bool(new_asset.get("loop", true))
	_state = "ready"
	playing = false
	_base_pos = 0.0
	_base_time = now
	return ""


func open_state() -> String:
	return _state


func close() -> void:
	_state = "closed"
	playing = false


func play() -> void:
	if not playing:
		_base_pos = _raw()
		_base_time = maxf(now + start_latency, _seek_ready)
		playing = true


func pause() -> void:
	if playing:
		_base_pos = _raw()
		_base_time = now
		playing = false


func is_playing() -> bool:
	if playing and not loop and _raw() >= duration:
		return false
	return playing


func seek(position_s: float) -> void:
	seeks += 1
	_base_pos = position_s
	_seek_ready = now + seek_latency
	_base_time = _seek_ready if playing else now


func get_position() -> float:
	var p := _raw()
	if loop:
		return fposmod(p, duration)
	return minf(p, duration)


func get_duration() -> float:
	return duration


func set_rate(new_rate: float) -> void:
	_base_pos = _raw()
	_base_time = maxf(now, _base_time)
	rate = new_rate


func get_rate() -> float:
	return rate


func set_layout(_projection: String, _stereo: String, _swap_eyes: bool) -> bool:
	return keeps_layout


func set_loop(on: bool) -> bool:
	if keeps_layout:
		loop = on
	return keeps_layout


## The tests keep the one they made.
func dispose() -> void:
	disposed += 1
	close()


func set_video_visible(value: bool) -> void:
	visible_video = value


func set_volume(value: float) -> void:
	volume = value


func set_rig_transform(t: Transform3D) -> void:
	rig = t


## Test hook: the decoder jumps ahead/behind by the given amount (simulated drift).
func jump(seconds: float) -> void:
	_base_pos += seconds


func _raw() -> float:
	if not playing:
		return _base_pos
	return _base_pos + maxf(0.0, now - _base_time) * rate
