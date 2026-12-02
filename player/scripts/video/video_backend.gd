class_name VideoBackend
extends Node
## Interface of a video playback backend. Implementations: BuiltinBackend (Ogg Theora and, with the
## FFmpeg add-on, MP4: all nine layouts) and CompositorBackend (Android hardware decoder, mono layouts).
## Positions are programme positions in seconds. A backend never decides *when* to play; the
## PlaybackController drives it from the shared timeline.

signal failed(message: String)

var asset: Dictionary = {}
var error_message := ""


## "builtin" or "compositor".
func kind() -> String:
	return ""


## Starts loading a cached video file. Returns "" or an error message.
func open(_path: String, _asset: Dictionary) -> String:
	push_error("VideoBackend.open() must be overridden")
	return "backend not implemented"


## "closed" | "loading" | "ready" | "error"
func open_state() -> String:
	return "closed"


func close() -> void:
	pass


func play() -> void:
	pass


func pause() -> void:
	pass


func is_playing() -> bool:
	return false


func seek(_position_s: float) -> void:
	pass


func get_position() -> float:
	return 0.0


func get_duration() -> float:
	return 0.0


## Playback-rate correction (1.0 = nominal speed).
func set_rate(_rate: float) -> void:
	pass


func get_rate() -> float:
	return 1.0


## false = black (stopped programme, BLACK_SCREEN); playback continues underneath.
func set_video_visible(_visible: bool) -> void:
	pass


func set_volume(_volume: float) -> void:
	pass


## Transform applied to the whole video rig (motion compensation); identity = world-fixed.
func set_rig_transform(_t: Transform3D) -> void:
	pass


func info() -> Dictionary:
	return {"backend": kind()}


## Releases everything and removes the backend from the scene.
func dispose() -> void:
	close()
	queue_free()


func _fail(message: String) -> void:
	error_message = message
	failed.emit(message)
