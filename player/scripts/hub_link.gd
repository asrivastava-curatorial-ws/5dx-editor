class_name HubLink
extends Node
## This player as a seat of the interactive hub (5dx play), through the 5Dx plug-in's autoload FiveDx:
## it shows the hub's questions and sends the viewer's answers and seat buttons. A scene of your own
## (extra_scene) can use the same FiveDx for everything else the plug-in offers.

## The script of the plug-in's autoload "FiveDx" (addons/fivedx), for typed access to it.
const Hub := preload("res://addons/fivedx/fivedx.gd")

var cfg: AppConfig
var camera: Node3D
var hub: Hub = null
var seat_input := SeatInput.new()
var panel := PromptPanel.new()
var _direct_choice := -1


func setup(config: AppConfig, xr_camera: Node3D, plugin: Node) -> void:
	cfg = config
	camera = xr_camera
	name = "HubLink"
	add_child(panel)
	hub = plugin as Hub
	if hub == null:
		push_warning("the 5Dx plug-in is switched off in this project (no autoload FiveDx): no questions")
		return
	hub.connected.connect(_on_connected)
	hub.disconnected.connect(_on_disconnected)
	hub.refused.connect(_on_refused)
	hub.prompt_opened.connect(_on_prompt)
	hub.prompt_closed.connect(_on_prompt_end)
	hub.message_received.connect(_on_message)
	if not is_on():
		return
	hub.url = cfg.play_url
	hub.role = "headset"
	hub.seat = cfg.play_seat()
	hub.player_name = cfg.client_id
	hub.open()


## The player was given a hub (play_url): keys and buttons belong to the show.
func is_on() -> bool:
	return not cfg.play_url.is_empty()


func close() -> void:
	if is_instance_valid(hub):
		hub.close()


## Drives the question panel. An answer is chosen by looking at it for prompt_dwell_s, by looking at
## it and pulling a trigger, with the keys 1-4, a click, or a seat button (see seat_button).
func process(now: float, delta: float, confirm: bool, hidden: bool) -> void:
	var choice := panel.process(now, delta, camera, confirm, cfg.prompt_dwell_s, _direct_choice)
	_direct_choice = -1
	if choice >= 0 and hub != null:
		hub.answer(choice, panel.model.id)
	panel.visible = panel.model.is_visible(now) and not hidden


## A question is open: a click or a key answers it.
func is_asking() -> bool:
	return panel.model.is_open()


## The answer (0-3) a viewer gives outright; false if there is no question.
func answer(index: int) -> bool:
	if not is_asking() or index < 0:
		return false
	_direct_choice = index
	return true


## A click on the screen: the answer it meets, if any.
func click(from: Vector3, direction: Vector3) -> bool:
	return is_asking() and panel.visible and answer(panel.choice_along(from, direction))


## A seat button (the keys A-D, a game controller's A B X Y, the headset controllers' A B X Y):
## while a question is open it answers it; otherwise it goes to the hub as this seat's button, for
## the show's logic blocks. Returns false if the show has no use for it.
func seat_button(index: int, pressed: bool) -> bool:
	if index < 0 or not is_on():
		return false
	if pressed and is_asking():
		return answer(index)
	if hub == null or not cfg.seat_buttons or not hub.is_online():
		return false
	if seat_input.change(index, pressed):
		hub.button(seat_input.name_of(index), pressed)
	return true


## A key of the keyboard; false if the show has no use for it.
func key(keycode: Key, pressed: bool) -> bool:
	if not is_on() or not cfg.answer_keys:
		return false
	var button := SeatInput.button_of_key(keycode)
	if button >= 0:
		seat_button(button, pressed)
		return true
	return pressed and answer(SeatInput.answer_of_key(keycode))


func recentre() -> void:
	if panel.visible:
		panel.place(camera, cfg.prompt_distance_m)


func words() -> String:
	if hub == null:
		return "off (the 5Dx plug-in is switched off)"
	if not is_on():
		return "off (no play_url)"
	if hub.is_online():
		return "online, seat %s" % hub.seat
	return "connecting, seat %s  %s" % [hub.seat, hub.last_error()]


func _on_connected(welcome: Dictionary) -> void:
	print("interactive hub: connected for seat %s (%s)" % [hub.seat, str(welcome.get("title", ""))])
	seat_input.clear()
	seat_input.set_names(welcome.get("buttons"))
	if typeof(welcome.get("prompt")) != TYPE_DICTIONARY:
		panel.clear()  # an open question follows as prompt_opened


func _on_prompt(prompt: Dictionary) -> void:
	panel.show_prompt(prompt, ClockSync.local_now(), camera, cfg.prompt_distance_m)


func _on_prompt_end(result: Dictionary) -> void:
	panel.end_prompt(result, ClockSync.local_now(), cfg.prompt_result_s)


func _on_message(type: String, message: Dictionary) -> void:
	if type == "answered":
		panel.model.acknowledge(message)


func _on_disconnected(code: int, reason: String) -> void:
	print("interactive hub: connection lost (%d %s); the film goes on" % [code, reason])
	seat_input.clear()
	panel.clear()


func _on_refused(code: String, message: String) -> void:
	push_warning("interactive hub refused this player (%s): %s" % [code, message])
