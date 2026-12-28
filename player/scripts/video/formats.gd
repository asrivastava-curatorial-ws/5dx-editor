class_name VideoFormat
extends RefCounted
## Which films 5Dx Player shows, and with what (documented in VIDEO_FORMATS.md).
##
## Nine layouts = 3 projections x 3 stereo modes:
##   flat/mono = 2D, flat/sbs = 3D SBS, flat/ou = 3D OU,
##   180/mono, 180/sbs, 180/ou, 360/mono, 360/sbs, 360/ou.
## Four ways to play one ("backends"):
##   ffmpeg     - a PC: the FFmpeg program beside the player (or the computer's own) decodes, the
##                player draws. Every layout, nearly every film: H.264, H.265, VP9, AV1, ProRes ...
##   texture    - a headset: Android's MediaPlayer (the headset's hardware decoder) draws into a
##                texture, the player shows it to each eye. Every layout, whatever the headset decodes.
##   compositor - a headset: the same decoder draws into a layer of the headset itself (OpenXR). A
##                little sharper, but both eyes get the same picture: films without 3D only.
##   builtin    - Godot's own decoder: Ogg Theora (.ogv), every layout, everywhere.
## The first three also play .ogv where they can; builtin is what is left when nothing else is there.

const PROJECTIONS := ["flat", "180", "360"]
const STEREO_MODES := ["mono", "sbs", "ou"]
const BACKEND_FFMPEG := "ffmpeg"
const BACKEND_TEXTURE := "texture"
const BACKEND_COMPOSITOR := "compositor"
const BACKEND_BUILTIN := "builtin"
const THEORA_CONTAINERS := ["ogv"]
## What the FFmpeg program is asked to open (it knows many more; these are the endings the player lists).
const FFMPEG_CONTAINERS := ["mp4", "mkv", "webm", "ts", "avi", "mpg", "wmv", "flv", "mxf", "ogv"]
## What Android's MediaPlayer opens.
const ANDROID_CONTAINERS := ["mp4", "mkv", "webm", "ts"]
const PROJECTION_CODES := {"flat": 0, "180": 1, "360": 2}
## video_mapping.gdshaderinc: a 180/360 film shown as a fisheye (domemaster) picture (mode dome)
const PROJECTION_DOME := 3
const STEREO_CODES := {"mono": 0, "sbs": 1, "ou": 2}
const PROJECTION_WORDS := {"flat": "Flat", "180": "180°", "360": "360°"}
const STEREO_WORDS := {"mono": "2D", "sbs": "3D side by side", "ou": "3D over-under"}


## What this device has to play films with (app.gd asks once, before anything is played):
## {"ffmpeg": the program was found, "android": MediaPlayer, "layers": OpenXR layers on Android}.
static func device(ffmpeg: bool, layers: bool) -> Dictionary:
	return {"ffmpeg": ffmpeg, "android": OS.get_name() == "Android", "layers": layers}


## The containers a player with this device plays, for the Control Server.
static func containers(with: Dictionary) -> Array:
	var out: Array = THEORA_CONTAINERS.duplicate()
	var more: Array = []
	if bool(with.get("ffmpeg", false)):
		more = FFMPEG_CONTAINERS
	elif bool(with.get("android", false)):
		more = ANDROID_CONTAINERS
	for name: String in more:
		if not name in out:
			out.append(name)
	return out


static func label(projection: String, stereo: String) -> String:
	if projection == "flat":
		return "2D" if stereo == "mono" else "3D %s" % stereo.to_upper()
	return "%s %s" % [projection, "mono" if stereo == "mono" else stereo.to_upper()]


## The layout in words, for people: "360°  3D over-under", "Flat  2D".
static func words(projection: String, stereo: String) -> String:
	return "%s · %s" % [str(PROJECTION_WORDS.get(projection, projection)), str(STEREO_WORDS.get(stereo, stereo))]


static func all_layouts() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for projection in PROJECTIONS:
		for stereo in STEREO_MODES:
			out.append({"projection": projection, "stereo": stereo, "label": label(projection, stereo)})
	return out


## Container of a programme asset ("mp4", "ogv", ...), from the server metadata or the file name.
static func container_of(asset: Dictionary) -> String:
	var video: Dictionary = asset.get("video", {})
	var container := str(video.get("container", "")).to_lower()
	if container.is_empty():
		container = str(video.get("filename", "")).get_extension().to_lower()
	match container:
		"m4v", "mov", "qt", "3gp":
			return "mp4"
		"ogg":
			return "ogv"
		"m2ts", "mts":
			return "ts"
		"mpeg", "m2v", "vob":
			return "mpg"
	return container


## The ways this device can play a film, the best one first: {"backends": [...], "reason": why there is
## none}. The player tries them in this order until one shows the film. preference: "auto", or one
## of the four names, which is then the only one tried.
static func candidates(
	preference: String, projection: String, stereo: String, container: String, with: Dictionary
) -> Dictionary:
	var none: Array[String] = []
	if not projection in PROJECTIONS or not stereo in STEREO_MODES:
		return {"backends": none, "reason": "unknown layout %s/%s" % [projection, stereo]}
	var able: Array[String] = []
	var theora := container in THEORA_CONTAINERS
	if bool(with.get("ffmpeg", false)) and (container in FFMPEG_CONTAINERS or container.is_empty()):
		able.append(BACKEND_FFMPEG)
	if bool(with.get("android", false)) and container in ANDROID_CONTAINERS:
		able.append(BACKEND_TEXTURE)
		if stereo == "mono" and bool(with.get("layers", false)):
			able.append(BACKEND_COMPOSITOR)
	if theora:
		able.append(BACKEND_BUILTIN)
	if preference != "auto":
		if preference in able:
			var only: Array[String] = [preference]
			return {"backends": only, "reason": "chosen in the settings (video_backend)"}
		return {"backends": none, "reason": "video_backend = %s cannot play this film (%s .%s) here" % [
			preference, label(projection, stereo), container]}
	return {"backends": able, "reason": "" if not able.is_empty() else why_not(container, with)}


## Why a film cannot be played on this device at all, in a sentence.
static func why_not(container: String, with: Dictionary) -> String:
	if bool(with.get("android", false)):
		return "a headset plays .mp4, .mkv, .webm and .ogv films, not .%s" % container
	if container in FFMPEG_CONTAINERS:
		return (
			"this needs the FFmpeg program, which was not found: put it beside the player or install it"
			+ " (Ubuntu: sudo apt install ffmpeg). Without it only .ogv films play"
		)
	return "the player does not know .%s files" % container


## Size of the screen quad of a flat video: in the flat and dome modes it fills the window (fitted to
## the picture's aspect) at the configured distance; in a headset it is the configured screen width.
static func screen_size(cfg: AppConfig, camera: Node3D, aspect: float) -> Vector2:
	var a := maxf(aspect, 0.1)
	if cfg.mode in ["flat", "dome"] and camera is Camera3D and camera.is_inside_tree():
		var cam := camera as Camera3D
		var view := cam.get_viewport().get_visible_rect().size
		var h := 2.0 * cfg.flat_screen_distance_m * tan(deg_to_rad(cam.fov) * 0.5)
		var w := h * view.x / maxf(view.y, 1.0)
		return Vector2(w, w / a) if w / a <= h else Vector2(h * a, h)
	return Vector2(cfg.flat_screen_width_m, cfg.flat_screen_width_m / a)


## Display aspect ratio (width / height) of one eye's picture for flat layouts.
## SBS: "full" SBS when the frame is at least 3:1 (each eye w/2 x h), otherwise "half" SBS (squeezed).
## OU:  "full" OU when the frame is at most 1:1 (each eye w x h/2), otherwise "half" OU.
static func eye_aspect(stereo: String, width: int, height: int, override_aspect: float = 0.0) -> float:
	if override_aspect > 0.0:
		return override_aspect
	if width <= 0 or height <= 0:
		return 16.0 / 9.0
	var w := float(width)
	var h := float(height)
	match stereo:
		"sbs":
			return (w / 2.0) / h if w / h >= 3.0 else w / h
		"ou":
			return w / (h / 2.0) if w / h <= 1.0 else w / h
	return w / h


## Mode dome: a 180/360 video is turned into a fisheye (domemaster) picture (dome_projection
## "fisheye"); a flat video - a domemaster file, a wide picture - is shown as it is.
static func dome_fisheye(cfg: AppConfig, projection: String) -> bool:
	return cfg.mode == "dome" and cfg.dome_projection == "fisheye" and projection in ["180", "360"]


## Keeps a fisheye picture filling the window: a quad of the window's size in front of the camera
## (made again when the window's size changes) and the dome settings of the shader, which can change
## while the player runs (app.gd: arrow keys, Page Up/Down, + and -). Returns the window size fitted.
static func update_dome(
	cfg: AppConfig, camera: Node3D, screen: MeshInstance3D, material: ShaderMaterial, fitted: Vector2
) -> Vector2:
	var cam := camera as Camera3D
	if cam == null or not cam.is_inside_tree() or not screen.is_inside_tree():
		return fitted
	var view := cam.get_viewport().get_visible_rect().size
	var aspect := view.x / maxf(view.y, 1.0)
	if view != fitted or not (screen.mesh is QuadMesh):
		var quad := QuadMesh.new()
		quad.size = screen_size(cfg, cam, aspect)
		screen.mesh = quad
	var ahead := Transform3D(Basis.IDENTITY, Vector3(0.0, 0.0, -cfg.flat_screen_distance_m))
	screen.global_transform = cam.global_transform * ahead
	material.set_shader_parameter("screen_aspect", aspect)
	material.set_shader_parameter("dome_fov", deg_to_rad(cfg.dome_fov_deg))
	material.set_shader_parameter("dome_tilt", deg_to_rad(cfg.dome_tilt_deg))
	material.set_shader_parameter("dome_yaw", deg_to_rad(cfg.dome_yaw_deg))
	return view


## The point of a 180/360 video that a point of the fisheye picture shows: the shader's mapping
## (projection_mode 3), for the tests. uv: 0..1 across the window, y down; aspect: width / height.
## Returns {"inside", "uv", "direction"}; inside is false outside the circle or outside a 180 video.
static func dome_lookup(
	uv: Vector2, aspect: float, fov_deg: float, tilt_deg: float, yaw_deg: float, projection: String
) -> Dictionary:
	var p := (uv - Vector2(0.5, 0.5)) * 2.0
	if aspect >= 1.0:
		p.x *= aspect
	else:
		p.y /= aspect
	var r := p.length()
	var theta := r * deg_to_rad(fov_deg) * 0.5
	var k := sin(theta) / r if r > 0.000001 else 0.0
	var d := Vector3(p.x * k, cos(theta), -p.y * k)
	var t := deg_to_rad(tilt_deg)
	d = Vector3(d.x, d.y * cos(t) + d.z * sin(t), -d.y * sin(t) + d.z * cos(t))
	var w := deg_to_rad(yaw_deg)
	d = Vector3(d.x * cos(w) - d.z * sin(w), d.y, d.x * sin(w) + d.z * cos(w))
	var lon := atan2(d.x, -d.z)
	var lat := asin(clampf(d.y, -1.0, 1.0))
	var inside := r <= 1.0
	var out_uv := Vector2(0.5 + lon / TAU, 0.5 - lat / PI)
	if projection == "180":
		out_uv.x = 0.5 + lon / PI
		inside = inside and absf(lon) <= PI * 0.5 + 0.000001
	return {"inside": inside, "uv": out_uv, "direction": d}
