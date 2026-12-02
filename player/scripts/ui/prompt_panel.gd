class_name PromptPanel
extends Node3D
## The question panel of the interactive hub, drawn in front of the video (Label3D and quads without
## depth test, like the diagnostics panel). It appears in front of the viewer when a question
## arrives, shows the time that is left and the answers; the answer the viewer looks at fills up and
## is chosen. After the hub has counted, the result stays for a few seconds.

const BACKDROP_HEIGHT := 1.16
const QUESTION_Y := 0.33
const BAR_Y := 0.17
const FOOTER_Y := -0.62
const STRIP := 0.03
const COLOURS := [Color(0.97, 0.32, 0.29), Color(0.35, 0.65, 1.0), Color(0.25, 0.73, 0.31), Color(0.82, 0.6, 0.13)]
const ROW_COLOUR := Color(0.09, 0.11, 0.14, 0.92)
const ROW_GAZED := Color(0.16, 0.2, 0.26, 0.95)
const ROW_CHOSEN := Color(0.12, 0.23, 0.37, 0.96)
const ROW_BEST := Color(0.1, 0.3, 0.16, 0.96)

var model := PromptModel.new()
var _backdrop := MeshInstance3D.new()
var _question := Label3D.new()
var _footer := Label3D.new()
var _bar := MeshInstance3D.new()
var _rows: Array[MeshInstance3D] = []
var _fills: Array[MeshInstance3D] = []
var _strips: Array[MeshInstance3D] = []
var _labels: Array[Label3D] = []


func _ready() -> void:
	name = "PromptPanel"
	_quad(_backdrop, Vector2(PromptModel.WIDTH + 0.14, BACKDROP_HEIGHT), Color(0.02, 0.03, 0.05, 0.8), 7)
	_backdrop.position = Vector3(0.0, -0.11, -0.004)
	_text(_question, 40, Color(0.95, 0.96, 0.98), HORIZONTAL_ALIGNMENT_CENTER)
	_question.position = Vector3(0.0, QUESTION_Y, 0.0)
	_question.width = (PromptModel.WIDTH - 0.06) / _question.pixel_size
	_question.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_quad(_bar, Vector2(PromptModel.WIDTH, 0.014), Color(0.35, 0.65, 1.0, 0.95), 9)
	_text(_footer, 30, Color(0.7, 0.74, 0.8), HORIZONTAL_ALIGNMENT_CENTER)
	_footer.position = Vector3(0.0, FOOTER_Y, 0.0)
	for index in PromptModel.MAX_CHOICES:
		var y := PromptModel.row_y(index)
		var row := MeshInstance3D.new()
		_quad(row, Vector2(PromptModel.WIDTH, PromptModel.ROW_HEIGHT), ROW_COLOUR, 8)
		row.position = Vector3(0.0, y, -0.002)
		_rows.append(row)
		var fill := MeshInstance3D.new()
		_quad(fill, Vector2(PromptModel.WIDTH, PromptModel.ROW_HEIGHT), Color(0.35, 0.65, 1.0, 0.28), 9)
		fill.position = Vector3(0.0, y, -0.001)
		_fills.append(fill)
		var strip := MeshInstance3D.new()
		_quad(strip, Vector2(STRIP, PromptModel.ROW_HEIGHT), COLOURS[index], 10)
		strip.position = Vector3(-PromptModel.WIDTH * 0.5 + STRIP * 0.5, y, 0.0)
		_strips.append(strip)
		var label := Label3D.new()
		_text(label, 34, Color(0.93, 0.95, 0.97), HORIZONTAL_ALIGNMENT_LEFT)
		label.position = Vector3(-PromptModel.WIDTH * 0.5 + STRIP + 0.04, y, 0.001)
		_labels.append(label)
	visible = false


## Shows a question ("prompt" message) in front of the viewer.
func show_prompt(message: Dictionary, now: float, camera: Node3D, distance_m: float) -> void:
	if not model.open(message, now):
		return
	place(camera, distance_m)
	visible = true
	refresh(now, 0.0)


## The hub has counted ("prompt_end" message).
func end_prompt(message: Dictionary, now: float, show_s: float) -> void:
	if model.close(message, now, show_s):
		refresh(now, 0.0)


func clear() -> void:
	model.hide()
	visible = false


## Puts the panel in front of the viewer, upright, a little below eye height.
func place(camera: Node3D, distance_m: float) -> void:
	if camera == null:
		return
	var forward := -camera.global_transform.basis.z
	forward.y = 0.0
	if forward.length() < 0.01:
		forward = Vector3.FORWARD
	forward = forward.normalized()
	var at := camera.global_position + forward * distance_m + Vector3(0.0, -0.05, 0.0)
	global_position = at
	look_at(at + forward, Vector3.UP)


## The answer the viewer looks at: where the camera's line of sight meets the panel (-1: none).
func gazed_choice(camera: Node3D) -> int:
	if camera == null:
		return -1
	return choice_along(camera.global_position, -camera.global_transform.basis.z)


## The answer a ray meets (a mouse click on a screen); -1: none.
func choice_along(origin: Vector3, direction: Vector3) -> int:
	if not model.is_open():
		return -1
	var normal := global_transform.basis.z
	var facing := direction.dot(normal)
	if facing > -0.05:
		return -1  # looking away from the panel, or along it
	var distance := (global_position - origin).dot(normal) / facing
	if distance <= 0.0:
		return -1
	var hit := global_transform.affine_inverse() * (origin + direction * distance)
	return PromptModel.choice_at(hit.x, hit.y, model.choices.size())


## One frame. Returns the answer to send to the hub, or -1.
func process(now: float, delta: float, camera: Node3D, confirm: bool, dwell_s: float, direct: int = -1) -> int:
	if not model.is_visible(now):
		visible = false
		return -1
	var choice := model.update(now, delta, gazed_choice(camera), confirm, dwell_s, direct)
	refresh(now, dwell_s)
	return choice


func refresh(now: float, dwell_s: float) -> void:
	_question.text = model.text
	_footer.text = model.verdict
	var left := model.time_fraction(now)
	_bar.visible = model.is_open()
	_stretch(_bar, left, BAR_Y)
	var fraction := model.dwell_fraction(dwell_s)
	for index in PromptModel.MAX_CHOICES:
		var used := index < model.choices.size()
		_rows[index].visible = used
		_strips[index].visible = used
		_labels[index].visible = used
		_fills[index].visible = used and model.is_open() and index == model.gazed and fraction > 0.0
		if not used:
			continue
		_labels[index].text = model.row_text(index)
		var colour := ROW_COLOUR
		if not model.is_open() and index == model.best:
			colour = ROW_BEST
		elif index == model.selected:
			colour = ROW_CHOSEN
		elif index == model.gazed:
			colour = ROW_GAZED
		(_rows[index].material_override as StandardMaterial3D).albedo_color = colour
		if _fills[index].visible:
			_stretch(_fills[index], fraction, PromptModel.row_y(index))


## Scales a full-width quad to a fraction of the width, keeping its left edge where it is.
func _stretch(node: MeshInstance3D, fraction: float, y: float) -> void:
	var part := clampf(fraction, 0.001, 1.0)
	node.scale = Vector3(part, 1.0, 1.0)
	node.position = Vector3(-PromptModel.WIDTH * 0.5 * (1.0 - part), y, node.position.z)


func _quad(node: MeshInstance3D, size: Vector2, colour: Color, priority: int) -> void:
	var mesh := QuadMesh.new()
	mesh.size = size
	node.mesh = mesh
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.albedo_color = colour
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.no_depth_test = true
	material.render_priority = priority
	node.material_override = material
	add_child(node)


func _text(label: Label3D, size: int, colour: Color, alignment: HorizontalAlignment) -> void:
	label.font_size = size
	label.pixel_size = 0.0016
	label.outline_size = 8
	label.modulate = colour
	label.outline_modulate = Color(0.0, 0.0, 0.0, 0.9)
	label.horizontal_alignment = alignment
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.no_depth_test = true
	label.render_priority = 11
	label.double_sided = false
	add_child(label)
