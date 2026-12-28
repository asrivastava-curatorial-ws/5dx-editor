class_name UiPointer
extends Node3D
## What the viewer in a headset points with: the beam of a controller - the one whose trigger was pulled
## last - or, where no controller is in use, the direction of his view with a dot in the middle. A pinch of
## the fingers counts as a trigger (OpenXR hand interaction).

signal pulled_beside  # a trigger was pulled while not pointing at the pages

const PULL := 0.6
const LET_GO := 0.35
const BEAM_M := 3.0
const SCROLL_EVERY_S := 0.12

var panel: UiPanel
var camera: Node3D
var hands: Array[XRController3D] = []
## A pointer from elsewhere (the mouse in a window that tries out the headset's pages, a test):
## {"from": Vector3, "direction": Vector3, "pulled": bool}.
var stand_in := {}
var _active: XRController3D = null
var _pulled := {}
var _beam := MeshInstance3D.new()
var _dot := MeshInstance3D.new()
var _solid := false
var _scroll_wait := 0.0


func setup(ui_panel: UiPanel, xr_camera: Node3D, controllers: Array[XRController3D]) -> void:
	name = "UiPointer"
	panel = ui_panel
	camera = xr_camera
	hands = controllers
	var line := BoxMesh.new()
	line.size = Vector3(0.0025, 0.0025, 1.0)
	_beam.mesh = line
	_beam.material_override = _paint(Color(0.92, 0.95, 1.0, 0.55), 6)
	var ball := SphereMesh.new()
	ball.radius = 0.008
	ball.height = 0.016
	_dot.mesh = ball
	_dot.material_override = _paint(Color(0.27, 0.82, 0.89), 7)
	for part: MeshInstance3D in [_beam, _dot]:
		part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		part.visible = false
		add_child(part)


## One frame. Returns true if a trigger was pulled just now (a question of the show takes it).
func process(delta: float) -> bool:
	var pull := _triggers()
	var from := camera.global_position
	var direction := -camera.global_transform.basis.z
	var by_hand := _active != null and _active.get_is_active()
	if not stand_in.is_empty():
		from = stand_in["from"]
		direction = stand_in["direction"]
	elif by_hand:
		from = _active.global_position
		direction = -_active.global_transform.basis.z
	var pixel := panel.meet(from, direction)
	panel.point(pixel)
	_solid = panel.is_solid(pixel)
	_draw(from, direction, pixel, by_hand)
	if pull == 1:
		if _solid:
			panel.press(true)
		else:
			pulled_beside.emit()
	elif pull == -1:
		panel.press(false)
	_scroll(delta)
	return pull == 1


## The pointer is over something of the pages.
func is_over_pages() -> bool:
	return _solid


## 1: a trigger was pulled just now, -1: let go, 0: neither.
func _triggers() -> int:
	var out := 0
	if not stand_in.is_empty():
		if not bool(_pulled.get(self, false)):
			if bool(stand_in.get("pulled", false)):
				_pulled[self] = true
				out = 1
		elif bool(stand_in.get("released", false)):  # one frame later at the earliest: a quick click counts too
			_pulled[self] = false
			stand_in["pulled"] = false
			out = -1
		return out
	for hand in hands:
		var value := hand.get_float("trigger") if hand.get_is_active() else 0.0
		var was: bool = _pulled.get(hand, false)
		if not was and value > PULL:
			_pulled[hand] = true
			_active = hand
			out = 1
		elif was and value < LET_GO:
			_pulled[hand] = false
			if hand == _active:
				out = -1
	if _active == null or not _active.get_is_active():
		_active = null
		for hand in hands:
			if hand.get_is_active():
				_active = hand
	return out


func _draw(from: Vector3, direction: Vector3, pixel: Vector2, by_hand: bool) -> void:
	var wanted := panel.visible
	var end := panel.in_room(pixel) if pixel.x >= 0.0 else from + direction.normalized() * BEAM_M
	_beam.visible = wanted and by_hand
	_dot.visible = wanted and pixel.x >= 0.0
	if _dot.visible:
		_dot.global_position = end
	if _beam.visible:
		var length := maxf(from.distance_to(end), 0.05)
		_beam.global_transform = Transform3D(_looking(direction), from.lerp(end, 0.5))
		_beam.scale = Vector3(1.0, 1.0, length)


## Thumbsticks turn the wheel while the pages are pointed at.
func _scroll(delta: float) -> void:
	_scroll_wait = maxf(_scroll_wait - delta, 0.0)
	if not _solid or _scroll_wait > 0.0:
		return
	for hand in hands:
		if not hand.get_is_active():
			continue
		var stick := hand.get_vector2("primary").y
		if absf(stick) > 0.4:
			panel.scroll(stick < 0.0)
			_scroll_wait = SCROLL_EVERY_S


static func _looking(direction: Vector3) -> Basis:
	var up := Vector3.UP if absf(direction.normalized().y) < 0.99 else Vector3.RIGHT
	return Basis.looking_at(direction, up)


static func _paint(colour: Color, priority: int) -> StandardMaterial3D:
	var out := StandardMaterial3D.new()
	out.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	out.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	out.albedo_color = colour
	out.no_depth_test = true
	out.render_priority = priority
	return out
