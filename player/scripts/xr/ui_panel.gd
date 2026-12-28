class_name UiPanel
extends Node3D
## The player's pages in a headset: a panel that stands in front of the viewer. The pages are drawn into
## a viewport of their own; UiPointer says where they are pointed at and pressed.

const PIXELS := Vector2i(1024, 640)  # the pages are laid out for this size ...
const FINER := 1.5  # ... and drawn finer: as fine as the headset shows them
const WIDTH_M := 1.8
const DISTANCE_M := 1.6
const BELOW_EYES_M := 0.12

var viewport := SubViewport.new()
var quad := MeshInstance3D.new()
var _at := Vector2(-1.0, -1.0)
var _pressed := false


func _init() -> void:
	name = "UiPanel"
	viewport.size = Vector2i(PIXELS * FINER)
	viewport.size_2d_override = PIXELS
	viewport.size_2d_override_stretch = true
	viewport.transparent_bg = true
	viewport.disable_3d = true
	viewport.gui_embed_subwindows = true
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(viewport)
	var mesh := QuadMesh.new()
	mesh.size = Vector2(WIDTH_M, WIDTH_M * PIXELS.y / PIXELS.x)
	quad.mesh = mesh
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.albedo_texture = viewport.get_texture()
	material.no_depth_test = true
	material.render_priority = 5
	quad.material_override = material
	add_child(quad)
	visible = false


## Shows or hides the panel. It appears where the viewer looks, upright, and stays there.
func set_shown(on: bool, camera: Node3D) -> void:
	if on == visible:
		return
	if on:
		place(camera)
	else:
		_let_go()
	visible = on
	viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS if on else SubViewport.UPDATE_DISABLED


func place(camera: Node3D) -> void:
	var forward := -camera.global_transform.basis.z
	forward.y = 0.0
	forward = forward.normalized() if forward.length() > 0.01 else Vector3.FORWARD
	global_position = camera.global_position + forward * DISTANCE_M + Vector3(0.0, -BELOW_EYES_M, 0.0)
	look_at(global_position + forward, Vector3.UP)


## Where a ray meets the panel, in pixels; (-1, -1): it does not.
func meet(from: Vector3, direction: Vector3) -> Vector2:
	if not visible:
		return Vector2(-1.0, -1.0)
	var normal := global_transform.basis.z.normalized()
	var facing := direction.dot(normal)
	if facing > -0.05:
		return Vector2(-1.0, -1.0)
	var distance := (global_position - from).dot(normal) / facing
	if distance <= 0.0:
		return Vector2(-1.0, -1.0)
	var hit := global_transform.affine_inverse() * (from + direction * distance)
	var size := (quad.mesh as QuadMesh).size
	var uv := Vector2(hit.x / size.x + 0.5, 0.5 - hit.y / size.y)
	if uv.x < 0.0 or uv.x > 1.0 or uv.y < 0.0 or uv.y > 1.0:
		return Vector2(-1.0, -1.0)
	return uv * Vector2(PIXELS)


## The place of a pixel of the panel in the room: the end of the pointer's beam.
func in_room(pixel: Vector2) -> Vector3:
	var size := (quad.mesh as QuadMesh).size
	var uv := pixel / Vector2(PIXELS)
	return global_transform * Vector3((uv.x - 0.5) * size.x, (0.5 - uv.y) * size.y, 0.002)


## True when something of the pages is under this pixel (else it is see-through: the film is behind it).
func is_solid(pixel: Vector2) -> bool:
	if pixel.x < 0.0:
		return false
	var under := viewport.gui_get_hovered_control()
	return under != null and under.mouse_filter != Control.MOUSE_FILTER_IGNORE


## The pointer is here (pixels; (-1, -1): beside the panel).
func point(pixel: Vector2) -> void:
	if pixel == _at or (pixel.x < 0.0 and not _pressed and _at.x < 0.0):
		return
	var motion := InputEventMouseMotion.new()
	motion.position = pixel
	motion.global_position = pixel
	motion.relative = pixel - _at
	motion.button_mask = MOUSE_BUTTON_MASK_LEFT if _pressed else 0
	_at = pixel
	viewport.push_input(motion, true)


func press(down: bool) -> void:
	if down == _pressed:
		return
	_pressed = down
	_button(MOUSE_BUTTON_LEFT, down)


## Turns the wheel under the pointer: a list scrolls.
func scroll(down: bool) -> void:
	for pressed: bool in [true, false]:
		_button(MOUSE_BUTTON_WHEEL_DOWN if down else MOUSE_BUTTON_WHEEL_UP, pressed)


func _button(index: MouseButton, down: bool) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = index
	event.pressed = down
	event.factor = 1.0
	event.position = _at
	event.global_position = _at
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if down and index == MOUSE_BUTTON_LEFT else 0
	viewport.push_input(event, true)


func _let_go() -> void:
	press(false)
	point(Vector2(-1.0, -1.0))
