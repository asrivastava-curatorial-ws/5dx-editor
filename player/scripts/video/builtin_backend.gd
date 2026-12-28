class_name BuiltinBackend
extends VideoBackend
## Godot's own decoder: Ogg Theora (.ogv) films, in every layout, on every device, decoded on the
## processor. Nothing else is needed for them, which is why it stays: the films of a player without
## the FFmpeg program, and the last resort in a headset.
## Requires Godot >= 4.5 (VideoStreamPlayer seeking and speed_scale).

var cfg: AppConfig
var rig := VideoScreen.new()
var player := VideoStreamPlayer.new()
var _state := "closed"
var _playing := false
var _ended := false
var _rate := 1.0
var _visible := false
var _texture: Texture2D = null


func setup(config: AppConfig, xr_origin: Node3D, xr_camera: Node3D) -> void:
	cfg = config
	name = "BuiltinBackend"
	rig.setup(config, xr_camera, VideoScreen.SHADER_RGB)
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
	var stream := VideoStreamTheora.new()
	stream.file = path
	player.stream = stream
	player.loop = bool(new_asset.get("loop", true))
	player.volume = cfg.volume
	player.speed_scale = 1.0
	player.play()
	if not player.is_playing():
		player.stream = null
		return "cannot decode %s (not a valid Ogg Theora file?)" % path.get_file()
	player.paused = true
	_playing = false
	_ended = false
	_rate = 1.0
	asset = new_asset
	var video: Dictionary = new_asset.get("video", {})
	rig.configure(new_asset, Vector2i(int(video.get("width", 0)), int(video.get("height", 0))))
	_state = "ready"
	rig.set_shown(_visible)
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
	rig.material.set_shader_parameter("video_tex", null)
	rig.set_shown(false)


func play() -> void:
	if _state != "ready":
		return
	if not player.is_playing():
		player.play()
	player.speed_scale = _rate
	player.paused = false
	_playing = true
	_ended = false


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
		# a non-looping film that reached its end must be restarted before it can seek
		var was_paused := not _playing
		player.play()
		player.paused = was_paused
	_ended = false
	player.stream_position = clampf(position_s, 0.0, maxf(get_duration() - 0.001, 0.0))


func get_position() -> float:
	if _state != "ready":
		return 0.0
	return get_duration() if _ended else player.stream_position


func get_duration() -> float:
	return player.get_stream_length() if _state == "ready" else 0.0


func set_rate(rate: float) -> void:
	_rate = rate
	if _state == "ready" and _playing:
		player.speed_scale = rate


func get_rate() -> float:
	return _rate


func set_layout(projection: String, stereo: String, swap_eyes: bool) -> bool:
	asset["projection"] = projection
	asset["stereo"] = stereo
	asset["swap_eyes"] = swap_eyes
	rig.set_layout(projection, stereo, swap_eyes)
	return true


func set_loop(on: bool) -> bool:
	asset["loop"] = on
	player.loop = on
	return true


func set_video_visible(on: bool) -> void:
	_visible = on
	rig.set_shown(on and _state == "ready")


func set_volume(volume: float) -> void:
	player.volume = clampf(volume, 0.0, 1.0)


func set_rig_transform(t: Transform3D) -> void:
	rig.transform = t


func info() -> Dictionary:
	return {
		"backend": kind(),
		"state": _state,
		"projection": rig.projection,
		"decoder": "Theora (Godot, on the processor)",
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
		rig.material.set_shader_parameter("video_tex", tex)
	rig.refresh()


func _on_finished() -> void:
	_playing = false
	_ended = true
