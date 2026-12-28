extends SceneTree
## Runs the 5Dx Player unit tests headless (no headset needed):
##   godot --headless --path . --import            (once, builds the class cache)
##   godot --headless --path . --script res://tests/run_tests.gd
## Exit code 0 = all tests passed. Optional: -- --filter=<text> runs matching test files only.

const SUITES := [
	"res://tests/test_app_config.gd",
	"res://tests/test_protocol.gd",
	"res://tests/test_clock_sync.gd",
	"res://tests/test_timeline.gd",
	"res://tests/test_sync_controller.gd",
	"res://tests/test_formats.gd",
	"res://tests/test_motion_track.gd",
	"res://tests/test_downloader.gd",
	"res://tests/test_media_cache.gd",
	"res://tests/test_playback_controller.gd",
	"res://tests/test_play_link.gd",
	"res://tests/test_fivedx_hub.gd",
	"res://tests/test_prompt_model.gd",
	"res://tests/test_seat_input.gd",
	"res://tests/test_films.gd",
	"res://tests/test_film_session.gd",
	"res://tests/test_theatre_finder.gd",
	"res://tests/test_headset_pages.gd",
]


func _initialize() -> void:
	_run.call_deferred()  # nodes the tests add are in the scene tree only after this


func _run() -> void:
	var filter := ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--filter="):
			filter = arg.substr(9)
	var total := 0
	var failed := 0
	var checks := 0
	for path in SUITES:
		if not filter.is_empty() and not path.contains(filter):
			continue
		var script: GDScript = load(path)
		if script == null:
			print("FAIL %s: cannot load the test script" % path)
			failed += 1
			continue
		for method in script.get_script_method_list():
			var name := str(method["name"])
			if not name.begins_with("test_"):
				continue
			var suite: Object = script.new()
			suite.call("reset")
			suite.call(name)
			total += 1
			checks += int(suite.get("checks"))
			var problems: PackedStringArray = suite.get("failures")
			if problems.is_empty():
				print("PASS %s :: %s" % [path.get_file(), name])
			else:
				failed += 1
				print("FAIL %s :: %s" % [path.get_file(), name])
				for p in problems:
					print("     - %s" % p)
			if suite.has_method("cleanup"):
				suite.call("cleanup")
	print("")
	print("%d tests, %d checks, %d failed" % [total, checks, failed])
	quit(1 if failed > 0 or total == 0 else 0)
