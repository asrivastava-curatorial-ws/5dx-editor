extends "res://tests/test_suite.gd"
## Which backend plays which video where: a headset (hardware decoder for mono MP4, Ogg Theora for
## the rest), a PC with the FFmpeg add-on (everything), a build without either; and the fisheye
## picture of mode dome.


func cleanup() -> void:
	VideoFormat.ffmpeg_available = false


func test_nine_layouts() -> void:
	var labels: Array[String] = []
	for layout in VideoFormat.all_layouts():
		labels.append(str(layout["label"]))
	check_eq(labels.size(), 9, "nine layouts")
	for want in ["2D", "3D SBS", "3D OU", "180 mono", "180 SBS", "180 OU", "360 mono", "360 SBS", "360 OU"]:
		check(want in labels, "layout %s" % want)


func test_builtin_plays_all_layouts_from_ogv() -> void:
	VideoFormat.ffmpeg_available = false
	for layout in VideoFormat.all_layouts():
		var c := VideoFormat.choose_backend("auto", layout["projection"], layout["stereo"], "ogv", true)
		check_eq(c["backend"], "builtin", "%s .ogv -> builtin" % layout["label"])
	check_eq(VideoFormat.builtin_containers(), ["ogv"], "without the FFmpeg add-on: .ogv only")


func test_a_headset_plays_mono_mp4_with_its_hardware_decoder() -> void:
	VideoFormat.ffmpeg_available = false
	for layout in VideoFormat.all_layouts():
		var c := VideoFormat.choose_backend("auto", layout["projection"], layout["stereo"], "mp4", true)
		if layout["stereo"] == "mono":
			check_eq(c["backend"], "compositor", "%s .mp4 -> compositor" % layout["label"])
		else:
			check_eq(c["backend"], "", "%s .mp4 is refused on a headset" % layout["label"])
			check(str(c["reason"]).contains(".ogv"), "explains the fix: %s" % c["reason"])
	var forced := VideoFormat.choose_backend("builtin", "flat", "mono", "mp4", true)
	check_eq(forced["backend"], "", "builtin without the add-on cannot decode mp4")
	check(str(forced["reason"]).contains("Ogg Theora"), "and says what it plays")


func test_a_pc_plays_everything_with_the_ffmpeg_add_on() -> void:
	VideoFormat.ffmpeg_available = true
	check_eq(VideoFormat.builtin_containers(), ["ogv", "mp4", "mkv", "webm"], "the containers it plays")
	for layout in VideoFormat.all_layouts():
		for container in ["mp4", "mkv", "webm", "ogv"]:
			var c := VideoFormat.choose_backend("auto", layout["projection"], layout["stereo"], container, false)
			check_eq(c["backend"], "builtin", "%s .%s on a PC -> builtin" % [layout["label"], container])
	var mp4 := VideoFormat.choose_backend("auto", "360", "sbs", "mp4", false)
	check(str(mp4["reason"]).contains("FFmpeg add-on"), "through the add-on: %s" % mp4["reason"])
	var ogv := VideoFormat.choose_backend("auto", "360", "sbs", "ogv", false)
	check(str(ogv["reason"]).contains("Ogg Theora"), "Theora stays Godot's own: %s" % ogv["reason"])
	var avi := VideoFormat.choose_backend("auto", "flat", "mono", "avi", false)
	check_eq(avi["backend"], "", "not every container")


func test_a_pc_without_the_add_on_says_what_is_missing() -> void:
	VideoFormat.ffmpeg_available = false
	var c := VideoFormat.choose_backend("auto", "flat", "mono", "mp4", false)
	check_eq(c["backend"], "", "no decoder for .mp4")
	check(str(c["reason"]).contains("FFmpeg add-on"), "names the add-on: %s" % c["reason"])
	check(str(c["reason"]).contains(".ogv"), "and what plays everywhere")
	var forced := VideoFormat.choose_backend("compositor", "flat", "mono", "mp4", false)
	check_eq(forced["backend"], "", "no hardware decoder on a PC")


func test_container_and_aspect() -> void:
	check_eq(VideoFormat.container_of({"video": {"container": "", "filename": "a.MOV"}}), "mp4", "mov is mp4")
	check_eq(VideoFormat.container_of({"video": {"container": "ogv"}}), "ogv", "server value")
	check(VideoFormat.needs_ffmpeg("mp4") and not VideoFormat.needs_ffmpeg("ogv"), "which need the add-on")
	check_near(VideoFormat.eye_aspect("sbs", 3840, 1080, 0.0), 16.0 / 9.0, 1e-6, "full SBS")
	check_near(VideoFormat.eye_aspect("sbs", 1920, 1080, 0.0), 16.0 / 9.0, 1e-6, "half SBS")
	check_near(VideoFormat.eye_aspect("ou", 1920, 2160, 0.0), 16.0 / 9.0, 1e-6, "full OU")
	check_near(VideoFormat.eye_aspect("mono", 1920, 800, 2.0), 2.0, 1e-9, "override")


func _dome(uv: Vector2, aspect: float, fov: float, tilt: float, yaw: float, projection: String) -> Dictionary:
	return VideoFormat.dome_lookup(uv, aspect, fov, tilt, yaw, projection)


func _check_uv(found: Dictionary, want: Vector2, message: String) -> void:
	check(found["inside"], "%s: inside" % message)
	var got: Vector2 = found["uv"]
	check_near(got.x, want.x, 1e-4, "%s: u" % message)
	check_near(got.y, want.y, 1e-4, "%s: v" % message)


func test_dome_fisheye_directions() -> void:
	var up: Dictionary = _dome(Vector2(0.5, 0.5), 1.0, 180.0, 0.0, 0.0, "360")
	check_near((up["direction"] as Vector3).y, 1.0, 1e-6, "the centre of the picture looks straight up")
	_check_uv(_dome(Vector2(0.5, 1.0), 1.0, 180.0, 0.0, 0.0, "360"), Vector2(0.5, 0.5), "bottom = ahead")
	_check_uv(_dome(Vector2(1.0, 0.5), 1.0, 180.0, 0.0, 0.0, "360"), Vector2(0.75, 0.5), "right = right")
	_check_uv(_dome(Vector2(0.0, 0.5), 1.0, 180.0, 0.0, 0.0, "360"), Vector2(0.25, 0.5), "left = left")
	_check_uv(_dome(Vector2(0.5, 0.5), 1.0, 180.0, 90.0, 0.0, "360"), Vector2(0.5, 0.5), "tilt 90: centre ahead")
	_check_uv(_dome(Vector2(0.5, 0.5), 1.0, 180.0, 30.0, 0.0, "360"), Vector2(0.5, 1.0 / 6.0), "tilt 30")
	_check_uv(_dome(Vector2(0.5, 1.0), 1.0, 180.0, 0.0, 90.0, "360"), Vector2(0.75, 0.5), "yaw 90: right ahead")
	_check_uv(_dome(Vector2(0.5, 1.0), 1.0, 220.0, 0.0, 0.0, "360"), Vector2(0.5, 0.5 + 20.0 / 180.0), "220 deg")


func test_dome_fisheye_circle() -> void:
	check(not _dome(Vector2(0.0, 0.0), 1.0, 180.0, 0.0, 0.0, "360")["inside"], "a corner is outside the circle")
	check(not _dome(Vector2(0.05, 0.5), 16.0 / 9.0, 180.0, 0.0, 0.0, "360")["inside"], "16:9: beside the circle")
	var rim := Vector2(0.5 - 0.5 * 9.0 / 16.0, 0.5)
	_check_uv(_dome(rim, 16.0 / 9.0, 180.0, 0.0, 0.0, "360"), Vector2(0.25, 0.5), "16:9: the circle's left rim")
	check(not _dome(Vector2(0.5, 0.1), 1.0, 180.0, 0.0, 0.0, "180")["inside"], "behind a 180 video: black")
	_check_uv(_dome(Vector2(0.5, 0.5), 1.0, 180.0, 90.0, 0.0, "180"), Vector2(0.5, 0.5), "180, tilt 90: centre")


func test_dome_only_for_180_and_360() -> void:
	var cfg := AppConfig.new()
	cfg.mode = "dome"
	check(VideoFormat.dome_fisheye(cfg, "360"), "360 in a dome: fisheye")
	check(VideoFormat.dome_fisheye(cfg, "180"), "180 in a dome: fisheye")
	check(not VideoFormat.dome_fisheye(cfg, "flat"), "a flat video (a domemaster file) as it is")
	cfg.dome_projection = "view"
	check(not VideoFormat.dome_fisheye(cfg, "360"), "view: the camera view")
	cfg.mode = "flat"
	cfg.dome_projection = "fisheye"
	check(not VideoFormat.dome_fisheye(cfg, "360"), "only in mode dome")
