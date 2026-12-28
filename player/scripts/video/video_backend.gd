class_name VideoBackend
extends Node
## Interface of a way to play a film ("backend"). Implementations: FfmpegBackend (a PC),
## TextureBackend and CompositorBackend (a headset's hardware decoder), BuiltinBackend (Ogg Theora).
## Positions are seconds from the start of the film. A backend never decides *when* to play: the
## PlaybackController (a programme of the theatre) or the FilmSession (a film of this device) does.

signal failed(message: String)

var asset: Dictionary = {}
var error_message := ""
## A film of this device: after a start or a jump, hold the clock until the picture is there. In a
## theatre the clock never waits: everything else is already moving, and the picture catches up.
var wait_for_picture := false


## "ffmpeg", "texture", "compositor" or "builtin".
func kind() -> String:
	return ""


## Starts loading a film. Returns "" or an error message.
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


## Playing, but still waiting for the first picture after a start or a jump.
func is_waiting() -> bool:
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


## How late this backend's picture is after a jump; the theatre aims that much ahead.
func seek_latency_s(default_s: float) -> float:
	return default_s


## How long this backend takes from play() to the first moving picture; the theatre starts that much early.
func start_latency_s(default_s: float) -> float:
	return default_s


## Shows the film in another layout without opening it again. False: it has to be opened again.
func set_layout(_projection: String, _stereo: String, _swap_eyes: bool) -> bool:
	return false


## The film starts again at its end, or stops there. False: this backend cannot change it while it plays.
func set_loop(_on: bool) -> bool:
	return false


## false = black (stopped programme, BLACK_SCREEN); playback continues underneath.
func set_video_visible(_visible: bool) -> void:
	pass


func set_volume(_volume: float) -> void:
	pass


## Transform applied to the whole video rig (motion compensation); identity = world-fixed.
func set_rig_transform(_t: Transform3D) -> void:
	pass


## For the diagnostics panel: {"backend", "decoder", "picture", ...}.
func info() -> Dictionary:
	return {"backend": kind()}


## Releases everything and removes the backend from the scene.
func dispose() -> void:
	close()
	queue_free()


func _fail(message: String) -> void:
	error_message = message
	failed.emit(message)
