class_name TheatreFinder
extends Node
## Joining a theatre without any file: finds the Control Servers in this network, asks one to be let in,
## and shows a code until somebody at the theatre's computer has compared it and let this player in.
##
## Finding: a small question ("5DX?") to everybody in the network on UDP port 47830; a Control Server
## answers with its name and port. Joining (HTTP, PROTOCOL.md "Joining"): POST /api/v1/join with the code,
## then GET /api/v1/join/<id> until the answer is "accepted", with this player's name and key, or "refused".

signal found_changed
signal state_changed

const PORT := 47830
const QUESTION := "5DX?"
const ASK_EVERY_S := 1.0
const LOOK_FOR_S := 6.0
const POLL_S := 1.5
const DEFAULT_SERVER_PORT := 8080
const IDLE := "idle"
const ASKING := "asking"
const WAITING := "waiting"
const ACCEPTED := "accepted"
const FAILED := "failed"

var found: Array[Dictionary] = []  # {"name", "address", "port", "version"}
var state := IDLE
var code := ""
var message := ""
var client_id := ""
var device_key := ""
var server := ""  # "http://192.168.10.2:8080"
var _socket: PacketPeerUDP = null
var _until := 0.0
var _next_ask := 0.0
var _next_poll := 0.0
var _id := ""
var _http := HTTPRequest.new()
var _busy := false


func _init() -> void:
	name = "TheatreFinder"
	_http.timeout = 6.0
	_http.request_completed.connect(_on_answer)
	add_child(_http)


## Asks the network for theatres, for a few seconds.
func look() -> void:
	found.clear()
	if _socket == null:
		_socket = PacketPeerUDP.new()
		_socket.set_broadcast_enabled(true)
		if _socket.bind(0) != OK:
			_socket = null
			message = "this device cannot ask the network"
			found_changed.emit()
			return
	_until = ClockSync.local_now() + LOOK_FOR_S
	_next_ask = 0.0
	message = ""
	found_changed.emit()


func is_looking() -> bool:
	return _socket != null


func _process(_delta: float) -> void:
	var now := ClockSync.local_now()
	if _socket != null:
		_ask_network(now)
	if state == WAITING and not _busy and now >= _next_poll:
		_next_poll = now + POLL_S
		_busy = _http.request("%s/api/v1/join/%s" % [server, _id]) == OK


func _ask_network(now: float) -> void:
	if now >= _next_ask:
		_next_ask = now + ASK_EVERY_S
		for address in broadcast_addresses(IP.get_local_addresses()):
			_socket.set_dest_address(address, PORT)
			_socket.put_packet(QUESTION.to_utf8_buffer())
	while _socket.get_available_packet_count() > 0:
		var text := _socket.get_packet().get_string_from_utf8()
		var theatre := read_reply(text, _socket.get_packet_ip())
		if not theatre.is_empty() and not _knows(theatre):
			found.append(theatre)
			found_changed.emit()
	if now > _until:
		_socket.close()
		_socket = null
		if found.is_empty():
			message = "No theatre answered. Is it started, and is this player in the same network?"
		found_changed.emit()


## Everybody (255.255.255.255), and everybody in each of this device's own networks: some networks pass
## on only the second kind.
static func broadcast_addresses(own: PackedStringArray) -> PackedStringArray:
	var out := PackedStringArray(["255.255.255.255"])
	for address in own:
		var parts := address.split(".")
		if parts.size() == 4 and parts[0] != "127" and not address.begins_with("169.254."):
			var all := "%s.%s.%s.255" % [parts[0], parts[1], parts[2]]
			if not all in out:
				out.append(all)
	out.append("127.0.0.1")  # a theatre on this very computer
	return out


## A Control Server's answer, or {} for anything else.
static func read_reply(text: String, address: String) -> Dictionary:
	var json := JSON.new()
	if json.parse(text) != OK or typeof(json.data) != TYPE_DICTIONARY:
		return {}
	var data: Dictionary = json.data
	if str(data.get("service", "")) != "5dx-theatre" or int(data.get("port", 0)) <= 0:
		return {}
	return {
		"name": str(data.get("name", address)).left(60), "address": address, "port": int(data["port"]),
		"version": str(data.get("version", "")),
	}


## The same theatre can answer twice, once for each way to it.
func _knows(theatre: Dictionary) -> bool:
	for other in found:
		if other["name"] == theatre["name"] and other["port"] == theatre["port"]:
			if other["address"].begins_with("127.") and not theatre["address"].begins_with("127."):
				other["address"] = theatre["address"]
			return true
	return false


## Asks a theatre to be let in. where: "192.168.10.2" or "192.168.10.2:8080" (a name works as well).
func join(where: String, device_name: String) -> void:
	server = base_url(where)
	if server.is_empty():
		_set_state(FAILED, "Type the address of the theatre's computer, for example 192.168.10.2")
		return
	code = "%04d" % (randi() % 10000)
	_id = ""
	_http.cancel_request()
	var body := JSON.stringify({"code": code, "device": device_name, "app_version": AppConfig.APP_VERSION})
	_busy = _http.request(
		server + "/api/v1/join", ["Content-Type: application/json"], HTTPClient.METHOD_POST, body
	) == OK
	_set_state(ASKING if _busy else FAILED, "" if _busy else "%s cannot be reached" % server)


func cancel() -> void:
	_http.cancel_request()
	_busy = false
	if state == WAITING and not _id.is_empty():
		_http.request("%s/api/v1/join/%s" % [server, _id], [], HTTPClient.METHOD_DELETE)
	_id = ""
	_set_state(IDLE, "")


## "192.168.10.2" -> "http://192.168.10.2:8080"; "" for what cannot be an address.
static func base_url(where: String) -> String:
	var text := where.strip_edges().trim_prefix("http://").trim_prefix("ws://")
	text = text.split("/")[0]
	if text.is_empty() or text.contains(" "):
		return ""
	return "http://" + (text if text.contains(":") else "%s:%d" % [text, DEFAULT_SERVER_PORT])


## The address the player connects to when it has been let in.
func device_url() -> String:
	return server.replace("http://", "ws://") + "/ws/v1/device"


func _on_answer(result: int, status: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	_busy = false
	if state == IDLE:
		return
	if result != HTTPRequest.RESULT_SUCCESS:
		if state == ASKING:
			_set_state(FAILED, "%s does not answer. Is the theatre started there?" % server.trim_prefix("http://"))
		return  # while waiting: the next question may get through
	var json := JSON.new()
	var data: Dictionary = {}
	if json.parse(body.get_string_from_utf8()) == OK and typeof(json.data) == TYPE_DICTIONARY:
		data = json.data
	if state == ASKING:
		if status == 201 and data.has("id"):
			_id = str(data["id"])
			_next_poll = 0.0
			_set_state(WAITING, "")
		elif status == 404:
			_set_state(FAILED, "This theatre is older than 5Dx Editor 6.0: it takes only players with a setup file.")
		else:
			_set_state(FAILED, "The theatre refused: %s" % str(data.get("detail", status)))
	elif state == WAITING:
		match str(data.get("state", "")):
			"accepted":
				client_id = str(data.get("client_id", ""))
				device_key = str(data.get("device_key", ""))
				_set_state(ACCEPTED, "")
			"refused":
				_set_state(FAILED, "This player was not let in.")
			"":
				if status == 404:
					_set_state(FAILED, "Nobody let this player in for ten minutes. Ask again.")


func _set_state(new_state: String, new_message: String) -> void:
	state = new_state
	message = new_message
	state_changed.emit()
