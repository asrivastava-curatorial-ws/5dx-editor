extends RefCounted
## Minimal assertion helpers for the 5Dx Player GDScript tests (no third-party test framework).
## Each test file extends this script; run_tests.gd calls every method named test_*.

var failures: PackedStringArray = []
var checks := 0


func reset() -> void:
	failures = PackedStringArray()


func check(condition: bool, message: String) -> void:
	checks += 1
	if not condition:
		failures.append(message)


func check_eq(actual: Variant, expected: Variant, message: String) -> void:
	checks += 1
	if typeof(actual) != typeof(expected) and not (_is_num(actual) and _is_num(expected)):
		failures.append("%s: got %s (%s), expected %s (%s)" % [
			message, str(actual), type_string(typeof(actual)), str(expected), type_string(typeof(expected))])
	elif actual != expected:
		failures.append("%s: got %s, expected %s" % [message, str(actual), str(expected)])


func check_near(actual: float, expected: float, tolerance: float, message: String) -> void:
	checks += 1
	if absf(actual - expected) > tolerance:
		failures.append("%s: got %.9f, expected %.9f +- %s" % [message, actual, expected, str(tolerance)])


func fixture_path(name: String) -> String:
	return "res://tests/fixtures/%s" % name


func read_json(name: String) -> Variant:
	return JSON.parse_string(FileAccess.get_file_as_string(fixture_path(name)))


func temp_dir(label: String) -> String:
	var path := ProjectSettings.globalize_path("user://test_tmp/%s_%d" % [label, Time.get_ticks_usec()])
	DirAccess.make_dir_recursive_absolute(path)
	return path


static func _is_num(v: Variant) -> bool:
	return typeof(v) == TYPE_INT or typeof(v) == TYPE_FLOAT
