extends "res://tests/test_suite.gd"
## The pages in a headset: where a ray meets the panel, that a press reaches a button; and the area of a
## film in the headset decoder's picture (SurfaceTexture's matrix).

var _world: Node3D = null
var _panel: UiPanel = null
var _camera: Camera3D = null


func _setup() -> void:
	_world = Node3D.new()
	(Engine.get_main_loop() as SceneTree).root.add_child(_world)
	_camera = Camera3D.new()
	_world.add_child(_camera)
	_panel = UiPanel.new()
	_world.add_child(_panel)
	_camera.position = Vector3(1.0, 1.6, 2.0)
	_camera.rotation_degrees = Vector3(20.0, 90.0, 0.0)  # looking to the left and up a little
	_panel.set_shown(true, _camera)


func cleanup() -> void:
	if _world != null:
		_world.free()
		_world = null


func test_a_ray_meets_the_panel() -> void:
	_setup()
	var middle := Vector2(UiPanel.PIXELS) / 2.0
	for pixel: Vector2 in [middle, Vector2(10.0, 10.0), Vector2(1000.0, 30.0), Vector2(40.0, 620.0)]:
		var place := _panel.in_room(pixel)
		var hit := _panel.meet(_camera.global_position, (place - _camera.global_position).normalized())
		check(hit.distance_to(pixel) < 1.0, "%s: met at %s" % [pixel, hit])
	check_near(_panel.in_room(middle).x, 1.0 - UiPanel.DISTANCE_M, 0.005, "it stands where the viewer looks")
	check_near(_panel.in_room(middle).z, 2.0, 1e-4, "straight ahead")
	check(_panel.in_room(Vector2.ZERO).z > 2.0, "its left edge is at the viewer's left")
	check_eq(_panel.meet(_camera.global_position, Vector3(1.0, 0.0, 0.0)), Vector2(-1.0, -1.0), "looking away")
	check_eq(_panel.meet(_camera.global_position, Vector3(-1.0, 3.0, 0.0).normalized()), Vector2(-1.0, -1.0), "past it")
	_panel.set_shown(false, _camera)
	check_eq(_panel.meet(_camera.global_position, Vector3(-1.0, 0.0, 0.0)), Vector2(-1.0, -1.0), "a hidden panel")


func test_a_press_reaches_a_button() -> void:
	_setup()
	var pressed := [0]
	var button := Button.new()
	button.position = Vector2(100.0, 200.0)
	button.size = Vector2(200.0, 60.0)
	button.pressed.connect(func() -> void: pressed[0] += 1)
	_panel.viewport.add_child(button)
	_panel.point(Vector2(180.0, 230.0))
	_panel.press(true)
	_panel.press(false)
	check_eq(pressed[0], 1, "pointed at and pressed")
	_panel.point(Vector2(180.0, 400.0))
	_panel.press(true)
	_panel.press(false)
	check_eq(pressed[0], 1, "beside it")


func test_the_part_of_the_decoder_picture_that_is_the_film() -> void:
	# a 1920 x 1080 film in a 1920 x 1088 buffer, upside down as SurfaceTexture hands it over
	var part := 1080.0 / 1088.0
	var matrix := PackedFloat32Array([
		1.0, 0.0, 0.0, 0.0, 0.0, -part, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, part, 0.0, 1.0])
	var rows := TextureBackend.area_rows(matrix)
	check_near(rows[0].dot(Vector3(0.25, 0.0, 1.0)), 0.25, 1e-6, "across")
	check_near(rows[1].dot(Vector3(0.0, 0.0, 1.0)), 0.0, 1e-6, "the film's upper edge")
	check_near(rows[1].dot(Vector3(0.0, 1.0, 1.0)), part, 1e-6, "its lower edge: above the padding")
	var nothing := TextureBackend.area_rows(PackedFloat32Array())
	check_eq([nothing[0], nothing[1]], [Vector3(1.0, 0.0, 0.0), Vector3(0.0, 1.0, 0.0)], "not known: the whole picture")
