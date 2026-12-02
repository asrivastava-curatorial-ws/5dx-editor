class_name CompositorBackend
extends VideoBackend
## Compositor backend: Android MediaPlayer (hardware H.264/H.265 decoder) renders straight into an
## Android Surface owned by an OpenXR composition layer, so frames never pass through Godot.
## Quad layer for 2D, equirect layer for 180/360 mono. The runtime shows the same image to both
## eyes, so stereo layouts are not supported here (they use BuiltinBackend with Ogg Theora).
## Requires Android, Godot >= 4.5 and the OpenXR extension XR_KHR_android_surface_swapchain
## (Meta Quest, Pico). Java calls go through JavaClassWrapper (no custom Android plugin).

const SURFACE_TIMEOUT_MS := 5000
const SEEK_CLOSEST := 3  # android.media.MediaPlayer.SEEK_CLOSEST (API 26)
const FLIP_PROPERTY := "XR_FB_composition_layer_image_layout/vertical_flip"

var cfg: AppConfig
var origin: Node3D
var camera: Node3D
var layer: Node3D = null
var media_player: Variant = null
var _state := "closed"
var _path := ""
var _playing := false
var _rate := 1.0
var _volume := 1.0
var _visible := false
var _rig := Transform3D.IDENTITY
var _base := Transform3D.IDENTITY
var _surface_deadline := 0
var _duration := 0.0
var _flip_note := ""


## True when this device can use the backend (Android build, OpenXR running, layer classes present).
static func available() -> bool:
	if OS.get_name() != "Android" or not ClassDB.class_exists("OpenXRCompositionLayerEquirect"):
		return false
	var xr := XRServer.find_interface("OpenXR")
	return xr != null and xr.is_initialized()


func setup(config: AppConfig, xr_origin: Node3D, xr_camera: Node3D) -> void:
	cfg = config
	origin = xr_origin
	camera = xr_camera
	name = "CompositorBackend"
	_volume = cfg.volume


func kind() -> String:
	return VideoFormat.BACKEND_COMPOSITOR


func open(path: String, new_asset: Dictionary) -> String:
	close()
	if not FileAccess.file_exists(path):
		return "video file missing: %s" % path
	var projection := str(new_asset.get("projection", "flat"))
	var video: Dictionary = new_asset.get("video", {})
	var size := Vector2i(maxi(int(video.get("width", 0)), 16), maxi(int(video.get("height", 0)), 16))
	var created: Object = null
	if projection == "flat":
		created = ClassDB.instantiate("OpenXRCompositionLayerQuad")
		var aspect := VideoFormat.eye_aspect("mono", size.x, size.y, cfg.flat_aspect)
		created.set("quad_size", Vector2(cfg.flat_screen_width_m, cfg.flat_screen_width_m / aspect))
		_base = Transform3D(Basis.IDENTITY, Vector3(0.0, 0.0, -cfg.flat_screen_distance_m))
	else:
		created = ClassDB.instantiate("OpenXRCompositionLayerEquirect")
		created.set("radius", cfg.sphere_radius_m)
		created.set("central_horizontal_angle", TAU if projection == "360" else PI)
		created.set("upper_vertical_angle", PI / 2.0)
		created.set("lower_vertical_angle", PI / 2.0)
		_base = Transform3D.IDENTITY
	if created == null:
		return "OpenXR composition layers are not available in this Godot build"
	layer = created as Node3D
	layer.name = "VideoLayer"
	layer.set("use_android_surface", true)
	layer.set("android_surface_size", size)
	# hole punch: the layer sits behind Godot's projection layer, so the diagnostics panel and
	# messages rendered by Godot stay visible in front of the video
	layer.set("enable_hole_punch", true)
	_apply_vertical_flip()
	layer.visible = false
	origin.add_child(layer)
	_update_layer_transform()
	_path = path
	asset = new_asset
	_state = "loading"
	_surface_deadline = Time.get_ticks_msec() + SURFACE_TIMEOUT_MS
	return ""


func open_state() -> String:
	return _state


func close() -> void:
	if media_player != null:
		media_player.call("stop")
		media_player.call("release")
		java_exception()
		media_player = null
	if layer != null:
		layer.queue_free()
		layer = null
	_playing = false
	_state = "closed"


func play() -> void:
	if _state != "ready":
		return
	media_player.call("start")
	_playing = java_exception().is_empty()
	if _playing and absf(_rate - 1.0) > 0.0001:
		_apply_rate(_rate)


func pause() -> void:
	if _state != "ready":
		return
	if _playing:
		media_player.call("pause")
		java_exception()
	_playing = false


func is_playing() -> bool:
	if _state != "ready":
		return false
	return _playing and bool(media_player.call("isPlaying"))


func seek(position_s: float) -> void:
	if _state != "ready":
		return
	var ms := int(roundf(clampf(position_s, 0.0, maxf(_duration - 0.001, 0.0)) * 1000.0))
	media_player.call("seekTo", ms, SEEK_CLOSEST)
	if not java_exception().is_empty():
		media_player.call("seekTo", ms)
		java_exception()


func get_position() -> float:
	if _state != "ready":
		return 0.0
	return float(media_player.call("getCurrentPosition")) / 1000.0


func get_duration() -> float:
	return _duration


func set_rate(rate: float) -> void:
	if absf(rate - _rate) < 0.0001:
		return
	_rate = rate
	# setting PlaybackParams on a paused MediaPlayer would start it: only while playing
	if _state == "ready" and _playing:
		_apply_rate(rate)


func get_rate() -> float:
	return _rate


func set_video_visible(visible: bool) -> void:
	_visible = visible
	if layer != null:
		layer.visible = visible and _state == "ready"


func set_volume(volume: float) -> void:
	_volume = clampf(volume, 0.0, 1.0)
	if _state == "ready":
		media_player.call("setVolume", _volume, _volume)
		java_exception()


func set_rig_transform(t: Transform3D) -> void:
	_rig = t
	_update_layer_transform()


func info() -> Dictionary:
	var out := {
		"backend": kind(),
		"state": _state,
		"decoder": "Android MediaPlayer (hardware)",
		"rate": _rate,
	}
	if not _flip_note.is_empty():
		out["note"] = _flip_note
	return out


func _process(_delta: float) -> void:
	if _state == "loading":
		_try_attach()
	_update_layer_transform()


func _update_layer_transform() -> void:
	if layer == null:
		return
	var t := _rig * _base
	if str(asset.get("projection", "flat")) != "flat" and camera != null:
		t.origin = camera.position  # sphere centred on the eyes (picture at infinity)
	layer.transform = t


## Creates the MediaPlayer once the OpenXR runtime has created the layer's Android surface.
func _try_attach() -> void:
	var surface: Variant = layer.call("get_android_surface")
	if surface == null:
		if Time.get_ticks_msec() > _surface_deadline:
			_state = "error"
			_fail("no Android surface from the OpenXR runtime (session not running, or "
				+ "XR_KHR_android_surface_swapchain unsupported)")
		return
	var mp_class: Variant = JavaClassWrapper.wrap("android.media.MediaPlayer")
	media_player = mp_class.MediaPlayer()
	var problem := java_exception()
	if problem.is_empty() and media_player == null:
		problem = "MediaPlayer could not be created"
	if problem.is_empty():
		media_player.call("setDataSource", _path)
		problem = java_exception()
	if problem.is_empty():
		media_player.call("setSurface", surface)
		problem = java_exception()
	if problem.is_empty():
		media_player.call("setLooping", bool(asset.get("loop", true)))
		media_player.call("prepare")
		problem = java_exception()
	if not problem.is_empty():
		_state = "error"
		_fail("hardware decoder cannot open %s: %s" % [_path.get_file(), problem])
		return
	_duration = float(media_player.call("getDuration")) / 1000.0
	media_player.call("setVolume", _volume, _volume)
	java_exception()
	_state = "ready"
	set_video_visible(_visible)


func _apply_rate(rate: float) -> void:
	var params: Variant = media_player.call("getPlaybackParams")
	if params == null or not java_exception().is_empty():
		return
	params = params.call("setSpeed", rate)
	media_player.call("setPlaybackParams", params)
	var problem := java_exception()
	if not problem.is_empty():
		error_message = "playback-rate correction not supported: %s" % problem


## Image orientation of Android-surface layers differs between runtimes/graphics APIs; Meta's
## XR_FB_composition_layer_image_layout (exposed by the OpenXR vendors plugin) flips it.
func _apply_vertical_flip() -> void:
	var want := false
	match cfg.compositor_vertical_flip:
		"on":
			want = true
		"off":
			want = false
		_:
			var runtime := XRSetup.runtime_name().to_lower()
			var gl := RenderingServer.get_current_rendering_driver_name().begins_with("opengl3")
			var meta := runtime.contains("oculus") or runtime.contains("meta")
			want = (meta and gl) or (runtime.contains("pico") and not gl)
	if FLIP_PROPERTY in layer:
		layer.set(FLIP_PROPERTY, want)
	elif want:
		_flip_note = "vertical flip needed but %s is unavailable (install the OpenXR vendors plugin)" % FLIP_PROPERTY
		push_warning(_flip_note)


## Returns "" or the text of the Java exception thrown by the last JavaClassWrapper call.
## (JavaClassWrapper.get_exception() is looked up dynamically: it does not exist in every 4.x build.)
static func java_exception() -> String:
	if not JavaClassWrapper.has_method("get_exception"):
		return ""
	var exc: Variant = JavaClassWrapper.call("get_exception")
	if exc == null:
		return ""
	return str(exc.call("toString"))
