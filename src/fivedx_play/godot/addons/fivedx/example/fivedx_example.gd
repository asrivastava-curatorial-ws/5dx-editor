extends Control
## A first test of the 5Dx add-on: attach this script to an empty Control node and run the
## scene while "5dx play run -c play.toml" runs (on this computer, or set fivedx/url).
##
##   Enter  start the session        H  the event "hit" for the first seat
##   P      pause / resume           J  move the first seat directly (a jolt and a shake)
##   X      end the session          Q  ask everybody a question (a vote)
##
## It shows the seats and their scores and writes what the hub says to the output panel.

var _label := Label.new()


func _ready() -> void:
	_label.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 16)
	add_child(_label)
	FiveDx.connected.connect(func(_welcome: Dictionary) -> void: _redraw())
	FiveDx.disconnected.connect(func(_code: int, _reason: String) -> void: _redraw())
	FiveDx.refused.connect(func(_code: String, message: String) -> void: print("refused by the hub: ", message))
	FiveDx.phase_changed.connect(func(_phase: String, _info: Dictionary) -> void: _redraw())
	FiveDx.seats_changed.connect(func(_seats: Array) -> void: _redraw())
	FiveDx.event_received.connect(_on_event)
	FiveDx.input_received.connect(_on_button)
	FiveDx.prompt_closed.connect(_on_answers)
	FiveDx.hub_error.connect(func(_code: String, message: String) -> void: print("the hub says: ", message))
	_redraw()


func _unhandled_key_input(event: InputEvent) -> void:
	var key := event as InputEventKey
	if key == null or not key.pressed or key.echo:
		return
	var first := "" if FiveDx.seats.is_empty() else str(FiveDx.seats[0].get("id", ""))
	match key.keycode:
		KEY_ENTER:
			FiveDx.start_session()
		KEY_P:
			if FiveDx.phase == "paused":
				FiveDx.resume_session()
			else:
				FiveDx.pause_session()
		KEY_X:
			FiveDx.end_session()
		KEY_H:
			FiveDx.event("hit", first)
		KEY_J:
			FiveDx.react(first, Vector3(0.0, 0.0, 2.5), 0.25, {"vibration": 0.8}, 0.4)
		KEY_Q:
			FiveDx.ask("Which way?", ["Left", "Right"], 8.0, "vote")


func _on_event(event_name: String, seat: String, _info: Dictionary) -> void:
	print("event '%s'%s" % [event_name, "" if seat.is_empty() else " for seat " + seat])


func _on_button(seat: String, button: String, pressed: bool) -> void:
	print("seat %s: button %s %s" % [seat, button, "pressed" if pressed else "let go"])


func _on_answers(result: Dictionary) -> void:
	if bool(result.get("cancelled", false)):
		return
	print("answers to '%s': %s -> %s" % [result.get("text", ""), result.get("counts", []), result.get("winner")])


func _redraw() -> void:
	var lines: PackedStringArray = []
	if FiveDx.is_online():
		lines.append("%s - %s" % [FiveDx.title, FiveDx.phase])
	else:
		lines.append("not connected to %s  %s" % [FiveDx.url, FiveDx.last_error()])
	for entry: Variant in FiveDx.seats:
		var info: Dictionary = entry
		lines.append("%-8s %-16s %6s   %s" % [
			info.get("id", ""), info.get("name", ""), info.get("score", 0),
			"connected" if int(info.get("clients", 0)) > 0 else ""])
	lines.append("")
	lines.append("Enter start   P pause   X end   H hit   J jolt   Q question")
	_label.text = "\n".join(lines)
