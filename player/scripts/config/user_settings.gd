class_name UserSettings
extends RefCounted
## What the viewer sets in the player's own pages, kept in settings.json in the player's folder.
## config.json (written for a player of a theatre) comes first: what it says stays as it is.

const FILE := "user://settings.json"
const DEFAULTS := {
	"volume": 1.0,
	"muted": false,
	"loop": false,
	"resume": true,
	"fullscreen_films": false,
	"start_film": "",
	"only_watch": false,
	"pause_when_removed": true,
	"flat_screen_width_m": 4.0,
	"flat_screen_distance_m": 3.0,
	"max_picture_width": 0,
	"hardware_decoding": "auto",
	"video_backend": "auto",
	"ffmpeg_program": "",
}
## The settings that are also keys of config.json.
const SHARED := [
	"flat_screen_width_m", "flat_screen_distance_m", "max_picture_width", "hardware_decoding", "video_backend",
	"ffmpeg_program",
]

var _values := DEFAULTS.duplicate()
var _file := FILE
var _unsaved := false


static func load_from(file: String = FILE) -> UserSettings:
	var out := UserSettings.new()
	out._file = file
	if FileAccess.file_exists(file):
		var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(file))
		if typeof(parsed) == TYPE_DICTIONARY:
			for key: String in DEFAULTS:
				if parsed.has(key) and _alike(parsed[key], DEFAULTS[key]):
					out._values[key] = type_convert(parsed[key], typeof(DEFAULTS[key]))
	return out


func get_value(key: String) -> Variant:
	return _values[key]


func on(key: String) -> bool:
	return bool(_values[key])


func number(key: String) -> float:
	return float(_values[key])


func text(key: String) -> String:
	return str(_values[key])


func put(key: String, value: Variant) -> void:
	if not DEFAULTS.has(key) or _values[key] == value:
		return
	_values[key] = type_convert(value, typeof(DEFAULTS[key]))
	_unsaved = true


## Hands the shared ones to the configuration, except those that config.json or the command line gave.
func apply_to(cfg: AppConfig) -> void:
	for key: String in SHARED:
		if not cfg.is_given(key):
			cfg.set(key, _values[key])


func save_if_needed() -> void:
	if not _unsaved:
		return
	_unsaved = false
	var file := FileAccess.open(_file, FileAccess.WRITE)
	if file != null:
		file.store_string(JSON.stringify(_values, "  "))


static func _alike(value: Variant, like: Variant) -> bool:
	var numbers := [TYPE_INT, TYPE_FLOAT]
	return typeof(value) == typeof(like) or (typeof(value) in numbers and typeof(like) in numbers)
