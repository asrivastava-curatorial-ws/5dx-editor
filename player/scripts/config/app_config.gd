class_name AppConfig
extends RefCounted
## Runtime configuration of 5Dx Player, loaded from config.json without rebuilding the app.
## The Editor writes one for each player: `5dx theatre players` (players/VR-01.json ...).
##
## Search order (the first file that exists wins):
##   1. --config=<path> on the command line
##   2. config.json next to the program (Windows, Linux)
##   3. <storage directory>/config.json
##      (Android: /sdcard/Android/data/org.fivedx.player/files/config.json, written with
##      `adb push` - see tools/provision_headset.sh; a PC: the player's user data folder)
##   4. user://config.json
## Every key can also be given on the command line, after `--`:
##   -- --mode=flat --fullscreen=false --client_id=VR-03 --seat=A3
## and there are these short forms:
##   --client-id=VR-03 --server=ws://192.168.10.2:8080/ws/v1/device --key=<device key>
##   --play=ws://192.168.10.2:47020/ws --storage=<folder> --no-xr (= --mode=flat)
##   --windowed (= --fullscreen=false) --dome-fov=180 --dome-tilt=30 --dome-yaw=0
## A PC starts OpenXR only with Godot's own option --xr-mode on (before the --): the PC VR start
## files do that.
## Every key is documented in CONFIGURATION.md.

const APP_NAME := "5Dx Player"
const APP_VERSION := "6.0.0"
const PACKAGE_NAME := "org.fivedx.player"
const CLIENT_ID_PATTERN := "^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$"
const INTERNAL_KEYS := [
	"source_path", "config_dir", "storage_dir", "errors", "warnings", "no_xr", "searched", "given", "film",
]
const MENUS := ["auto", "on", "off"]
const BACKENDS := ["auto", "ffmpeg", "texture", "compositor", "builtin"]
const HARDWARE_DECODING := ["auto", "on", "off"]
const MODES := ["headset", "pcvr", "flat", "dome"]
const FLIP_MODES := ["auto", "on", "off"]
const DOME_PROJECTIONS := ["fisheye", "view"]
## The short command-line forms and the keys they set.
const ARG_ALIASES := {
	"client-id": "client_id",
	"server": "server_url",
	"key": "device_key",
	"play": "play_url",
	"dome-fov": "dome_fov_deg",
	"dome-tilt": "dome_tilt_deg",
	"dome-yaw": "dome_yaw_deg",
}

# --- identity and server
var client_id := "VR-01"
var server_url := "ws://192.168.10.2:8080/ws/v1/device"
var device_key := ""
# --- where it runs: headset (Android, OpenXR), pcvr (a headset on a PC, OpenXR), flat (a screen or
# a projector), dome (a dome or wrap-around screen: full screen, no pointer). Empty: headset on
# Android; on a PC pcvr when the player was started with OpenXR (--xr-mode on), otherwise flat.
var mode := ""
var fullscreen := true
var screen := -1
var library_dir := ""
# --- video
var video_backend := "auto"
var compositor_vertical_flip := "auto"
# a PC: the FFmpeg program ("" = the one beside the player, else the computer's own), the widest picture
# it is asked for (0 = as wide as the film; made smaller by itself on a computer that cannot keep up),
# and whether the graphics card decodes (auto: large H.265, VP9 and AV1 films)
var ffmpeg_program := ""
var max_picture_width := 0
var hardware_decoding := "auto"
var display_refresh_rate := 0.0
var yaw_offset_deg := 0.0
var flat_screen_distance_m := 3.0
var flat_screen_width_m := 4.0
var flat_aspect := 0.0
var sphere_radius_m := 50.0
var swap_eyes := false
var volume := 1.0
var black_screen_mutes_audio := true
var idle_message := "Please wait - the show will begin shortly"
# --- mode dome: a 180/360 video becomes a fisheye (domemaster) picture; "view": a camera view
var dome_projection := "fisheye"
var dome_fov_deg := 180.0
var dome_tilt_deg := 0.0
var dome_yaw_deg := 0.0
# --- synchronisation
var drift_deadband_ms := 15.0
var drift_rate_gain := 0.5
var drift_max_rate_delta := 0.03
var drift_hard_resync_ms := 250.0
var drift_resync_cooldown_s := 5.0
var seek_latency_ms := 120.0
var start_latency_ms := 30.0
var status_interval_s := 1.0
var time_sync_interval_s := 2.0
# --- media cache
var cache_reserve_mb := 512
var prefetch_all := true
var verify_cache_on_start := false
var keep_unlisted_media := false
# --- motion compensation (see CONFIGURATION.md before enabling)
var motion_compensation := false
var motion_engage_s := 2.0
var compensation_pivot_below_eyes_m := 0.7
# --- diagnostics
var show_diagnostics := false
var diagnostics_hold_s := 3.0
# --- interactivity (the hub of 5Dx Editor, through the 5Dx plug-in); empty play_url: off
var play_url := ""
var seat := ""
var answer_keys := true
var seat_buttons := true
var prompt_dwell_s := 1.2
var prompt_distance_m := 1.6
var prompt_result_s := 4.0
# --- a scene of your own, added to the player when it starts (it can use the plug-in: FiveDx)
var extra_scene := ""

# --- the player's own pages (films of this device, settings): auto = there at once, but in a theatre only
# after the menu button (Esc on a PC) is held; on = always; off = never
var menu := "auto"
# --- a film of this device to show as soon as the player starts, and again and again if "start_film_loop"
var start_film := ""
var start_film_loop := true
# --- a headset: how much finer than its maker recommends the picture is drawn (1.0 .. 2.0)
var headset_sharpness := 1.3
# --- a window: how large the player's pages are drawn (1.0 .. 4.0; 0 = as fits the screen)
var ui_scale := 0.0

var no_xr := false
var given := {}  # the keys that config.json or the command line set
var film := ""  # a film named on the command line
var source_path := ""
var config_dir := ""  # where config.json is written when there is none yet
var storage_dir := ""
var searched: PackedStringArray = []
var errors: PackedStringArray = []
var warnings: PackedStringArray = []


## Directory for config.json and the media cache. On Android this is the app-specific external
## files directory (reachable with adb without root), elsewhere the Godot user:// directory.
static func external_dir() -> String:
	if OS.get_name() == "Android":
		var from_android := _android_external_files_dir()
		if not from_android.is_empty():
			return from_android
		return "/sdcard/Android/data/%s/files" % PACKAGE_NAME
	return ProjectSettings.globalize_path("user://")


## Context.getExternalFilesDir() through the AndroidRuntime singleton (also creates the directory).
static func _android_external_files_dir() -> String:
	if not Engine.has_singleton("AndroidRuntime"):
		return ""
	var runtime: Object = Engine.get_singleton("AndroidRuntime")
	var activity: Variant = runtime.call("getActivity")
	if activity == null:
		return ""
	var dir: Variant = activity.call("getExternalFilesDir", "")
	if not AndroidPlayer.complaint().is_empty() or dir == null:
		return ""
	return str(dir.call("getAbsolutePath"))


## The mode of a player whose config.json does not say: a headset on Android; on a PC a headset
## when OpenXR was started with the player (--xr-mode on: the PC VR start files), else a screen.
## (The OpenXR interface always exists; it is initialised at start-up only when OpenXR runs.)
static func default_mode() -> String:
	if OS.get_name() == "Android":
		return "headset"
	var openxr := XRServer.find_interface("OpenXR")
	return "pcvr" if openxr != null and openxr.is_initialized() else "flat"


static func load_default() -> AppConfig:
	var cfg := AppConfig.new()
	var args := parse_args(OS.get_cmdline_args() + OS.get_cmdline_user_args())
	var candidates: PackedStringArray = []
	if args.has("config"):
		candidates.append(str(args["config"]))
	cfg.config_dir = external_dir()
	cfg.storage_dir = cfg.config_dir
	if OS.get_name() in ["Windows", "Linux", "macOS", "FreeBSD"] and not OS.has_feature("editor"):
		candidates.append(OS.get_executable_path().get_base_dir().path_join("config.json"))
	candidates.append(cfg.storage_dir.path_join("config.json"))
	candidates.append("user://config.json")
	for path in candidates:
		if FileAccess.file_exists(path):
			cfg.load_file(path)
			break
	cfg.searched = candidates
	cfg.apply_args(args)
	for arg in OS.get_cmdline_user_args():
		if not arg.begins_with("-") and FileAccess.file_exists(arg):
			cfg.film = arg
	if not cfg.library_dir.is_empty():
		cfg.storage_dir = cfg.library_dir
	if args.has("storage"):
		cfg.storage_dir = str(args["storage"])
	cfg.validate()
	return cfg


## Parses "--name=value" and "--flag" arguments into a dictionary.
static func parse_args(argv: PackedStringArray) -> Dictionary:
	var out := {}
	for arg in argv:
		if not arg.begins_with("--"):
			continue
		var body := arg.substr(2)
		var eq := body.find("=")
		if eq < 0:
			out[body] = true
		else:
			out[body.substr(0, eq)] = body.substr(eq + 1)
	return out


## Applies command-line settings: "--<key>=<value>" for any configuration key (with - or _), the
## short forms of ARG_ALIASES, --no-xr and --windowed. Text that is a number or true/false is taken
## as such where the key wants one; anything else is reported as a value in config.json would be.
func apply_args(args: Dictionary) -> void:
	var keys := known_keys()
	var values := {}
	for arg_name: Variant in args.keys():
		var key_name := str(ARG_ALIASES.get(str(arg_name), str(arg_name).replace("-", "_")))
		if not key_name in keys:
			continue  # an option of the engine, or of something else
		var given: Variant = args[arg_name]
		if typeof(given) == TYPE_STRING:
			given = _typed(str(given), get(key_name))
		values[key_name] = given
	apply(values)
	if args.has("no-xr"):
		mode = "flat"
	if args.has("windowed"):
		fullscreen = false


## Command-line text as the type of the key's current value, where it reads as one.
static func _typed(text: String, like: Variant) -> Variant:
	var word := text.strip_edges().to_lower()
	match typeof(like):
		TYPE_BOOL:
			if word in ["true", "1", "yes", "on"]:
				return true
			if word in ["false", "0", "no", "off"]:
				return false
		TYPE_INT, TYPE_FLOAT:
			if word.is_valid_float():
				return word.to_float()
	return text


func load_file(path: String) -> bool:
	var text := FileAccess.get_file_as_string(path)
	if text.is_empty():
		errors.append("cannot read %s" % path)
		return false
	var parsed: Variant = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		errors.append("%s is not a valid JSON object" % path)
		return false
	apply(parsed)
	source_path = path
	return true


## Applies a dictionary of settings; unknown keys and wrongly typed values are reported in errors.
func apply(values: Dictionary) -> void:
	for key in values.keys():
		var key_name := str(key)
		if key_name.begins_with("_"):
			continue  # comments such as "_comment"
		if not key_name in known_keys():
			errors.append("unknown configuration key '%s'" % key_name)
			continue
		given[key_name] = true
		var value: Variant = values[key]
		var current: Variant = get(key_name)
		var kind := typeof(value)
		match typeof(current):
			TYPE_BOOL:
				if kind == TYPE_BOOL:
					set(key_name, value)
				else:
					errors.append("'%s' must be true or false" % key_name)
			TYPE_INT:
				if kind == TYPE_INT or kind == TYPE_FLOAT:
					set(key_name, int(value))
				else:
					errors.append("'%s' must be a number" % key_name)
			TYPE_FLOAT:
				if kind == TYPE_INT or kind == TYPE_FLOAT:
					set(key_name, float(value))
				else:
					errors.append("'%s' must be a number" % key_name)
			_:
				set(key_name, str(value))


## The configurable keys: every script variable except the internal ones.
func known_keys() -> PackedStringArray:
	var keys := PackedStringArray()
	var script: Script = get_script()
	for prop in script.get_script_property_list():
		var key_name := str(prop["name"])
		if int(prop["usage"]) & PROPERTY_USAGE_SCRIPT_VARIABLE and not key_name in INTERNAL_KEYS:
			keys.append(key_name)
	return keys


func validate() -> bool:
	var ok := true
	var re := RegEx.new()
	re.compile(CLIENT_ID_PATTERN)
	if re.search(client_id) == null:
		errors.append("client_id '%s' is invalid (letters, digits, '-', '_', '.')" % client_id)
		ok = false
	if not (server_url.begins_with("ws://") or server_url.begins_with("wss://")):
		errors.append("server_url must start with ws:// or wss://")
		ok = false
	if device_key.is_empty() and (is_given("server_url") or is_given("client_id")):
		errors.append("device_key is empty (the Editor writes each player's config.json: 5dx theatre players)")
		ok = false
	if not menu in MENUS:
		errors.append("menu must be one of %s" % ", ".join(MENUS))
		menu = "auto"
	headset_sharpness = clampf(headset_sharpness, 0.5, 2.0)
	if mode.is_empty():
		mode = default_mode()
	if not mode in MODES:
		errors.append("mode must be one of %s" % ", ".join(MODES))
		mode = default_mode()
	no_xr = mode in ["flat", "dome"]
	if not video_backend in BACKENDS:
		errors.append("video_backend must be one of %s" % ", ".join(BACKENDS))
		video_backend = "auto"
	if not hardware_decoding in HARDWARE_DECODING:
		errors.append("hardware_decoding must be one of %s" % ", ".join(HARDWARE_DECODING))
		hardware_decoding = "auto"
	if max_picture_width > 0:
		max_picture_width = clampi(max_picture_width, 640, 16384)
	if not compositor_vertical_flip in FLIP_MODES:
		errors.append("compositor_vertical_flip must be one of %s" % ", ".join(FLIP_MODES))
		compositor_vertical_flip = "auto"
	drift_deadband_ms = clampf(drift_deadband_ms, 1.0, 200.0)
	drift_max_rate_delta = clampf(drift_max_rate_delta, 0.0, 0.1)
	drift_hard_resync_ms = maxf(drift_hard_resync_ms, drift_deadband_ms * 2.0)
	status_interval_s = clampf(status_interval_s, 0.2, 10.0)
	time_sync_interval_s = clampf(time_sync_interval_s, 0.5, 30.0)
	volume = clampf(volume, 0.0, 1.0)
	flat_screen_width_m = maxf(flat_screen_width_m, 0.2)
	flat_screen_distance_m = maxf(flat_screen_distance_m, 0.5)
	sphere_radius_m = clampf(sphere_radius_m, 2.0, 500.0)
	if not dome_projection in DOME_PROJECTIONS:
		errors.append("dome_projection must be one of %s" % ", ".join(DOME_PROJECTIONS))
		dome_projection = "fisheye"
	dome_fov_deg = clampf(dome_fov_deg, 90.0, 360.0)
	dome_tilt_deg = clampf(dome_tilt_deg, -90.0, 90.0)
	dome_yaw_deg = wrapf(dome_yaw_deg, -180.0, 180.0)
	motion_engage_s = maxf(motion_engage_s, 0.1)
	cache_reserve_mb = maxi(cache_reserve_mb, 0)
	if not play_url.is_empty() and not (play_url.begins_with("ws://") or play_url.begins_with("wss://")):
		errors.append("play_url must start with ws:// or wss:// (or be empty: no interactive hub)")
		play_url = ""
	prompt_dwell_s = clampf(prompt_dwell_s, 0.3, 5.0)
	prompt_distance_m = clampf(prompt_distance_m, 0.8, 5.0)
	prompt_result_s = clampf(prompt_result_s, 0.0, 20.0)
	if not extra_scene.is_empty() and not (
		extra_scene.begins_with("res://") and extra_scene.get_extension() in ["tscn", "scn"]
	):
		errors.append("extra_scene must be a scene of the project (res://... .tscn), or empty")
		extra_scene = ""
	return ok


## The seat this player answers for at the interactive hub: `seat`, or the client id.
func play_seat() -> String:
	return seat if not seat.is_empty() else client_id


## True for a key that config.json or the command line set.
func is_given(key: String) -> bool:
	return given.has(key)


## This player belongs to a theatre: it knows a Control Server and has a key for it.
func has_theatre() -> bool:
	return not device_key.is_empty()


## Where a player that joins a theatre from its own pages writes it down: the config.json it was started
## with, else the one in its folder.
func join_path() -> String:
	return source_path if not source_path.is_empty() else config_dir.path_join("config.json")


## Joins a theatre (or leaves it, with an empty key): takes the values and writes them into config.json,
## beside whatever else stands there. Returns "" or what went wrong.
func save_theatre(name: String, url: String, key: String) -> String:
	client_id = name
	server_url = url
	device_key = key
	var data := {}
	var path := join_path()
	if FileAccess.file_exists(path):
		var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
		if typeof(parsed) == TYPE_DICTIONARY:
			data = parsed
	for pair: Array in [["client_id", name], ["server_url", url], ["device_key", key]]:
		if key.is_empty():
			data.erase(pair[0])
			given.erase(pair[0])
		else:
			data[pair[0]] = pair[1]
			given[pair[0]] = true
	errors.clear()
	if data.is_empty():  # nothing else was set there
		source_path = ""
		DirAccess.remove_absolute(path)
		return ""
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		return "cannot write %s (error %d)" % [path, FileAccess.get_open_error()]
	file.store_string(JSON.stringify(data, "  "))
	source_path = path
	return ""


## What the idle screen says when the player cannot work as it is configured ("" = all is well).
func problem() -> String:
	if not errors.is_empty():
		return "Not configured: %s" % errors[0]
	return ""


## ws://host:port/ws/v1/device -> http://host:port
func http_base_url() -> String:
	var scheme := "https://" if server_url.begins_with("wss://") else "http://"
	var rest := server_url.substr(server_url.find("://") + 3)
	var slash := rest.find("/")
	return scheme + (rest if slash < 0 else rest.substr(0, slash))


func to_dict() -> Dictionary:
	return {
		"client_id": client_id,
		"server_url": server_url,
		"mode": mode,
		"video_backend": video_backend,
		"motion_compensation": motion_compensation,
		"source": source_path,
		"storage_dir": storage_dir,
	}
