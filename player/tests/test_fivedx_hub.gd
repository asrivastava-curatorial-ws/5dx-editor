extends "res://tests/test_suite.gd"
## The 5Dx plug-in's autoload (addons/fivedx/fivedx.gd) as this player uses it: set up
## from the project's settings, opened by app.gd as this seat's headset, the hub's messages turned
## into the signals app.gd listens to, and the answers and seat buttons app.gd sends. The hub's side
## is the message file it shares with the Editor's own tests (fixtures/play_messages.json).

const FakeSocket := preload("res://tests/fake_socket.gd")
const HubScript := preload("res://addons/fivedx/fivedx.gd")

var sockets: Array = []
var seen: Array = []  # [what happened, its first argument], in order
var fixtures: Dictionary = {}
var _hubs: Array = []


func cleanup() -> void:
	for hub: Node in _hubs:
		(hub.get("link") as FiveDxLink).stop()
		hub.free()
	_hubs.clear()


func _new_socket() -> RefCounted:
	var socket := FakeSocket.new()
	sockets.append(socket)
	return socket


## A hub node as the autoload is, with a simulated socket. The test runner works before the scene
## tree is live, so _ready() is called here; cleanup() frees the node.
func _hub() -> Node:
	sockets = []
	seen = []
	fixtures = read_json("play_messages.json")
	var hub: Node = HubScript.new()
	_hubs.append(hub)
	hub.set("link", FiveDxLink.new(_new_socket))
	hub.call("_ready")
	hub.connect("connected", func(welcome: Dictionary) -> void: seen.append(["connected", welcome]))
	hub.connect("prompt_opened", func(prompt: Dictionary) -> void: seen.append(["prompt_opened", prompt]))
	hub.connect("prompt_closed", func(result: Dictionary) -> void: seen.append(["prompt_closed", result]))
	hub.connect("disconnected", func(code: int, _reason: String) -> void: seen.append(["disconnected", code]))
	hub.connect("message_received", func(type: String, message: Dictionary) -> void: seen.append([type, message]))
	return hub


## Opens the hub as app.gd does and lets the simulated hub welcome it.
func _open(hub: Node, welcome: Dictionary) -> RefCounted:
	hub.set("url", "ws://192.168.10.2:47020/ws")
	hub.set("role", "headset")
	hub.set("seat", "A1")
	hub.set("player_name", "VR-01")
	hub.call("open")
	var link: FiveDxLink = hub.get("link")
	var now := Time.get_ticks_usec() / 1e6
	link.poll(now)
	var socket: RefCounted = sockets.back()
	socket.set("state", WebSocketPeer.STATE_OPEN)
	link.poll(now + 0.1)
	socket.call("receive", welcome)
	link.poll(now + 0.2)
	return socket


func _names() -> Array:
	var names: Array = []
	for entry: Array in seen:
		names.append(entry[0])
	return names


func test_settings_of_the_project_and_no_connection_of_its_own() -> void:
	var hub := _hub()
	check_eq(str(hub.get("role")), "headset", "project.godot: the role of a headset")
	check(not bool(hub.get("auto_connect")), "project.godot: it waits for app.gd")
	check_eq(sockets.size(), 0, "so nothing was opened")
	check(not bool(hub.call("is_online")), "offline")


func test_welcome_with_an_open_question() -> void:
	var hub := _hub()
	var socket := _open(hub, fixtures["welcome_with_open_prompt"])
	var hello: Dictionary = JSON.parse_string((socket.get("sent") as Array)[0])
	check_eq(hello, {"type": "hello", "play": 1.0, "role": "headset", "seat": "A1", "name": "VR-01"}, "the hello")
	check(bool(hub.call("is_online")), "online")
	check_eq(_names(), ["connected", "prompt_opened"], "connected, then the open question")
	check_eq((seen[0][1] as Dictionary).get("buttons"), ["a", "b", "c", "d"], "the welcome names the seat buttons")
	check_eq(str((seen[1][1] as Dictionary)["id"]), "q1", "question q1")


func test_questions_answers_and_buttons() -> void:
	var hub := _hub()
	var welcome: Dictionary = (fixtures["welcome_with_open_prompt"] as Dictionary).duplicate()
	welcome["prompt"] = null
	var socket := _open(hub, welcome)
	check_eq(_names(), ["connected"], "no question at first")
	socket.call("receive", fixtures["prompt_each"])
	socket.call("receive", fixtures["answered"])
	socket.call("receive", fixtures["prompt_end_right"])
	(hub.get("link") as FiveDxLink).poll(Time.get_ticks_usec() / 1e6)
	check_eq(
		_names(),
		["connected", "prompt_opened", "prompt", "answered", "prompt_closed", "prompt_end"],
		"each message, and the signals app.gd uses, in order"
	)
	check(hub.call("answer", 1, "q1"), "an answer is sent")
	check(hub.call("button", "b", true), "a button is sent")
	check(hub.call("button", "b", false), "and let go")
	var sent: Array = socket.get("sent")
	check_eq(JSON.parse_string(sent[1]), {"type": "answer", "choice": 1.0, "prompt": "q1"}, "the answer")
	check_eq(JSON.parse_string(sent[2]), {"type": "input", "button": "b", "pressed": true}, "the press")
	check_eq(JSON.parse_string(sent[3]), {"type": "input", "button": "b", "pressed": false}, "the release")


func test_a_lost_hub_is_reported() -> void:
	var hub := _hub()
	var socket := _open(hub, fixtures["welcome_with_open_prompt"])
	socket.call("close", 1006, "")
	(hub.get("link") as FiveDxLink).poll(Time.get_ticks_usec() / 1e6)
	check(not bool(hub.call("is_online")), "offline")
	check_eq(seen.back(), ["disconnected", 1006], "disconnected, with the code")
	check(not hub.call("answer", 0), "nothing is sent while the hub is away")
