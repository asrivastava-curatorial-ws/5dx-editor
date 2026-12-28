class_name TheatrePage
extends ScrollContainer
## Joining the theatre of 5Dx Editor, how the link is, and leaving it.

const KEYS := ["1", "2", "3", "4", "5", "6", "7", "8", "9", ".", "0", ":"]

var app: PlayerApp
var _column: VBoxContainer
var _outside: Control
var _waiting: Control
var _inside: Control
var _found: VBoxContainer
var _look: Button
var _address: LineEdit
var _message: Label
var _code: Label
var _facts: Label
var _seconds := 0.0


func setup(player: PlayerApp) -> void:
	app = player
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_column = UiKit.column([], 14)
	_column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	add_child(UiKit.limited(_column, 760.0))
	_build_outside()
	_build_waiting()
	_build_inside()
	app.finder.found_changed.connect(_show_found)
	app.finder.state_changed.connect(refresh)
	refresh()


func shown() -> void:
	if not app.theatre.is_on() and app.finder.state == TheatreFinder.IDLE and app.finder.found.is_empty():
		app.finder.look()
	refresh()


func refresh() -> void:
	var state := app.finder.state
	var on := app.theatre.is_on()
	_inside.visible = on
	_waiting.visible = not on and state in [TheatreFinder.WAITING, TheatreFinder.ASKING]
	_outside.visible = not on and not _waiting.visible
	_code.text = " ".join(app.finder.code.split(""))
	_message.text = app.finder.message
	_message.visible = not _message.text.is_empty()
	_show_found()
	_show_facts()


func _process(delta: float) -> void:
	if not is_visible_in_tree():
		return
	_seconds += delta
	if _seconds > 0.5:
		_seconds = 0.0
		_show_facts()


# ------------------------------------------------------------------ not in a theatre
func _build_outside() -> void:
	_found = UiKit.column([], 8)
	_look = UiKit.button("Look again", "radar", app.finder.look)
	_look.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	_address = LineEdit.new()
	_address.placeholder_text = "192.168.10.2"
	_address.custom_minimum_size.x = 260
	_address.text_submitted.connect(func(_text: String) -> void: _join(_address.text))
	var typed := UiKit.row([_address, UiKit.button("Join", "link",
		func() -> void: _join(_address.text))], 10)
	_message = UiKit.paragraph("", 15, UiTheme.ATTENTION)
	var heading := UiKit.label("Or type the address of its computer", 16, UiTheme.FG, UiTheme.FONT_MEDIUM)
	var by_hand := UiKit.column([heading, typed], 8)
	if app.in_headset():
		by_hand.add_child(_keypad())
	_outside = UiKit.column([
		UiKit.label("Join a theatre", 24, UiTheme.FG, UiTheme.FONT_BOLD),
		UiKit.paragraph(
			"In a theatre of 5Dx Editor this player gets its films over the network and plays them in step with the platforms,"
			+ " the effects and all other players. For your own films you do not need one."
		),
		_message, _found, _look, UiKit.space(1, 4), by_hand,
	], 14)
	_column.add_child(_outside)


func _keypad() -> Control:
	var grid := GridContainer.new()
	grid.columns = 3
	for spacing: String in ["h_separation", "v_separation"]:
		grid.add_theme_constant_override(spacing, 6)
	for key: String in KEYS:
		var button := UiKit.button(key, "", func() -> void: _address.text += key)
		button.custom_minimum_size = Vector2(72, 44)
		grid.add_child(button)
	var back := UiKit.button("", "delete", func() -> void: _address.text = _address.text.left(-1))
	back.custom_minimum_size = Vector2(72, 44)
	return UiKit.row([grid, UiKit.column([back])], 6)


func _show_found() -> void:
	if _found == null:
		return
	for child in _found.get_children():
		child.queue_free()
	for theatre in app.finder.found:
		var where := "%s:%d" % [theatre["address"], theatre["port"]]
		var words := UiKit.column([
			UiKit.label(theatre["name"], 17, UiTheme.FG, UiTheme.FONT_MEDIUM),
			UiKit.label(where, 14, UiTheme.FG_MUTED, UiTheme.MONO),
		], 2)
		words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var join := UiKit.button("Join", "", _join.bind(where), "Primary")
		join.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		_found.add_child(UiKit.panel(
			UiKit.row([UiKit.picture("theater", 26, UiTheme.ACCENT), words, join], 16),
			UiTheme.box(UiTheme.SUBTLE, 12, UiTheme.BORDER_MUTED), 18, 12
		))
	var looking := app.finder.is_looking()
	_look.disabled = looking
	_look.text = "Looking for theatres ..." if looking else "Look again"
	if app.finder.state == TheatreFinder.IDLE:
		_message.text = app.finder.message
		_message.visible = not _message.text.is_empty()


func _join(where: String) -> void:
	app.finder.join(where, app.device_name())


# ------------------------------------------------------------------ waiting to be let in
func _build_waiting() -> void:
	_code = UiKit.label("", 64, UiTheme.ACCENT, UiTheme.MONO_MEDIUM)
	var cancel := UiKit.button("Cancel", "x", app.finder.cancel)
	cancel.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	_waiting = UiKit.column([
		UiKit.label("Waiting to be let in", 24, UiTheme.FG, UiTheme.FONT_BOLD),
		UiKit.paragraph(
			"On the theatre's computer, 5Dx Editor now shows this player on its page Theatre."
			+ " Compare the code there with this one and press “Let it in”."
		),
		_code, cancel,
	], 16)
	_column.add_child(_waiting)


# ------------------------------------------------------------------ in a theatre
func _build_inside() -> void:
	_facts = UiKit.paragraph("", 15)
	_facts.add_theme_constant_override("line_spacing", 6)
	var leave := UiKit.button("Leave the theatre", "unplug", app.leave_theatre)
	leave.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	_inside = UiKit.column([
		UiKit.label("In the theatre", 24, UiTheme.FG, UiTheme.FONT_BOLD), _facts,
		UiKit.paragraph(
			"When the show starts, it appears by itself, whatever is open here."
			+ (" To come back to these pages from the waiting screen, hold the menu button of the left controller."
			if app.in_headset() else " To come back to these pages from the waiting screen, hold Esc.")
		), leave,
	], 16)
	_column.add_child(_inside)


func _show_facts() -> void:
	if not app.theatre.is_on():
		return
	var theatre := app.theatre
	var films := theatre.cache.summary()
	var lines: PackedStringArray = [
		"%s" % theatre.state_words(),
		"Theatre: %s" % app.cfg.http_base_url().trim_prefix("http://"),
		"Films here: %d, %s" % [int(films["entries"]), String.humanize_size(int(films["bytes_used"]))],
	]
	var active: Dictionary = films.get("active", {})
	if int(active.get("total", 0)) > 0:
		lines.append("Fetching a film: %d %%" % int(100.0 * float(active["bytes"]) / float(active["total"])))
	if not theatre.client.is_online() and not theatre.client.last_error.is_empty():
		lines.append("Last problem: %s" % theatre.client.last_error)
	_facts.text = "\n".join(lines)
