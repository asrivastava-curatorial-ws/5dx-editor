class_name BuiltinBackend
extends VideoBackend
## Builtin backend: Godot's VideoStreamPlayer drawn by video_projection.gdshader onto a screen quad
## (2D/3D), an enclosing sphere (180/360) or, in mode dome, as a fisheye picture. All nine layouts.
## It decodes Ogg Theora (.ogv) by itself and .mp4/.mkv/.webm through the FFmpeg add-on
## (EIRTeam.FFmpeg in addons/ffmpeg: the Windows and Linux builds), both on the processor.
## The add-on's stream class is used by name only, so a build without it still runs.
## Requires Godot >= 4.5 (VideoStreamPlayer seeking and speed_scale).

const SHADER := preload("res://scripts/video/video_projection.gdshader")

var cfg: AppConfig
var camera: Node3D
var rig := Node3D.new()
var screen := MeshInstance3D.new()
var material := ShaderMaterial.new()
var player := VideoStreamPlayer.new()
var _state := "closed"
var _playing := false
var _rate := 1.0
var _visible := false
var _projection := "flat"
var _dome := false  # a 180/360 video shown as a fisheye picture (mode dome)
var _dome_size := Vector2.ZERO
var _texture: Texture2D = null
var _decoder := ""
var _aspect := 16.0 / 9.0  # of a flat programme's picture (one eye)
var _fitted := Vector2.ZERO  # the window size the flat screen was fitted to (modes flat and dome)


func setup(config: AppConfig, xr_origin: Node3D, xr_camera: Node3D) -> void:
	cfg = config
	camera = xr_camera
	name = "BuiltinBackend"
	rig.name = "VideoRig"
	screen.name = "VideoScreen"
	material.shader = SHADER
	screen.material_override = material
	screen.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	screen.visible = false
	rig.add_child(screen)
	xr_origin.add_child(rig)
	player.name = "VideoStreamPlayer"
	player.visible = false
	player.autoplay = false
	add_child(player)
	player.finished.connect(_on_finished)


func kind() -> String:
	return VideoFormat.BACKEND_BUILTIN


func open(path: String, new_asset: Dictionary) -> String:
	close()
	if not FileAccess.file_exists(path):
		return "video file missing: %s" % path
	var container := VideoFormat.container_of(new_asset)
	var with_ffmpeg := VideoFormat.needs_ffmpeg(container)
	var stream: VideoStream = null
	if with_ffmpeg:
		stream = _new_ffmpeg_stream()
		if stream == null:
			return "the FFmpeg add-on (addons/ffmpeg) is not in this build: it cannot play .%s" % container
		_decoder = "FFmpeg add-on (CPU)"
	else:
		stream = VideoStreamTheora.new()
		_decoder = "Theora (CPU)"
	stream.file = path
	player.stream = stream
	player.loop = bool(new_asset.get("loop", true))
	player.volume = cfg.volume
	player.speed_scale = 1.0
	player.play()
	if not player.is_playing():
		player.stream = null
		if with_ffmpeg:
			return "cannot decode %s (the FFmpeg add-on plays H.264, VP8 and VP9 video, not H.265)" % path.get_file()
		return "cannot decode %s (not a valid Ogg Theora file?)" % path.get_file()
	player.paused = true
	_playing = false
	_rate = 1.0
	asset = new_asset
	_configure_screen(new_asset)
	_state = "ready"
	return ""


func open_state() -> String:
	return _state


func close() -> void:
	if player.stream != null:
		player.stop()
		player.stream = null
	_playing = false
	_state = "closed"
	_texture = null
	material.set_shader_parameter("video_tex", null)
	screen.visible = false


func play() -> void:
	if _state != "ready":
		return
	if not player.is_playing():
		player.play()
	player.speed_scale = _rate
	player.paused = false
	_playing = true


func pause() -> void:
	if _state != "ready":
		return
	player.paused = true
	_playing = false


func is_playing() -> bool:
	return _playing and player.is_playing() and not player.paused


func seek(position_s: float) -> void:
	if _state != "ready":
		return
	if not player.is_playing():
		# a non-looping video that reached its end must be restarted before it can seek
		var was_paused := not _playing
		player.play()
		player.paused = was_paused
	player.stream_position = clampf(position_s, 0.0, maxf(get_duration() - 0.001, 0.0))


func get_position() -> float:
	return player.stream_position if _state == "ready" else 0.0


func get_duration() -> float:
	return player.get_stream_length() if _state == "ready" else 0.0


func set_rate(rate: float) -> void:
	_rate = rate
	if _state == "ready" and _playing:
		player.speed_scale = rate


func get_rate() -> float:
	return _rate


func set_video_visible(visible: bool) -> void:
	_visible = visible
	screen.visible = visible and _state == "ready"


func set_volume(volume: float) -> void:
	player.volume = clampf(volume, 0.0, 1.0)


func set_rig_transform(t: Transform3D) -> void:
	rig.transform = t


func info() -> Dictionary:
	return {
		"backend": kind(),
		"state": _state,
		"projection": _projection,
		"decoder": _decoder,
		"rate": _rate,
	}


func dispose() -> void:
	close()
	rig.queue_free()
	queue_free()


func _process(_delta: float) -> void:
	if _state != "ready":
		return
	var tex := player.get_video_texture()
	if tex != _texture:
		_texture = tex
		material.set_shader_parameter("video_tex", tex)
	if _dome:
		_dome_size = VideoFormat.update_dome(cfg, camera, screen, material, _dome_size)
	elif _projection != "flat" and camera != null:
		# keep the video sphere centred on the eyes: the picture is at infinity, no parallax
		screen.global_position = camera.global_position
	elif cfg.mode in ["flat", "dome"]:
		_fit_flat()


## A flat programme on a screen fills the window: fitted again when the window changes (F11).
func _fit_flat() -> void:
	var cam := camera as Camera3D
	var quad := screen.mesh as QuadMesh
	if cam == null or quad == null or not cam.is_inside_tree():
		return
	var view := cam.get_viewport().get_visible_rect().size
	if view != _fitted:
		_fitted = view
		quad.size = VideoFormat.screen_size(cfg, camera, _aspect)


func _configure_screen(new_asset: Dictionary) -> void:
	_projection = str(new_asset.get("projection", "flat"))
	var stereo := str(new_asset.get("stereo", "mono"))
	var video: Dictionary = new_asset.get("video", {})
	_dome = VideoFormat.dome_fisheye(cfg, _projection)
	var layout_code: int = VideoFormat.PROJECTION_CODES.get(_projection, 0)
	material.set_shader_parameter("projection_mode", VideoFormat.PROJECTION_DOME if _dome else layout_code)
	material.set_shader_parameter("dome_source", layout_code)
	material.set_shader_parameter("stereo_mode", VideoFormat.STEREO_CODES.get(stereo, 0))
	material.set_shader_parameter("swap_eyes", cfg.swap_eyes)
	screen.basis = Basis.IDENTITY
	if _dome:
		_dome_size = VideoFormat.update_dome(cfg, camera, screen, material, Vector2.ZERO)
	elif _projection == "flat":
		var width := int(video.get("width", 0))
		var height := int(video.get("height", 0))
		var aspect := VideoFormat.eye_aspect(stereo, width, height, cfg.flat_aspect)
		_aspect = aspect
		_fitted = Vector2.ZERO
		var quad := QuadMesh.new()
		quad.size = VideoFormat.screen_size(cfg, camera, aspect)
		screen.mesh = quad
		screen.position = Vector3(0.0, 0.0, -cfg.flat_screen_distance_m)
	else:
		var sphere := SphereMesh.new()
		sphere.radius = cfg.sphere_radius_m
		sphere.height = cfg.sphere_radius_m * 2.0
		sphere.radial_segments = 64
		sphere.rings = 32
		screen.mesh = sphere
		screen.position = Vector3.ZERO
	screen.visible = _visible


func _on_finished() -> void:
	_playing = false


## A new stream of the FFmpeg add-on, or null where the add-on is not installed.
static func _new_ffmpeg_stream() -> VideoStream:
	if not VideoFormat.ffmpeg_available:
		return null
	return ClassDB.instantiate(VideoFormat.FFMPEG_STREAM_CLASS) as VideoStream
