class_name TextureBackend
extends VideoBackend
## A headset's hardware decoder, for films of every layout: Android's MediaPlayer draws the film into a
## texture (SurfaceTexture -> Godot's ExternalTexture), and the shader shows each eye its part of it.
## That is what makes 3D films play in a headset from an ordinary MP4 (H.264, H.265, VP9, AV1 -
## whatever the headset decodes).
##
## Requires Android and the Compatibility renderer (OpenGL ES 3). Godot draws and runs its scripts in
## the same thread on Android, so the texture is refreshed here, in _process, with the OpenGL context
## it belongs to.

const FIRST_PICTURE_MS := 2500  # then the player is started for a moment ...
const NO_PICTURE_MS := 9000  # ... and then this film cannot be shown this way

var cfg: AppConfig
var rig := VideoScreen.new()
var _player := AndroidPlayer.new()
var _texture: ExternalTexture = null
var _surface_texture: Variant = null
var _surface: Variant = null
var _area_reader: Variant = null
var _area := PackedFloat32Array()
var _state := "closed"
var _picture := Vector2i.ZERO
var _visible := false
var _ended := false
var _opened_msec := 0
var _nudged := false
var _stamp := 0
var _pictures := 0
var _note := ""


## True when this device can use the backend.
static func available() -> bool:
	return OS.get_name() == "Android" and ClassDB.class_exists("ExternalTexture")


func setup(config: AppConfig, xr_origin: Node3D, xr_camera: Node3D) -> void:
	cfg = config
	name = "TextureBackend"
	rig.setup(config, xr_camera, VideoScreen.SHADER_EXTERNAL)
	xr_origin.add_child(rig)


func kind() -> String:
	return VideoFormat.BACKEND_TEXTURE


func open(path: String, new_asset: Dictionary) -> String:
	close()
	if not FileAccess.file_exists(path) and not path.begins_with("/"):
		return "video file missing: %s" % path
	var video: Dictionary = new_asset.get("video", {})
	_picture = Vector2i(maxi(int(video.get("width", 0)), 0), maxi(int(video.get("height", 0)), 0))
	if _picture.x == 0 or _picture.y == 0:
		var seen := AndroidPlayer.look_at_film(path)
		_picture = Vector2i(maxi(int(seen["width"]), 16), maxi(int(seen["height"]), 16))
	var problem := _make_surface()
	if problem.is_empty():
		problem = _player.open(path, _surface, bool(new_asset.get("loop", true)), 0.0)
	if not problem.is_empty():
		close()
		return problem
	asset = new_asset
	rig.configure(new_asset, _picture)
	rig.material.set_shader_parameter("video_tex", _texture)
	_show_area(PackedFloat32Array())
	_state = "loading"
	_opened_msec = Time.get_ticks_msec()
	_nudged = false
	_stamp = 0
	_pictures = 0
	_ended = false
	_note = ""
	_player.seek(0.0)  # a prepared player shows the picture it is sent to
	return ""


func open_state() -> String:
	return _state


func close() -> void:
	_player.close()
	for thing: Variant in [_surface, _surface_texture]:
		if thing != null:
			thing.call("release")
			AndroidPlayer.complaint()
	_surface = null
	_surface_texture = null
	_area_reader = null
	rig.set_shown(false)
	rig.material.set_shader_parameter("video_tex", null)
	_texture = null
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


func set_layout(projection: String, stereo: String, swap_eyes: bool) -> bool:
	asset["projection"] = projection
	asset["stereo"] = stereo
	asset["swap_eyes"] = swap_eyes
	rig.set_layout(projection, stereo, swap_eyes)
	return true


func set_loop(on: bool) -> bool:
	asset["loop"] = on
	_player.set_loop(on)
	return true


func set_video_visible(on: bool) -> void:
	_visible = on
	rig.set_shown(on and _state == "ready")


func set_volume(volume: float) -> void:
	if _state == "ready":
		_player.set_volume(volume)


func set_rig_transform(t: Transform3D) -> void:
	rig.transform = t


func info() -> Dictionary:
	var out := {
		"backend": kind(),
		"state": _state,
		"projection": rig.projection,
		"decoder": "the headset's (Android MediaPlayer)",
		"picture": "%d x %d, %d pictures so far" % [_picture.x, _picture.y, _pictures],
		"rate": _player.get_rate(),
	}
	if not _note.is_empty():
		out["note"] = _note
	return out


func dispose() -> void:
	close()
	rig.queue_free()
	queue_free()


func _process(_delta: float) -> void:
	if not _state in ["loading", "ready"] or _surface_texture == null:
		return
	rig.refresh()
	_surface_texture.call("updateTexImage")
	var problem := AndroidPlayer.complaint()
	if not problem.is_empty():
		_state = "error"
		_fail("the headset's picture cannot be shown: %s" % problem)
		return
	var stamp: Variant = _surface_texture.call("getTimestamp")
	if stamp != null and int(stamp) != _stamp:
		_stamp = int(stamp)
		_pictures += 1
		if _pictures <= 3 or _pictures % 300 == 0:
			_show_area(_read_area())
	if _state == "loading":
		_load()
	elif _player.has_ended():
		_player.pause()
		_ended = true


## Waits for the first picture. A player that shows none while it stands still is started for a moment.
func _load() -> void:
	var waited := Time.get_ticks_msec() - _opened_msec
	if _pictures > 0:
		if _nudged:
			_player.pause()
			_player.seek(0.0)
		_state = "ready"
		_player.set_volume(cfg.volume)
		rig.set_shown(_visible)
	elif waited > NO_PICTURE_MS:
		_state = "error"
		_fail("the headset's decoder shows no picture of this film (a kind of video it does not know?)")
	elif waited > FIRST_PICTURE_MS and not _nudged:
		_nudged = true
		_player.play()


## The texture Android draws into, and the Surface MediaPlayer wants. Returns "" or what went wrong.
func _make_surface() -> String:
	_texture = ExternalTexture.new()
	_texture.size = Vector2(_picture)
	var id := _texture.get_external_texture_id()
	if id == 0:
		return "Godot gave no texture for the headset's decoder"
	var textures: Variant = JavaClassWrapper.wrap("android.graphics.SurfaceTexture")
	var surfaces: Variant = JavaClassWrapper.wrap("android.view.Surface")
	if textures == null or surfaces == null:
		return "this device has no SurfaceTexture"
	_surface_texture = textures.SurfaceTexture(id)
	var problem := AndroidPlayer.complaint()
	if not problem.is_empty() or _surface_texture == null:
		return "no surface for the headset's decoder: %s" % problem
	_surface_texture.call("setDefaultBufferSize", _picture.x, _picture.y)
	_surface = surfaces.Surface(_surface_texture)
	problem = AndroidPlayer.complaint()
	return "" if problem.is_empty() and _surface != null else "no surface for the headset's decoder: %s" % problem


## A decoder's buffers can be a little larger than the picture (1088 lines for 1080), and a film that was
## filmed upright lies on its side in them. SurfaceTexture knows; the 4 x 4 matrix it gives is read here.
## JavaClassWrapper copies arrays on their way into Java, so an array that Java fills never comes back.
## Therefore a FloatBuffer, which stays in Java, lends its array: "fill the array of this buffer" is put
## together from two method handles, and the buffer's numbers are then read one by one.
func _read_area() -> PackedFloat32Array:
	var out := PackedFloat32Array()
	var buffers: Variant = JavaClassWrapper.wrap("java.nio.FloatBuffer")
	var classes: Variant = JavaClassWrapper.wrap("java.lang.Class")
	var handles: Variant = JavaClassWrapper.wrap("java.lang.invoke.MethodHandles")
	if buffers == null or classes == null or handles == null:
		return out
	var buffer: Variant = buffers.allocate(16)
	if _area_reader == null:
		var array_class: Variant = classes.forName("[F")
		var texture_class: Variant = classes.forName("android.graphics.SurfaceTexture")
		var buffer_class: Variant = classes.forName("java.nio.FloatBuffer")
		var lookup: Variant = handles.publicLookup()
		for thing: Variant in [array_class, texture_class, buffer_class, lookup]:
			if thing == null:
				return _no_area()
		var fill: Variant = texture_class.call("getMethod", "getTransformMatrix", [array_class])
		var lend: Variant = buffer_class.call("getMethod", "array", [])
		if fill == null or lend == null:
			return _no_area()
		fill = lookup.call("unreflect", fill)
		lend = lookup.call("unreflect", lend)
		if fill == null or lend == null:
			return _no_area()
		fill = fill.call("bindTo", _surface_texture)
		if fill != null:
			_area_reader = handles.filterArguments(fill, 0, [lend])
		if _area_reader == null:
			return _no_area()
	_area_reader.call("invokeWithArguments", [buffer])
	if not AndroidPlayer.complaint().is_empty():
		return _no_area()
	for i in 16:
		out.append(float(buffer.call("get", i)))
	return out


func _no_area() -> PackedFloat32Array:
	AndroidPlayer.complaint()
	_note = "the exact picture area is unknown: a thin line at an edge is possible"
	return PackedFloat32Array()


func _show_area(matrix: PackedFloat32Array) -> void:
	_area = matrix
	var rows := area_rows(matrix)
	rig.material.set_shader_parameter("picture_u", rows[0])
	rig.material.set_shader_parameter("picture_v", rows[1])


## SurfaceTexture's matrix (columns of 4) turned into what the shader wants. The matrix takes a point of
## the picture with y up; the shader's v goes down. Returns [u row, v row]: texture u = row . (u, v, 1).
static func area_rows(m: PackedFloat32Array) -> Array[Vector3]:
	if m.size() != 16 or is_zero_approx(m[0] * m[5] - m[1] * m[4]):
		return [Vector3(1.0, 0.0, 0.0), Vector3(0.0, 1.0, 0.0)]
	return [Vector3(m[0], -m[4], m[4] + m[12]), Vector3(m[1], -m[5], m[5] + m[13])]
