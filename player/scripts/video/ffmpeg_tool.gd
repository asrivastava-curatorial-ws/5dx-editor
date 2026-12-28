class_name FfmpegTool
extends RefCounted
## The FFmpeg program: where it is on this computer, what it says about a film, a still of a film.
## The Windows and Linux builds bring it along (folder ffmpeg/ beside the player); otherwise the
## computer's own is used, or the one named in the settings ("ffmpeg_program").
## Nothing here is called on a headset: Android does not let an app start programs.

const FRAME_RATES := [[24000, 1001], [30000, 1001], [48000, 1001], [60000, 1001], [120000, 1001]]
const LUMA_WEIGHTS := {
	"bt709": Vector2(0.2126, 0.0722),
	"bt601": Vector2(0.299, 0.114),
	"bt2020": Vector2(0.2627, 0.0593),
	"smpte240m": Vector2(0.212, 0.087),
}

static var _video := _pattern(
	"^\\s*Stream #0:(\\d+)[^ ]*: Video: (\\w+)(.*?), (\\w+)(?:\\(([^)]*)\\))?, (\\d+)x(\\d+)"
	+ "(?: \\[SAR (\\d+):(\\d+) DAR [^\\]]*\\])?(.*)$"
)
static var _rate := _pattern("([\\d.]+)(k?) (fps|tbr)")
static var _duration := _pattern("Duration: (\\d+):(\\d+):(\\d+(?:\\.\\d+)?)")
static var _rotation := _pattern("rotation of (-?[\\d.]+) degrees")


## The program's path, or "" when there is none. chosen: the one named in the settings.
static func find(chosen: String = "") -> String:
	if OS.get_name() == "Android":
		return ""
	var program := "ffmpeg.exe" if OS.get_name() == "Windows" else "ffmpeg"
	var places: PackedStringArray = []
	if not chosen.is_empty():
		places.append(chosen)
	var beside := OS.get_executable_path().get_base_dir()
	places.append(beside.path_join("ffmpeg").path_join(program))
	places.append(beside.path_join(program))
	var separator := ";" if OS.get_name() == "Windows" else ":"
	for folder in OS.get_environment("PATH").split(separator, false):
		places.append(folder.path_join(program))
	if OS.get_name() != "Windows":
		places.append_array(["/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/snap/bin/ffmpeg"])
	for place in places:
		if FileAccess.file_exists(place) and not version(place).is_empty():
			return place
	return ""


## "7.1.1" of a program that is FFmpeg, "" of anything else.
static func version(program: String) -> String:
	var out := []
	if OS.execute(program, ["-hide_banner", "-version"], out) != 0 or out.is_empty():
		return ""
	var words := str(out[0]).split(" ", false, 3)
	return words[2] if words.size() > 2 and words[0] == "ffmpeg" else ""


## What a film is, as FFmpeg sees it (parse_info).
static func look_at_film(program: String, path: String) -> Dictionary:
	var out := []
	# without an output it says what it found and stops with an error, which is what is wanted
	OS.execute(program, ["-hide_banner", "-nostdin", "-i", path], out, true)
	return parse_info(str(out[0]) if not out.is_empty() else "")


## Reads FFmpeg's description of a file: {"ok", "error", "stream", "codec", "width", "height" (as shown),
## "fps", "rate" ([numerator, denominator]), "duration_s", "sound", "matrix", "full_range", "hdr",
## "rotation", "projection", "stereo" ("" = the file does not say)}.
static func parse_info(text: String) -> Dictionary:
	var info := {
		"ok": false, "error": "", "stream": 0, "codec": "", "width": 0, "height": 0, "fps": 0.0, "rate": [30, 1],
		"duration_s": 0.0, "sound": false, "matrix": "", "full_range": false, "hdr": false, "rotation": 0,
		"projection": "", "stereo": "",
	}
	var in_video := false
	for line in text.split("\n"):
		var found := _duration.search(line)
		if found != null:
			info["duration_s"] = (
				found.get_string(1).to_float() * 3600.0 + found.get_string(2).to_float() * 60.0 + found.get_string(3).to_float()
			)
			continue
		if line.contains("Stream #0:"):
			in_video = false
			if line.contains(": Audio:"):
				info["sound"] = true
			elif line.contains(": Video:") and not bool(info["ok"]) and not line.contains("(attached pic)"):
				in_video = _read_video(line, info)
			continue
		if in_video:
			_read_side_data(line.strip_edges(), info)
	if not bool(info["ok"]):
		info["error"] = _last_line(text)
	elif int(info["rotation"]) % 180 != 0:  # filmed upright: FFmpeg turns the picture, its sides change places
		var width: int = info["width"]
		info["width"] = info["height"]
		info["height"] = width
	return info


static func _read_video(line: String, info: Dictionary) -> bool:
	var found := _video.search(line)
	if found == null:
		return false
	var width := found.get_string(6).to_int()
	var height := found.get_string(7).to_int()
	if width < 2 or height < 2:
		return false
	info["stream"] = found.get_string(1).to_int()
	info["codec"] = found.get_string(2)
	var sar := found.get_string(8).to_float() / maxf(found.get_string(9).to_float(), 1.0)
	info["width"] = width if sar <= 0.0 else roundi(width * sar)  # pixels that are not square: as wide as it is shown
	info["height"] = height
	var colour := found.get_string(5)
	info["full_range"] = colour.begins_with("pc") or found.get_string(4).begins_with("yuvj")
	info["hdr"] = colour.contains("smpte2084") or colour.contains("arib-std-b67")
	info["matrix"] = matrix_of(colour, 0 if str(info["codec"]) == "theora" else height)
	for rate in _rate.search_all(found.get_string(10)):
		var fps := rate.get_string(1).to_float() * (1000.0 if rate.get_string(2) == "k" else 1.0)
		if fps > 0.0 and fps <= 300.0:
			info["fps"] = fps
			break  # "fps" comes before "tbr"
	if float(info["fps"]) <= 0.0:
		info["fps"] = 30.0
	info["rate"] = frame_rate(info["fps"])
	info["fps"] = float(info["rate"][0]) / float(info["rate"][1])
	info["ok"] = true
	return true


static func _read_side_data(line: String, info: Dictionary) -> void:
	if line.begins_with("stereo3d:"):
		if line.contains("top and bottom"):
			info["stereo"] = "ou"
		elif line.contains("side by side"):
			info["stereo"] = "sbs"
		elif line.contains("2D"):
			info["stereo"] = "mono"
	elif line.begins_with("spherical:"):
		if line.contains("half equirectangular"):
			info["projection"] = "180"
		elif line.contains("equirectangular"):
			info["projection"] = "360"
	elif line.begins_with("displaymatrix:"):
		var found := _rotation.search(line)
		if found != null:
			info["rotation"] = roundi(found.get_string(1).to_float())


## The colour matrix by the file's own word ("tv, bt709", "bt2020nc/bt2020/smpte2084"), or by the
## size of its picture where it does not say: small films are Rec. 601, all others Rec. 709. (Ogg Theora
## is always taken for Rec. 601, as Godot's own decoder takes it: the same colours on every player.)
static func matrix_of(colour: String, height: int) -> String:
	if colour.contains("bt2020"):
		return "bt2020"
	if colour.contains("bt709"):
		return "bt709"
	if colour.contains("smpte240m"):
		return "smpte240m"
	if colour.contains("bt470bg") or colour.contains("smpte170m"):
		return "bt601"
	return "bt601" if height < 720 else "bt709"


## A frame rate as a fraction: 29.97 is 30000/1001.
static func frame_rate(fps: float) -> Array:
	for pair: Array in FRAME_RATES:
		if absf(fps - float(pair[0]) / float(pair[1])) < 0.006:
			return pair
	if absf(fps - roundf(fps)) < 0.001:
		return [roundi(fps), 1]
	return [roundi(fps * 1000.0), 1000]


## Why FFmpeg cannot show a film: its last words.
static func complaint(program: String, path: String) -> String:
	var out := []
	var arguments := ["-v", "error", "-nostdin", "-i", path, "-map", "0:v:0", "-frames:v", "1", "-f", "null", "-"]
	OS.execute(program, arguments, out, true)
	return _last_line(str(out[0]) if not out.is_empty() else "")


## Saves a small still of a film (what the viewer sees straight ahead, one eye) as a JPEG.
static func still(program: String, film: Dictionary, path: String, to: String, width: int = 480) -> bool:
	var at := clampf(float(film.get("duration_s", 0.0)) * 0.1, 0.0, 60.0)
	var filters: PackedStringArray = []
	match str(film.get("stereo", "mono")):
		"sbs":
			filters.append("crop=iw/2:ih:0:0")
		"ou":
			filters.append("crop=iw:ih/2:0:0")
	match str(film.get("projection", "flat")):  # about 100 by 56 degrees of what is straight ahead
		"360":
			filters.append("crop=iw*0.278:ih*0.311")
		"180":
			filters.append("crop=iw*0.556:ih*0.311")
	filters.append("scale=%d:%d:force_original_aspect_ratio=increase:flags=bicubic" % [width, width * 9 / 16])
	filters.append("crop=%d:%d" % [width, width * 9 / 16])
	return OS.execute(program, [
		"-v", "error", "-nostdin", "-y", "-ss", "%.3f" % at, "-i", path, "-map", "0:%d" % int(film.get("stream", 0)),
		"-frames:v", "1", "-vf", ",".join(filters), "-q:v", "4", to
	]) == 0 and FileAccess.file_exists(to)


static func _last_line(text: String) -> String:
	var said := ""
	for line in text.split("\n"):
		var clean := line.strip_edges()
		if not clean.is_empty() and not clean.begins_with("At least one output file"):
			said = clean
	return said if not said.is_empty() else "FFmpeg said nothing"


static func _pattern(text: String) -> RegEx:
	var re := RegEx.new()
	re.compile(text)
	return re
