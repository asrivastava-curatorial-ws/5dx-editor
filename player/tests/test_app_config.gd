extends "res://tests/test_suite.gd"


func test_defaults_and_apply() -> void:
	var cfg := AppConfig.new()
	cfg.apply({
		"client_id": "VR-07", "server_url": "ws://10.0.0.5:8080/ws/v1/device", "device_key": "abc",
		"drift_deadband_ms": 20, "motion_compensation": true, "_comment": "ignored",
	})
	check(cfg.errors.is_empty(), "no errors: %s" % ", ".join(cfg.errors))
	check_eq(cfg.client_id, "VR-07", "client id")
	check_near(cfg.drift_deadband_ms, 20.0, 1e-9, "int converted to float")
	check(cfg.motion_compensation, "bool applied")
	check(cfg.validate(), "valid")
	check_eq(cfg.http_base_url(), "http://10.0.0.5:8080", "http base url")


func test_rejects_unknown_and_wrong_types() -> void:
	var cfg := AppConfig.new()
	cfg.apply({"no_such_key": 1, "volume": "loud", "motion_compensation": "yes", "errors": []})
	check_eq(cfg.errors.size(), 4, "four problems reported")
	check_near(cfg.volume, 1.0, 1e-9, "volume unchanged")


func test_validate_reports_missing_key_and_bad_id() -> void:
	var cfg := AppConfig.new()
	cfg.client_id = "VR 01"
	cfg.server_url = "http://x"
	check(not cfg.validate(), "invalid")
	check_eq(cfg.errors.size(), 3, "id, url and key errors")


func test_parse_args_and_wss() -> void:
	var args := AppConfig.parse_args(PackedStringArray(["--client-id=VR-12", "--no-xr", "x", "--server=wss://h/ws"]))
	check_eq(args["client-id"], "VR-12", "value")
	check_eq(args["no-xr"], true, "flag")
	check(not args.has("x"), "positional ignored")
	var cfg := AppConfig.new()
	cfg.server_url = "wss://theatre.local:8443/ws/v1/device"
	check_eq(cfg.http_base_url(), "https://theatre.local:8443", "https base")


func test_interactive_hub_settings() -> void:
	var cfg := AppConfig.new()
	cfg.device_key = "k"
	check_eq(cfg.play_url, "", "off unless an address is given")
	check_eq(cfg.play_seat(), "VR-01", "the seat is the client id unless it is set")
	cfg.apply({"play_url": "ws://192.168.10.2:47020/ws", "seat": "A3", "prompt_dwell_s": 0.1, "prompt_distance_m": 9})
	check(cfg.validate(), "valid")
	check_eq(cfg.play_seat(), "A3", "the seat that was set")
	check_near(cfg.prompt_dwell_s, 0.3, 1e-9, "a dwell time nobody could hold still for is raised")
	check_near(cfg.prompt_distance_m, 5.0, 1e-9, "the distance is kept within reach of the eyes")
	cfg.play_url = "http://192.168.10.2:47020"
	check(cfg.validate(), "a wrong hub address does not stop the player")
	check_eq(cfg.play_url, "", "but switches the hub off")
	check_eq(cfg.errors.size(), 1, "and is reported")
	var args := AppConfig.parse_args(PackedStringArray(["--play=ws://h:47020/ws", "--seat=B2"]))
	check_eq(args["play"], "ws://h:47020/ws", "command line: hub")
	check_eq(args["seat"], "B2", "command line: seat")


func test_example_config_is_valid() -> void:
	var cfg := AppConfig.new()
	check(cfg.load_file("res://config/config.example.json"), "example loads")
	check(cfg.errors.is_empty(), "example has no unknown keys: %s" % ", ".join(cfg.errors))


func test_modes() -> void:
	var cfg := AppConfig.new()
	cfg.device_key = "k"
	check(cfg.validate(), "valid")
	check_eq(cfg.mode, AppConfig.default_mode(), "no mode given: the default of this computer")
	check_eq(AppConfig.default_mode(), "flat", "a PC without OpenXR running (the tests) shows a screen")
	check(cfg.no_xr, "a screen does not start XR")
	for mode in ["headset", "pcvr"]:
		cfg.mode = mode
		check(cfg.validate(), "%s is valid" % mode)
		check(not cfg.no_xr, "%s uses OpenXR" % mode)
	cfg.mode = "dome"
	check(cfg.validate() and cfg.no_xr, "a dome is a screen")
	cfg.mode = "cinema"
	cfg.errors.clear()
	cfg.validate()
	check_eq(cfg.errors.size(), 1, "an unknown mode is reported")
	check_eq(cfg.mode, AppConfig.default_mode(), "and replaced by the default")


func test_command_line() -> void:
	var cfg := AppConfig.new()
	var args := AppConfig.parse_args(PackedStringArray([
		"--mode=dome", "--fullscreen=false", "--screen=1", "--dome-tilt=30", "--dome_fov_deg=200",
		"--client-id=VR-12", "--server=wss://h/ws/v1/device", "--key=abc", "--play=ws://h:47020/ws",
		"--seat=B2", "--volume=0.5", "--xr-mode", "--something-else=1", "--config=/tmp/x.json",
	]))
	cfg.apply_args(args)
	check(cfg.errors.is_empty(), "options that are not keys are left to others: %s" % ", ".join(cfg.errors))
	check_eq(cfg.mode, "dome", "mode")
	check_eq(cfg.fullscreen, false, "a true/false value")
	check_eq(cfg.screen, 1, "a whole number")
	check_near(cfg.dome_tilt_deg, 30.0, 1e-9, "the short form")
	check_near(cfg.dome_fov_deg, 200.0, 1e-9, "any key by its own name")
	check_near(cfg.volume, 0.5, 1e-9, "a number")
	check_eq([cfg.client_id, cfg.server_url, cfg.device_key], ["VR-12", "wss://h/ws/v1/device", "abc"], "identity")
	check_eq([cfg.play_url, cfg.seat], ["ws://h:47020/ws", "B2"], "the hub and the seat")
	var flat := AppConfig.new()
	flat.mode = "pcvr"
	flat.apply_args(AppConfig.parse_args(PackedStringArray(["--no-xr", "--windowed"])))
	check_eq([flat.mode, flat.fullscreen], ["flat", false], "--no-xr and --windowed of the older players")
	var wrong := AppConfig.new()
	wrong.apply_args(AppConfig.parse_args(PackedStringArray(["--volume=loud"])))
	check_eq(wrong.errors.size(), 1, "a wrong value is reported like one in config.json")


func test_extra_scene_and_what_the_screen_says() -> void:
	var cfg := AppConfig.new()
	check(cfg.problem().begins_with("No config.json found"), "a player without its file says so")
	cfg.device_key = "k"
	cfg.extra_scene = "user://mine.tscn"
	cfg.validate()
	check_eq(cfg.extra_scene, "", "only a scene of the project can be added")
	check(cfg.problem().begins_with("Not configured: extra_scene"), "and the screen says why")
	var good := AppConfig.new()
	good.device_key = "k"
	good.extra_scene = "res://scenes/my_room.tscn"
	check(good.validate() and good.errors.is_empty(), "a scene of the project")
	check_eq(good.problem(), "", "nothing to complain about")
