class_name Diagnostics
extends Node3D
## Hidden diagnostics panel (Label3D, rendered in front of the video).
## Toggle: hold both controller grips for diagnostics_hold_s seconds (staff only; the audience never
## sees it by accident), or press F3 on a desktop. It appears 1.2 m in front of the viewer.

const DISTANCE_M := 1.2
const REFRESH_S := 0.25
const WIDEST_LINE := 92  # letters

var label := Label3D.new()
var background := MeshInstance3D.new()
var shown := false
var _hold := 0.0
var _refresh := 0.0
var _toggle_latched := false


func _ready() -> void:
	name = "Diagnostics"
	label.name = "Text"
	label.font = UiTheme.MONO
	label.font_size = 24
	label.pixel_size = 0.0011
	label.outline_size = 4
	label.modulate = Color(0.85, 1.0, 0.85)
	label.outline_modulate = Color(0.0, 0.0, 0.0, 0.9)
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	label.vertical_alignment = VERTICAL_ALIGNMENT_TOP
	label.no_depth_test = true
	label.render_priority = 10
	label.double_sided = false
	add_child(label)
	background.mesh = QuadMesh.new()
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color(0.02, 0.03, 0.05, 0.85)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.no_depth_test = true
	mat.render_priority = 9
	background.material_override = mat
	add_child(background)
	visible = false


## Holds both grips: returns true once per completed hold.
func update_hold(both_grips: bool, delta: float, hold_s: float) -> bool:
	if not both_grips:
		_hold = 0.0
		_toggle_latched = false
		return false
	_hold += delta
	if _hold >= hold_s and not _toggle_latched:
		_toggle_latched = true
		return true
	return false


func toggle(camera: Node3D) -> void:
	set_shown(not shown, camera)


func set_shown(value: bool, camera: Node3D) -> void:
	shown = value
	visible = value
	if value and camera != null:
		var forward := -camera.global_transform.basis.z
		forward.y = 0.0
		if forward.length() < 0.01:
			forward = Vector3.FORWARD
		forward = forward.normalized()
		var at := camera.global_position + forward * DISTANCE_M + Vector3(0.0, -0.1, 0.0)
		global_position = at
		look_at(at + forward, Vector3.UP)


func refresh(delta: float, lines: PackedStringArray) -> void:
	if not shown:
		return
	_refresh -= delta
	if _refresh > 0.0:
		return
	_refresh = REFRESH_S
	label.text = "\n".join(lines)
	_fit()


## The dark plate is as large as the text, and both are in the middle of the view.
func _fit() -> void:
	var size := label.font.get_multiline_string_size(label.text, HORIZONTAL_ALIGNMENT_LEFT, -1, label.font_size)
	size *= label.pixel_size
	(background.mesh as QuadMesh).size = size + Vector2(0.05, 0.05)
	label.position = Vector3(-size.x / 2.0, size.y / 2.0, 0.001)


## The text lines of the panel (also logged to the console on demand).
static func format_lines(
	app_info: Dictionary, link: Dictionary, playback: Dictionary, cache: Dictionary
) -> PackedStringArray:
	var lines: PackedStringArray = []
	lines.append("5Dx PLAYER %s, mode %s" % [str(app_info.get("version", "")), str(app_info.get("mode", ""))])
	if not str(app_info.get("dome", "")).is_empty():
		lines.append("Dome           %s" % str(app_info["dome"]))
	if app_info.has("frames"):
		lines.append("Drawn          %d pictures a second" % int(app_info["frames"]))
	if app_info.has("film"):
		lines.append("Film           %s, %s" % [str(app_info["film"]), str(app_info.get("film_state", ""))])
	var film_info: Dictionary = app_info.get("film_info", {})
	if not film_info.is_empty():
		lines.append("Decoder        %s" % str(film_info.get("decoder", "")))
		lines.append("Picture        %s" % str(film_info.get("picture", "")))
		if film_info.has("note"):
			lines.append("Note           %s" % str(film_info["note"]))
	lines.append("XR             %s" % str(app_info.get("xr", "")))
	if app_info.has("play"):
		lines.append("Interactive    %s" % str(app_info["play"]))
	if bool(app_info.get("theatre", true)):
		lines.append_array(_theatre_lines(app_info, link, playback, cache))
	for i in lines.size():
		lines[i] = lines[i].left(WIDEST_LINE)
	return lines


static func _theatre_lines(
	app_info: Dictionary, link: Dictionary, playback: Dictionary, cache: Dictionary
) -> PackedStringArray:
	var pb := playback
	var lines: PackedStringArray = []
	lines.append("Client ID      %s" % str(app_info.get("client_id", "")))
	lines.append("Server         %s  %s" % [str(link.get("phase", "")), str(link.get("url", ""))])
	lines.append("Programme      %s %s" % [_fmt_opt(pb.get("programme_id")), str(pb.get("programme_name", ""))])
	lines.append("State          %s  (timeline %s #%s)" % [
		str(pb.get("state", "")), str(pb.get("timeline_state", "")), str(pb.get("timeline_id", ""))])
	lines.append("Position       %.3f s" % float(pb.get("position_s", 0.0)))
	lines.append("Expected       %.3f s" % float(pb.get("expected_position_s", 0.0)))
	lines.append("Drift          %s  rate %.4f  resyncs %d" % [
		_fmt_ms(pb.get("drift_s")), float(pb.get("playback_rate", 1.0)), int(pb.get("resync_count", 0))])
	lines.append("Clock offset   %.6f s  (%d samples)" % [float(link.get("offset_s", 0.0)), int(link.get("samples", 0))])
	lines.append("Latency (RTT)  %.1f ms" % (float(link.get("rtt_s", 0.0)) * 1000.0))
	lines.append("Video file     %s" % str(pb.get("video_filename", "")))
	lines.append("Checksum       %s" % str(pb.get("video_sha256", "")).left(16))
	lines.append("Backend        %s   black screen %s" % [str(pb.get("backend", "")), str(pb.get("black_screen", false))])
	var active: Dictionary = cache.get("active", {})
	var cache_line := "%s, %d files, %.1f GB" % [
		str(cache.get("status", "")), int(cache.get("entries", 0)), float(cache.get("bytes_used", 0)) / 1e9]
	if not active.is_empty() and int(active.get("total", 0)) > 0:
		var percent := int(100.0 * float(active["bytes"]) / float(active["total"]))
		cache_line += "  %s %d%%" % [str(active.get("mode", "")), percent]
	lines.append("Cache          %s" % cache_line)
	if int(app_info.get("free_bytes", -1)) >= 0:
		lines.append("Free storage   %.1f GB" % (float(app_info["free_bytes"]) / 1e9))
	lines.append("Reconnects     %d   last error: %s" % [int(link.get("reconnects", 0)), str(link.get("last_error", ""))])
	var errors: Array = pb.get("errors", [])
	for e in errors:
		lines.append("! %s" % str(e))
	return lines


static func _fmt_ms(value: Variant) -> String:
	if value == null:
		return "-"
	return "%+.1f ms" % (float(value) * 1000.0)


static func _fmt_opt(value: Variant) -> String:
	return "-" if value == null else str(value)
