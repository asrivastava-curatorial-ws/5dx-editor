extends Node3D
## Meteor run: a small game for one seat of an interactive show of 5Dx Editor.
## Attach it to an empty Node3D and run the scene (F6) while the show runs.
## The arrow keys steer, and so do the buttons B and C of the seat. A meteor that hits
## sends the event "hit"; what follows is decided by the blocks of the show.

const SEAT := "A1"

var ship := Node3D.new()
var rider := FiveDxSeatMotion.new()  # tells the show what somebody in this ship feels
var words := Label.new()
var meteors: Array[MeshInstance3D] = []
var speed := 0.0  # metres a second
var side := 0.0  # metres a second, to the right
var buttons := 0.0  # -1 while B is held, +1 while C is held
var next_meteor := 60.0  # metres


func _ready() -> void:
	build_the_world()
	rider.seat = SEAT
	FiveDx.connected.connect(func(_welcome: Dictionary) -> void: FiveDx.start_session())
	FiveDx.input_received.connect(_on_button)
	FiveDx.event_received.connect(_on_event)
	FiveDx.phase_changed.connect(_on_phase)


func _physics_process(delta: float) -> void:
	# the ship flies while the session runs, and glides to a stop when it does not
	speed = move_toward(speed, 30.0 if FiveDx.is_running() else 0.0, 10.0 * delta)
	var steer := clampf(Input.get_axis("ui_left", "ui_right") + buttons, -1.0, 1.0)
	side = lerpf(side, steer * 0.3 * speed, 3.0 * delta)
	ship.position += Vector3(side, 0.0, -speed) * delta
	ship.position.x = clampf(ship.position.x, -8.0, 8.0)
	ship.rotation.z = -side * 0.04  # leans into the bend
	rider.rumble = speed / 150.0  # the engine, felt in the seat
	fly_through_the_meteors()
	var score: float = FiveDx.seat_info(SEAT).get("score", 0.0)
	words.text = "%s   %d km/h   %d points" % [FiveDx.phase, speed * 3.6, score]


func fly_through_the_meteors() -> void:
	if -ship.position.z > next_meteor:
		next_meteor += randf_range(15.0, 40.0)
		var meteor := MeshInstance3D.new()
		meteor.mesh = SphereMesh.new()
		meteor.scale = Vector3.ONE * 3.0
		meteor.position = Vector3(randf_range(-8.0, 8.0), 0.0, ship.position.z - 120.0)
		add_child(meteor)
		meteors.append(meteor)
	for meteor: MeshInstance3D in meteors.duplicate():
		if meteor.position.distance_to(ship.position) < 2.5:
			FiveDx.event("hit", SEAT)
			remove(meteor)
		elif meteor.position.z > ship.position.z + 5.0:
			FiveDx.add_score(SEAT, 1.0)  # got past it
			remove(meteor)


func remove(meteor: MeshInstance3D) -> void:
	meteors.erase(meteor)
	meteor.queue_free()


# ---------------------------------------------------------------- what the show says
func _on_button(seat: String, button: String, pressed: bool) -> void:
	if seat != SEAT:
		return
	if button == "b":
		buttons = -1.0 if pressed else 0.0
	elif button == "c":
		buttons = 1.0 if pressed else 0.0


func _on_event(event_name: String, seat: String, _info: Dictionary) -> void:
	if not seat.is_empty() and seat != SEAT:
		return
	match event_name:
		"fire":  # button A, let through by the show's blocks: the nearest meteor is gone
			if not meteors.is_empty():
				FiveDx.add_score(SEAT, 5.0)
				remove(meteors[0])
		"route.canyon":  # the audience has voted
			rider.effects = {"fog": 0.6}
		"route.ridge":
			rider.effects = {"wind": 1.0}


func _on_phase(phase: String, _info: Dictionary) -> void:
	if phase == "lobby" or phase == "results":
		rider.effects = {}


# ---------------------------------------------------------------- the picture
func build_the_world() -> void:
	var hull := MeshInstance3D.new()
	hull.mesh = BoxMesh.new()
	hull.scale = Vector3(1.6, 0.4, 3.0)
	var camera := Camera3D.new()
	camera.position = Vector3(0.0, 2.5, 7.0)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-50.0, 30.0, 0.0)
	for node: Node in [hull, camera, rider]:
		ship.add_child(node)
	add_child(ship)
	add_child(sun)
	add_child(words)
