class_name CompositorBackend
extends VideoBackend
## A headset's hardware decoder draws straight into a layer of the headset (OpenXR composition layer), so
## the pictures never pass through Godot: a little sharper than TextureBackend, but the headset shows the
## same picture to both eyes, so it is for films without 3D. Used when "video_backend" asks for it, and
## for such films when TextureBackend shows no picture.
## Quad layer for 2D, equirect layer for 180/360.
## Requires Android, Godot >= 4.5 and the OpenXR extension XR_KHR_android_surface_swapchain
## (Meta Quest, Pico).

const SURFACE_TIMEOUT_MS := 5000
const FLIP_PROPERTY := "XR_FB_composition_layer_image_layout/vertical_flip"

var cfg: AppConfig
var origin: Node3D
var camera: Node3D
var layer: Node3D = null
var _player := AndroidPlayer.new()
var _state := "closed"
var _path := ""
var _ended := false
var _volume := 1.0
var _visible := false
var _rig := Transform3D.IDENTITY
var _base := Transform3D.IDENTITY
var _surface_deadline := 0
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
	layer.set("sort_order", -1)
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
	_player.close()
	if layer != null:
		layer.queue_free()
		layer = null
	_ended = false
	_state = "closed"


func play() -> void:
	if _state != "ready":
		return
	if _ended:
		_player.seek(0.0)
	_ended = false
	_player.play()


func pause() -> void:
	if _state == "ready":
		_player.pause()


func is_playing() -> bool:
	return _state == "ready" and _player.is_playing()


func seek(position_s: float) -> void:
	if _state != "ready":
		return
	_ended = false
	_player.seek(position_s)


func get_position() -> float:
	if _state != "ready":
		return 0.0
	return _player.duration_s if _ended else _player.get_position()


func get_duration() -> float:
	return _player.duration_s if _player.is_open() else 0.0


func set_rate(rate: float) -> void:
	_player.set_rate(rate)


func get_rate() -> float:
	return _player.get_rate()


func set_loop(on: bool) -> bool:
	asset["loop"] = on
	_player.set_loop(on)
	return true


func set_video_visible(visible: bool) -> void:
	_visible = visible
	if layer != null:
		layer.visible = visible and _state == "ready"


func set_volume(volume: float) -> void:
	_volume = clampf(volume, 0.0, 1.0)
	if _state == "ready":
		_player.set_volume(_volume)


func set_rig_transform(t: Transform3D) -> void:
	_rig = t
	_update_layer_transform()


func info() -> Dictionary:
	var out := {
		"backend": kind(),
		"state": _state,
		"decoder": "the headset's (Android MediaPlayer), in a layer of the headset",
		"rate": _player.get_rate(),
	}
	if not _flip_note.is_empty():
		out["note"] = _flip_note
	return out


func _process(_delta: float) -> void:
	if _state == "loading":
		_try_attach()
	elif _state == "ready" and _player.has_ended():
		_player.pause()
		_ended = true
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
	var problem := _player.open(_path, surface, bool(asset.get("loop", true)), _volume)
	if not problem.is_empty():
		_state = "error"
		_fail(problem)
		return
	_state = "ready"
	set_video_visible(_visible)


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
