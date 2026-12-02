extends RefCounted
## A stand-in for WebSocketPeer in the tests of the hub link (FiveDxLink, FiveDx): the test sets its
## state and fills its inbox.

var state := WebSocketPeer.STATE_CONNECTING
var url := ""
var sent: Array[String] = []
var inbox: Array[String] = []
var close_code := -1
var close_reason := ""
var connect_result := OK


func connect_to_url(to: String) -> int:
	url = to
	return connect_result


func poll() -> void:
	pass


func get_ready_state() -> int:
	return state


func get_available_packet_count() -> int:
	return inbox.size()


func get_packet() -> PackedByteArray:
	var text: String = inbox.pop_front()
	return text.to_utf8_buffer()


func send_text(text: String) -> int:
	sent.append(text)
	return OK


func close(code: int = 1000, reason: String = "") -> void:
	state = WebSocketPeer.STATE_CLOSED
	close_code = code
	close_reason = reason


func get_close_code() -> int:
	return close_code


func get_close_reason() -> String:
	return close_reason


## The hub says something.
func receive(message: Dictionary) -> void:
	inbox.append(JSON.stringify(message))
