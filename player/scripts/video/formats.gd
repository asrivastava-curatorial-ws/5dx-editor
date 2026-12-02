class_name VideoFormat
extends RefCounted
## The 5Dx Player video format matrix (documented in VIDEO_FORMATS.md).
##
## Nine layouts = 3 projections x 3 stereo modes:
##   flat/mono = 2D, flat/sbs = 3D SBS, flat/ou = 3D OU,
##   180/mono, 180/sbs, 180/ou, 360/mono, 360/sbs, 360/ou.
## Two playback backends:
##   compositor - Android MediaPlayer (the headset's hardware decoder) drawing into an OpenXR
##                composition layer. Containers: .mp4 (H.264/H.265 as supported by the headset).
##                Mono layouts only, because an OpenXR quad/equirect layer shows the same image to
##                both eyes.
##   builtin    - Godot's VideoStreamPlayer drawn by video_projection.gdshader, which selects the eye
##                half per view (VIEW_INDEX). All nine layouts. It plays Ogg Theora (.ogv) by itself
##                and, where the FFmpeg add-on is installed (the Windows and Linux builds:
##                addons/ffmpeg, EIRTeam.FFmpeg), also .mp4, .mkv and .webm.

const PROJECTIONS := ["flat", "180", "360"]
const STEREO_MODES := ["mono", "sbs", "ou"]
const BACKEND_BUILTIN := "builtin"
const BACKEND_COMPOSITOR := "compositor"
const THEORA_CONTAINERS := ["ogv"]
const FFMPEG_CONTAINERS := ["mp4", "mkv", "webm"]
const COMPOSITOR_CONTAINERS := ["mp4"]
## The video stream class of the FFmpeg add-on (a GDExtension; absent from the headset builds).
const FFMPEG_STREAM_CLASS := "FFmpegVideoStream"
const PROJECTION_CODES := {"flat": 0, "180": 1, "360": 2}
## video_projection.gdshader: a 180/360 video shown as a fisheye (domemaster) picture (mode dome)
const PROJECTION_DOME := 3
const STEREO_CODES := {"mono": 0, "sbs": 1, "ou": 2}

## Set at start-up by detect_ffmpeg(): the FFmpeg add-on is installed and its library loaded.
static var ffmpeg_available := false


## Looks for the FFmpeg add-on (app.gd calls this once, before anything is played).
static func detect_ffmpeg() -> bool:
	ffmpeg_available = ClassDB.class_exists(FFMPEG_STREAM_CLASS) and ClassDB.can_instantiate(FFMPEG_STREAM_CLASS)
	return ffmpeg_available


## The containers the builtin backend plays on this device.
static func builtin_containers() -> Array:
	return (THEORA_CONTAINERS + FFMPEG_CONTAINERS) if ffmpeg_available else THEORA_CONTAINERS


## True for a container the builtin backend plays through the FFmpeg add-on.
static func needs_ffmpeg(container: String) -> bool:
	return container in FFMPEG_CONTAINERS


static func label(projection: String, stereo: String) -> String:
	if projection == "flat":
		return "2D" if stereo == "mono" else "3D %s" % stereo.to_upper()
	return "%s %s" % [projection, "mono" if stereo == "mono" else stereo.to_upper()]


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
		"m4v", "mov":
			return "mp4"
		"ogg":
			return "ogv"
	return container


static func supported_by(backend: String, projection: String, stereo: String, container: String) -> bool:
	if not projection in PROJECTIONS or not stereo in STEREO_MODES:
		return false
	if backend == BACKEND_BUILTIN:
		return container in builtin_containers()
	if backend == BACKEND_COMPOSITOR:
		return container in COMPOSITOR_CONTAINERS and stereo == "mono"
	return false


## Picks the playback backend for a programme.
## Returns {"backend": "builtin"|"compositor"|"", "reason": explanation}.
static func choose_backend(
	preference: String, projection: String, stereo: String, container: String, compositor_available: bool
) -> Dictionary:
	var name := label(projection, stereo)
	if not projection in PROJECTIONS or not stereo in STEREO_MODES:
		return {"backend": "", "reason": "unknown layout %s/%s" % [projection, stereo]}
	var compositor_ok := supported_by(BACKEND_COMPOSITOR, projection, stereo, container)
	var builtin_ok := supported_by(BACKEND_BUILTIN, projection, stereo, container)
	var builtin_how := "FFmpeg add-on" if needs_ffmpeg(container) else "Ogg Theora"
	match preference:
		"builtin":
			if builtin_ok:
				return {"backend": BACKEND_BUILTIN, "reason": "configured (%s)" % builtin_how}
			if needs_ffmpeg(container):
				return {
					"backend": "",
					"reason": "builtin backend without the FFmpeg add-on plays Ogg Theora (.ogv) only, not .%s" % container,
				}
			return {"backend": "", "reason": "unsupported container .%s" % container}
		"compositor":
			if not compositor_ok:
				return {
					"backend": "",
					"reason": "compositor backend plays mono .mp4 only (got %s .%s)" % [name, container],
				}
			if not compositor_available:
				return {"backend": "", "reason": "compositor backend needs Android + an OpenXR session"}
			return {"backend": BACKEND_COMPOSITOR, "reason": "configured"}
	if compositor_ok and compositor_available:
		return {"backend": BACKEND_COMPOSITOR, "reason": "hardware decoder for %s .%s" % [name, container]}
	if builtin_ok:
		return {"backend": BACKEND_BUILTIN, "reason": "%s for %s .%s" % [builtin_how, name, container]}
	if not needs_ffmpeg(container):
		return {"backend": "", "reason": "unsupported container .%s" % container}
	if compositor_available:
		# a headset: its hardware decoder is there, but it shows mono .mp4 only
		return {
			"backend": "",
			"reason": "%s .%s: a headset plays mono .mp4 only; encode this one as Ogg Theora (.ogv), see VIDEO_FORMATS.md" % [
				name, container],
		}
	return {
		"backend": "",
		"reason": (
			"%s .%s cannot be played here: no hardware decoder (a headset with OpenXR running) and no FFmpeg add-on"
			+ " (the Windows and Linux builds have it in addons/ffmpeg); Ogg Theora (.ogv) plays on every player"
		) % [name, container],
	}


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
