class_name FilmBar
extends PanelContainer
## The controls over a playing film.

const JUMP_S := 10.0

var app: PlayerApp
var _title: Label
var _play: Button
var _loop: Button
var _mute: Button
var _layout: Button
var _full: Button
var _place: HSlider
var _volume: HSlider
var _now: Label
var _length: Label
var _wait: Label
var _screen: Control
var _held := false  # the viewer holds the slider: it does not follow the film
var _was_playing := false


func setup(player: PlayerApp) -> void:
	app = player
	add_theme_stylebox_override("panel", UiTheme.box(Color(UiTheme.CANVAS, 0.93), 16, UiTheme.BORDER, 20, 14))
	mouse_filter = Control.MOUSE_FILTER_STOP
	_title = UiKit.label("", 17, UiTheme.FG, UiTheme.FONT_MEDIUM)
	_title.clip_text = true
	_title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_wait = UiKit.label("", 14, UiTheme.ATTENTION)
	_layout = UiKit.button("Flat", "proportions", app.ui.toggle_layout_sheet)
	_layout.tooltip_text = "How this film is stored: 180°, 360°, 3D … (F)"
	var back := UiKit.button("Films", "arrow-left", app.close_film, "Ghost", "Back to the list (Esc)")
	_now = UiKit.label("0:00", 15, UiTheme.FG, UiTheme.MONO)
	_length = UiKit.label("0:00", 15, UiTheme.FG_MUTED, UiTheme.MONO)
	_place = UiKit.slider(0.0, 1.0, 0.0, 0.0, 100, _on_place)
	_place.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_place.drag_started.connect(_on_hold)
	_place.drag_ended.connect(_on_release)
	_play = UiKit.button("", "play", app.session.toggle, "Primary", "Play, pause (space)")
	_play.custom_minimum_size = Vector2(64, 44)
	UiKit.set_icon(_play, "play", 22)
	_loop = UiKit.button("", "repeat", _on_loop, "Tab", "Again and again (L)")
	_loop.toggle_mode = true
	_mute = UiKit.button("", "volume-2", app.toggle_mute, "Ghost", "Sound off, on (M)")
	_volume = UiKit.slider(0.0, 1.0, 0.01, 1.0, 110, app.set_volume)
	var start := UiKit.button("", "skip-back", func() -> void: app.session.seek(0.0), "Ghost", "From the start (Home)")
	var earlier := UiKit.button("10", "rewind", func() -> void: app.session.seek_by(-JUMP_S), "Ghost")
	earlier.tooltip_text = "10 seconds back (left arrow)"
	var later := UiKit.button("10", "fast-forward", func() -> void: app.session.seek_by(JUMP_S), "Ghost")
	later.tooltip_text = "10 seconds on (right arrow)"
	var middle := UiKit.row([start, earlier, _play, later, _loop], 6)
	var left := UiKit.row([_mute, _volume], 6)
	var right := UiKit.row([_tools()], 6)
	for side: Control in [left, right]:
		side.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		side.size_flags_stretch_ratio = 1.0
	(right as HBoxContainer).alignment = BoxContainer.ALIGNMENT_END
	add_child(UiKit.column([
		UiKit.row([back, _title, _wait, _layout], 14),
		UiKit.row([_now, _place, _length], 14),
		UiKit.row([left, middle, right], 10),
	], 8))


## What is different in a headset and on a screen.
func _tools() -> Control:
	var out := UiKit.row([], 6)
	if app.in_headset():
		_screen = UiKit.row([
			UiKit.button("", "minus", func() -> void: app.resize_screen(0.85), "Ghost", "A smaller screen"),
			UiKit.button("", "plus", func() -> void: app.resize_screen(1.0 / 0.85), "Ghost", "A larger screen"),
		], 2)
		out.add_child(_screen)
	out.add_child(UiKit.button("", "locate-fixed", app.recentre, "Ghost", "Look straight ahead again (0)"))
	if not app.in_headset():
		_full = UiKit.button("", "maximize", app.toggle_fullscreen, "Ghost", "Full screen (F11)")
		out.add_child(_full)
	return out


## Every frame while it is shown.
func refresh() -> void:
	var session := app.session
	if session.film == null:
		return
	_title.text = session.film.title
	_layout.text = session.film.layout_words()
	var length := maxf(session.duration(), 0.01)
	if not is_equal_approx(_place.max_value, length):
		_place.max_value = length
		_length.text = Film.clock(length)
	if not _held:
		_place.set_value_no_signal(session.position())
	_now.text = Film.clock(_place.value)
	var ended := session.state == FilmSession.ENDED
	UiKit.set_icon(_play, "pause" if session.is_playing() else ("rotate-ccw" if ended else "play"), 22)
	_loop.set_pressed_no_signal(session.loop)
	var silent := session.muted or is_zero_approx(session.volume)
	UiKit.set_icon(_mute, "volume-x" if silent else ("volume-1" if session.volume < 0.5 else "volume-2"))
	_volume.set_value_no_signal(0.0 if session.muted else session.volume)
	_wait.text = "a moment ..." if session.is_waiting() else ""
	if session.state == FilmSession.OPENING:
		_wait.text = "opening ..."
	if _full != null:
		UiKit.set_icon(_full, "minimize" if app.is_fullscreen() else "maximize")
	if _screen != null:
		_screen.visible = session.film.projection == "flat"


func is_held() -> bool:
	return _held


func _on_loop() -> void:
	app.set_loop(_loop.button_pressed)


func _on_hold() -> void:
	_held = true
	_was_playing = app.session.is_playing()
	app.session.pause()


func _on_release(_moved: bool) -> void:
	_held = false
	app.session.seek(_place.value)
	if _was_playing:
		app.session.play()


## A click beside the knob goes there at once; while the knob is held, the film waits.
func _on_place(value: float) -> void:
	if not _held:
		app.session.seek(value)
