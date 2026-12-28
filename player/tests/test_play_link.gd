extends "res://tests/test_suite.gd"
## The link to the interactive hub - FiveDxLink of the 5Dx plug-in (addons/fivedx), which
## the player uses through the autoload FiveDx - with a simulated socket: hello and welcome, messages,
## a hub that is away, a hub that refuses this player, and coming back after a lost connection.

const FakeSocket := preload("res://tests/fake_socket.gd")

var sockets: Array = []
var link: FiveDxLink
var welcomes: Array[Dictionary] = []
var messages: Array[Dictionary] = []
var closes: Array = []
var refusals: Array = []


func _setup() -> void:
	sockets = []
	link = FiveDxLink.new(_new_socket)
	link.url = "ws://192.168.10.2:47020/ws"
	link.role = "headset"
	link.seat = "A3"
	link.player_name = "VR-03"
	link.welcomed.connect(func(w: Dictionary) -> void: welcomes.append(w))
	link.message_received.connect(func(_t: String, m: Dictionary) -> void: messages.append(m))
	link.closed.connect(func(code: int, reason: String) -> void: closes.append([code, reason]))
	link.refused.connect(func(code: String, text: String) -> void: refusals.append([code, text]))


## The link keeps the functions above, and they keep this test: nothing would ever be freed.
func cleanup() -> void:
	link = null


func _new_socket() -> RefCounted:
	var socket := FakeSocket.new()
	sockets.append(socket)
	return socket


func _online(now: float) -> RefCounted:
	link.start(now)
	link.poll(now)
	var socket: RefCounted = sockets.back()
	socket.set("state", WebSocketPeer.STATE_OPEN)
	link.poll(now + 0.1)
	socket.call("receive", {"type": "welcome", "play": 1, "title": "Ride", "seat": "A3", "prompt": null})
	link.poll(now + 0.2)
	return socket


func test_hello_welcome_and_messages() -> void:
	_setup()
	link.poll(1.0)
	check_eq(sockets.size(), 0, "nothing happens before start()")
	link.start(1.0)
	link.poll(1.0)
	check_eq(sockets.size(), 1, "a socket was opened")
	var socket: RefCounted = sockets[0]
	check_eq(socket.get("url"), "ws://192.168.10.2:47020/ws", "to the hub's address")
	check(not link.send("answer", {"choice": 0}), "nothing can be sent before the welcome")
	link.poll(1.5)
	check_eq((socket.get("sent") as Array).size(), 0, "no hello while the socket is still connecting")
	socket.set("state", WebSocketPeer.STATE_OPEN)
	link.poll(2.0)
	var hello: Dictionary = JSON.parse_string((socket.get("sent") as Array)[0])
	check_eq(hello, {"type": "hello", "play": 1.0, "role": "headset", "seat": "A3", "name": "VR-03"}, "the hello")
	check(not link.online, "not online before the welcome")
	socket.call("receive", {"type": "prompt", "id": "q0"})
	socket.call("receive", {"type": "welcome", "play": 1, "title": "Ride"})
	socket.call("receive", {"type": "prompt", "id": "q1", "text": "Which way?"})
	(socket.get("inbox") as Array).append("this is not JSON")
	(socket.get("inbox") as Array).append("[1, 2]")
	link.poll(2.1)
	check(link.online, "online after the welcome")
	check_eq(welcomes.size(), 1, "one welcome")
	check_eq(messages.size(), 1, "what came before the welcome and what is not a message is left out")
	check_eq(str(messages[0]["id"]), "q1", "the question arrived")
	check(link.send("answer", {"prompt": "q1", "choice": 1, "seat": null}), "an answer is sent")
	var answer: Dictionary = JSON.parse_string((socket.get("sent") as Array)[1])
	check_eq(answer, {"type": "answer", "prompt": "q1", "choice": 1.0}, "empty fields are left out")
	check_eq(link.messages_out, 1, "counted")


func test_a_hub_that_is_away_is_asked_again_with_longer_pauses() -> void:
	_setup()
	link.start(0.0)
	link.poll(0.0)
	link.poll(5.9)
	check_eq(sockets.size(), 1, "still waiting for the first try")
	link.poll(6.1)
	check_eq(link.last_error, "the hub does not answer", "the reason is kept")
	check_eq(int(sockets[0].get("close_code")), 1000, "the stuck socket was closed")
	link.poll(6.5)
	check_eq(sockets.size(), 1, "half a second of pause first")
	link.poll(6.7)
	check_eq(sockets.size(), 2, "second try")
	link.poll(12.8)
	link.poll(13.7)
	check_eq(sockets.size(), 2, "now a second of pause")
	link.poll(13.9)
	check_eq(sockets.size(), 3, "third try")
	check_eq(closes.size(), 0, "it was never online: no 'closed'")
	link.stop()
	link.poll(60.0)
	check_eq(sockets.size(), 3, "stopped: no more tries")


func test_a_refusal_is_reported_and_retried_slowly() -> void:
	_setup()
	link.start(0.0)
	link.poll(0.0)
	var socket: RefCounted = sockets[0]
	socket.set("state", WebSocketPeer.STATE_OPEN)
	link.poll(0.1)
	socket.call("receive", {"type": "error", "code": "seat", "message": "there is no seat 'A3'"})
	link.poll(0.2)
	check_eq(refusals, [["seat", "there is no seat 'A3'"]], "the hub's reason is passed on")
	socket.call("close", 4001, "seat")
	link.poll(0.3)
	check(not link.online, "not online")
	link.poll(10.0)
	check_eq(sockets.size(), 1, "no hurry: asking again at once would not help")
	link.poll(15.4)
	check_eq(sockets.size(), 2, "asked again after 15 s (the operator may have added the seat)")


func test_a_lost_connection_comes_back() -> void:
	_setup()
	var socket := _online(1.0)
	check(link.online, "online")
	socket.call("close", 1006, "")
	link.poll(5.0)
	check(not link.online, "offline")
	check_eq(closes, [[1006, ""]], "'closed' once")
	check(not link.send("answer", {"choice": 0}), "nothing is sent while offline")
	link.poll(5.6)
	check_eq(sockets.size(), 2, "a new socket")
	var second: RefCounted = sockets[1]
	second.set("state", WebSocketPeer.STATE_OPEN)
	link.poll(5.7)
	second.call("receive", {"type": "welcome", "play": 1})
	link.poll(5.8)
	check(link.online, "online again")
	check_eq(welcomes.size(), 2, "welcomed again (it carries the open question, if any)")
	check_eq(link.connects, 2, "two connections so far")


func test_no_welcome_is_a_failed_try_and_one_shot_links_give_up() -> void:
	_setup()
	link.reconnect = false
	link.start(0.0)
	link.poll(0.0)
	sockets[0].set("state", WebSocketPeer.STATE_OPEN)
	link.poll(0.1)
	link.poll(6.2)
	check_eq(link.last_error, "no welcome from the hub", "the reason")
	check(not link.is_running(), "reconnect = false: it stops")
	link.poll(60.0)
	check_eq(sockets.size(), 1, "no second try")
