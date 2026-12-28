extends "res://tests/test_suite.gd"
## Which way of playing takes which film where: a PC with FFmpeg, a headset (its hardware decoder, drawn
## by the player or by OpenXR), any device without either; and the fisheye picture of mode dome.

const PC := {"ffmpeg": true, "android": false, "layers": false}
const BARE_PC := {"ffmpeg": false, "android": false, "layers": false}
const HEADSET := {"ffmpeg": false, "android": true, "layers": true}


func _ways(with: Dictionary, projection: String, stereo: String, container: String, chosen: String = "auto") -> Array:
	return VideoFormat.candidates(chosen, projection, stereo, container, with)["backends"]


func test_nine_layouts() -> void:
	var labels: Array[String] = []
	for layout in VideoFormat.all_layouts():
		labels.append(str(layout["label"]))
	check_eq(labels.size(), 9, "nine layouts")
	for want in ["2D", "3D SBS", "3D OU", "180 mono", "180 SBS", "180 OU", "360 mono", "360 SBS", "360 OU"]:
		check(want in labels, "layout %s" % want)
	check_eq(VideoFormat.words("360", "ou"), "360° · 3D over-under", "a layout in words")


func test_a_pc_plays_every_film_with_ffmpeg() -> void:
	for layout in VideoFormat.all_layouts():
		for container in ["mp4", "mkv", "webm", "ts", "avi"]:
			check_eq(_ways(PC, layout["projection"], layout["stereo"], container), ["ffmpeg"],
				"%s .%s on a PC" % [layout["label"], container])
		check_eq(_ways(PC, layout["projection"], layout["stereo"], "ogv"), ["ffmpeg", "builtin"],
			"%s .ogv: FFmpeg, else Godot's own decoder" % layout["label"])
	check("mp4" in VideoFormat.containers(PC) and "ogv" in VideoFormat.containers(PC), "what it tells the server")


func test_a_headset_plays_3d_mp4_too() -> void:
	for layout in VideoFormat.all_layouts():
		var ways := _ways(HEADSET, layout["projection"], layout["stereo"], "mp4")
		if layout["stereo"] == "mono":
			check_eq(ways, ["texture", "compositor"], "%s .mp4: drawn by the player, else by OpenXR" % layout["label"])
		else:
			check_eq(ways, ["texture"], "%s .mp4: each eye gets its own half" % layout["label"])
		check_eq(_ways(HEADSET, layout["projection"], layout["stereo"], "ogv"), ["builtin"], "%s .ogv" % layout["label"])
	var avi := VideoFormat.candidates("auto", "flat", "mono", "avi", HEADSET)
	check_eq(avi["backends"], [], "Android does not open .avi")
	check(str(avi["reason"]).contains(".mp4"), "and the player says what it does open: %s" % avi["reason"])


func test_a_pc_without_ffmpeg_says_what_is_missing() -> void:
	var mp4 := VideoFormat.candidates("auto", "flat", "mono", "mp4", BARE_PC)
	check_eq(mp4["backends"], [], "nothing decodes .mp4")
	check(str(mp4["reason"]).contains("FFmpeg program"), "names what is missing: %s" % mp4["reason"])
	check_eq(_ways(BARE_PC, "360", "sbs", "ogv"), ["builtin"], ".ogv plays everywhere")
	check_eq(VideoFormat.containers(BARE_PC), ["ogv"], "and only that is told to the server")


func test_one_way_can_be_chosen() -> void:
	check_eq(_ways(HEADSET, "360", "mono", "mp4", "compositor"), ["compositor"], "only that one is tried")
	var wrong := VideoFormat.candidates("compositor", "360", "sbs", "mp4", HEADSET)
	check_eq(wrong["backends"], [], "an OpenXR layer shows both eyes the same: no 3D")
	check(str(wrong["reason"]).contains("video_backend"), "names the setting: %s" % wrong["reason"])
	check_eq(VideoFormat.candidates("auto", "cube", "mono", "mp4", PC)["backends"], [], "an unknown layout")


func test_container_and_aspect() -> void:
	check_eq(VideoFormat.container_of({"video": {"container": "", "filename": "a.MOV"}}), "mp4", "mov is mp4")
	check_eq(VideoFormat.container_of({"video": {"container": "ogv"}}), "ogv", "server value")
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
