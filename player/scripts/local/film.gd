class_name Film
extends RefCounted
## A film of this device: where it is, what it is and how it is shown.

## The endings the player lists; Android's player and FFmpeg decide what they really open.
const ENDINGS := [
	"mp4", "m4v", "mov", "mkv", "webm", "ogv", "ts", "m2ts", "mts", "avi", "mpg", "mpeg", "wmv", "flv", "mxf", "3gp",
]

var path := ""
var title := ""
var info := {}  # FfmpegTool.parse_info, or the same from Android or the file itself
var projection := "flat"
var stereo := "mono"
var swap_eyes := false
var chosen := false  # the viewer chose the layout (else it is a guess)
var guessed_by := ""
var position_s := 0.0  # where the viewer stopped
var still := ""  # a small picture of it (a JPEG), or ""
var looked_at := false
var bytes := 0
var changed := 0  # the file's time
var hidden := false


func _init(film_path: String = "") -> void:
	path = film_path
	title = title_of(film_path)


## A file name as a title: "Reef_360_TB.mp4" -> "Reef 360 TB".
static func title_of(film_path: String) -> String:
	return film_path.get_file().get_basename().replace("_", " ").strip_edges()


static func is_film(file_name: String) -> bool:
	return file_name.get_extension().to_lower() in ENDINGS and not file_name.get_file().begins_with(".")


func duration_s() -> float:
	return float(info.get("duration_s", 0.0))


## Takes what was found out about the film, and guesses its layout unless the viewer chose one.
func learn(found: Dictionary) -> void:
	info = found
	looked_at = true
	if not chosen:
		guess()


func guess() -> void:
	var probable := FilmLayout.guess(info, path)
	projection = probable["projection"]
	stereo = probable["stereo"]
	swap_eyes = bool(info.get("swap_eyes", false))
	guessed_by = probable["by"]
	chosen = false


func choose(new_projection: String, new_stereo: String, swap: bool) -> void:
	projection = new_projection
	stereo = new_stereo
	swap_eyes = swap
	chosen = true
	guessed_by = ""


## The film as the backends take it: like a programme of the theatre.
func asset(loop: bool) -> Dictionary:
	return {
		"projection": projection,
		"stereo": stereo,
		"swap_eyes": swap_eyes,
		"loop": loop,
		"duration_s": 0.0,
		"video": {
			"filename": path.get_file(),
			"container": "",
			"width": int(info.get("width", 0)),
			"height": int(info.get("height", 0)),
		},
		"film": info,
	}


func container() -> String:
	return VideoFormat.container_of({"video": {"filename": path.get_file()}})


## "360° · 3D over-under"
func layout_words() -> String:
	return VideoFormat.words(projection, stereo)


## "12:34 · 3840 × 1920"
func facts() -> String:
	var parts: PackedStringArray = []
	if duration_s() > 0.0:
		parts.append(clock(duration_s()))
	if int(info.get("width", 0)) > 0:
		parts.append("%d × %d" % [int(info["width"]), int(info["height"])])
	if parts.is_empty() and not str(info.get("error", "")).is_empty():
		parts.append(str(info["error"]))
	return " · ".join(parts)


## 3725 -> "1:02:05", 65 -> "1:05"
static func clock(seconds: float) -> String:
	var s := maxi(int(floorf(seconds)), 0)
	if s >= 3600:
		return "%d:%02d:%02d" % [s / 3600, s / 60 % 60, s % 60]
	return "%d:%02d" % [s / 60, s % 60]


func to_dict() -> Dictionary:
	return {
		"path": path, "info": info, "projection": projection, "stereo": stereo, "swap_eyes": swap_eyes, "chosen": chosen,
		"guessed_by": guessed_by, "position_s": snappedf(position_s, 0.1), "still": still, "looked_at": looked_at,
		"bytes": bytes, "changed": changed, "hidden": hidden,
	}


static func from_dict(data: Dictionary) -> Film:
	var film := Film.new(str(data.get("path", "")))
	var known: Variant = data.get("info")
	film.info = known if typeof(known) == TYPE_DICTIONARY else {}
	if typeof(film.info.get("rate")) == TYPE_ARRAY:  # JSON has no whole numbers
		var rate: Array = film.info["rate"]
		film.info["rate"] = [int(rate[0]), int(rate[1])]
	film.projection = str(data.get("projection", "flat"))
	film.stereo = str(data.get("stereo", "mono"))
	film.swap_eyes = bool(data.get("swap_eyes", false))
	film.chosen = bool(data.get("chosen", false))
	film.guessed_by = str(data.get("guessed_by", ""))
	film.position_s = float(data.get("position_s", 0.0))
	film.still = str(data.get("still", ""))
	film.looked_at = bool(data.get("looked_at", false))
	film.bytes = int(data.get("bytes", 0))
	film.changed = int(data.get("changed", 0))
	film.hidden = bool(data.get("hidden", false))
	return film
