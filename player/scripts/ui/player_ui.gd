class_name PlayerUi
extends Control
## The player's own pages: the films of this device, the theatre, the settings - and the controls over a
## playing film. The same in a window and in a headset, where they float on a panel (UiPanel).

const TOAST_S := 6.0
const TABS := [["films", "Films", "film"], ["theatre", "Theatre", "theater"], ["settings", "Settings", "settings"]]

var app: PlayerApp
var home := PanelContainer.new()
var bar := FilmBar.new()
var sheet := LayoutSheet.new()
var _pages := {}
var _tabs := {}
var _page := ""
var _state: Label
var _state_dot: Panel
var _toast: PanelContainer
var _toast_text: Label
var _toast_until := 0.0
var _shade := ColorRect.new()
var _dialog: Control = null


func setup(player: PlayerApp) -> void:
	app = player
	name = "PlayerUi"
	theme = UiTheme.make()
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	UiKit.fill(self)
	_build_home()
	bar.setup(player)
	add_child(bar)
	_shade.color = Color(0, 0, 0, 0.0)
	_shade.visible = false
	_shade.gui_input.connect(_on_shade)
	add_child(UiKit.fill(_shade))
	sheet.visible = false
	sheet.chosen.connect(app.session.set_layout)
	sheet.guess_wanted.connect(app.session.guess_layout)
	sheet.closed.connect(hide_sheets)
	add_child(sheet)
	_build_toast()
	app.session.changed.connect(_on_session)
	app.session.failed.connect(func(message: String) -> void: say(message, true))
	resized.connect(_arrange)
	show_page("films")
	_arrange()


func _build_home() -> void:
	home.add_theme_stylebox_override("panel", UiTheme.box(UiTheme.CANVAS, 20 if app.in_headset() else 0))
	var column := UiKit.column([_header()], 0)
	var pages := MarginContainer.new()
	for side: String in ["left", "right"]:
		pages.add_theme_constant_override("margin_" + side, 32)
	pages.add_theme_constant_override("margin_top", 22)
	pages.add_theme_constant_override("margin_bottom", 24)
	pages.size_flags_vertical = Control.SIZE_EXPAND_FILL
	var films := FilmsPage.new()
	var theatre := TheatrePage.new()
	var settings := SettingsPage.new()
	_pages = {"films": films, "theatre": theatre, "settings": settings}
	for page: Control in _pages.values():
		pages.add_child(page)
	column.add_child(pages)
	home.add_child(column)
	add_child(UiKit.fill(home))
	films.setup(app)
	theatre.setup(app)
	settings.setup(app)


func _header() -> Control:
	var tabs := UiKit.row([], 4)
	for entry: Array in TABS:
		var tab := UiKit.button(entry[1], entry[2], show_page.bind(entry[0]), "Tab")
		tab.toggle_mode = true
		_tabs[entry[0]] = tab
		tabs.add_child(tab)
	_state = UiKit.label("", 14, UiTheme.FG_MUTED)
	_state_dot = Panel.new()
	_state_dot.custom_minimum_size = Vector2(9, 9)
	_state_dot.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	var mark := UiKit.label("5Dx", 20, UiTheme.ACCENT, UiTheme.FONT_BOLD)
	var words := UiKit.label("Player", 20, UiTheme.FG, UiTheme.FONT_BOLD)
	var row := UiKit.row([UiKit.row([mark, words], 6), UiKit.space(18, 1), tabs, UiKit.space(), _state_dot, _state], 10)
	if app.in_headset():
		row.add_child(UiKit.button("", "x", app.hide_menu, "Ghost", "Close"))
	var line := StyleBoxFlat.new()
	line.bg_color = UiTheme.SUBTLE
	line.border_color = UiTheme.BORDER_MUTED
	line.border_width_bottom = 1
	if app.in_headset():
		line.corner_radius_top_left = 20
		line.corner_radius_top_right = 20
	return UiKit.panel(row, line, 32, 11)


func show_page(page: String) -> void:
	_page = page
	for key: String in _pages:
		(_pages[key] as Control).visible = key == page
		(_tabs[key] as Button).set_pressed_no_signal(key == page)
	if (_pages[page] as Control).has_method("shown"):
		_pages[page].call("shown")


func page() -> String:
	return _page


## Every frame. home_on: the pages are wanted; bar_on: the controls over the film.
func refresh(home_on: bool, bar_on: bool) -> void:
	home.visible = home_on
	bar.visible = bar_on
	if not bar_on and sheet.visible:
		hide_sheets()
	if bar_on:
		bar.refresh()
	if home_on:
		_state.text = app.theatre.state_words()
		var colour := UiTheme.FG_SUBTLE
		if app.theatre.is_on():
			colour = UiTheme.SUCCESS if app.theatre.client.is_online() else UiTheme.ATTENTION
		_state_dot.add_theme_stylebox_override("panel", UiTheme.box(colour, 5))
	if _toast.visible and ClockSync.local_now() > _toast_until:
		_toast.visible = false


## The place of things that float over the film.
func _arrange() -> void:
	var width := minf(size.x - 48.0, 1080.0)
	bar.reset_size()
	bar.size.x = width
	bar.position = Vector2((size.x - width) / 2.0, size.y - bar.get_combined_minimum_size().y - 24.0)
	sheet.reset_size()
	var wanted := sheet.get_combined_minimum_size()
	sheet.position = Vector2(
		clampf(bar.position.x + width - wanted.x, 16.0, maxf(size.x - wanted.x - 16.0, 16.0)),
		maxf(bar.position.y - wanted.y - 12.0, 12.0)
	)
	_place_toast()


# ------------------------------------------------------------------ the layout chooser
func toggle_layout_sheet() -> void:
	if sheet.visible:
		hide_sheets()
	elif app.session.film != null:
		sheet.show_film(app.session.film)
		_open(sheet)
		_arrange()


func hide_sheets() -> void:
	sheet.visible = false
	_shade.visible = false
	if _dialog != null:
		_dialog.queue_free()
		_dialog = null


## True while something waits for the viewer: the controls must not vanish under his hands.
func is_asking() -> bool:
	return sheet.visible or _dialog != null or bar.is_held()


func _open(what: Control) -> void:
	_shade.color.a = 0.0 if what == sheet else 0.55
	_shade.visible = true
	what.visible = true


func _on_shade(event: InputEvent) -> void:
	var button := event as InputEventMouseButton
	if button != null and button.pressed:
		hide_sheets()


func _on_session() -> void:
	if app.session.film != null and sheet.visible:
		sheet.show_film(app.session.film)
	_arrange.call_deferred()


# ------------------------------------------------------------------ what can be done with a film of the list
func show_film_menu(film: Film) -> void:
	hide_sheets()
	var own := app.library.is_own(film)
	var title := UiKit.label(film.title, 20, UiTheme.FG, UiTheme.FONT_BOLD)
	title.clip_text = true
	title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var head := UiKit.row([title, UiKit.button("", "x", hide_sheets, "Ghost", "Close")])
	var facts := UiKit.label("%s · %s" % [film.layout_words(), film.facts()], 14, UiTheme.FG_MUTED)
	var at_start := app.settings.text("start_film") == film.path
	var remove := func() -> void:
		hide_sheets()
		app.library.remove(film)
	var play_from := func(from_s: float) -> void:
		hide_sheets()
		app.open_film(film, from_s)
	var keep := func() -> void:
		app.settings.put("start_film", "" if at_start else film.path)
		hide_sheets()
		say("The player starts with its list again." if at_start else "“%s” plays when the player starts." % film.title)
	var going_on := FilmSession.resume_position(film)
	var actions: Array = []
	if going_on > 0.0:
		actions.append(UiKit.button("Go on at %s" % Film.clock(going_on), "play", play_from.bind(going_on), "Primary"))
	actions.append(UiKit.button("Play from the start", "play" if going_on <= 0.0 else "skip-back", play_from.bind(0.0),
		"" if going_on > 0.0 else "Primary"))
	actions.append(UiKit.button(
		"Do not play it when the player starts" if at_start else "Play it when the player starts", "clock", keep))
	actions.append(UiKit.button("Delete the film from this device" if own else "Take it out of the list", "trash-2",
		remove, "Danger" if own else ""))
	for button: Button in actions:
		button.alignment = HORIZONTAL_ALIGNMENT_LEFT
	var where := UiKit.paragraph(film.path, 13, UiTheme.FG_SUBTLE)
	where.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY
	ask(UiKit.column([head, facts, UiKit.column(actions, 8), where], 14), 460)


## Shows a small dialog in the middle.
func ask(content: Control, width: float) -> void:
	hide_sheets()
	var box := UiKit.panel(content, UiTheme.box(UiTheme.CANVAS, 16, UiTheme.BORDER), 24, 20)
	box.custom_minimum_size.x = width
	var middle := CenterContainer.new()
	middle.mouse_filter = Control.MOUSE_FILTER_IGNORE
	middle.add_child(box)
	_dialog = UiKit.fill(middle)
	add_child(_dialog)
	_open(_dialog)


# ------------------------------------------------------------------ short messages
func _build_toast() -> void:
	_toast_text = UiKit.paragraph("", 15, UiTheme.FG)
	_toast = UiKit.panel(_toast_text, UiTheme.box(UiTheme.RAISED, 10, UiTheme.BORDER), 18, 11)
	_toast.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_toast.visible = false
	add_child(_toast)


func say(message: String, trouble: bool = false) -> void:
	_toast_text.text = message
	var edge := UiTheme.DANGER if trouble else UiTheme.BORDER
	_toast.add_theme_stylebox_override("panel", UiTheme.box(UiTheme.RAISED, 10, edge))
	_toast_until = ClockSync.local_now() + TOAST_S * (1.8 if trouble else 1.0)
	_toast.visible = true
	_place_toast.call_deferred()


func is_saying() -> bool:
	return _toast.visible


func _place_toast() -> void:
	var width := minf(size.x - 64.0, 640.0)
	_toast.reset_size()
	_toast.size = Vector2(width, 0)
	_toast.position = Vector2((size.x - width) / 2.0, 84.0)
