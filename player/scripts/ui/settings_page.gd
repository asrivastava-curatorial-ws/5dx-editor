class_name SettingsPage
extends ScrollContainer
## The settings that make sense on this device.

const SIZES := [[0, "Automatic"], [2048, "2048 wide"], [4096, "4096 wide"], [5760, "5760 wide"], [8192, "8192 wide"]]

var app: PlayerApp
var _column: VBoxContainer
var _folders: VBoxContainer
var _start: Label
var _start_clear: Button
var _only_watch: Control
var _hidden: Button


func setup(player: PlayerApp) -> void:
	app = player
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_column = UiKit.column([], 4)
	_column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	add_child(UiKit.limited(_column, 880.0))
	_playing()
	if app.in_headset():
		_headset()
	else:
		_screen()
	_list()
	_about()


## Called when the page comes up: what may have changed meanwhile.
func shown() -> void:
	var start := app.settings.text("start_film")
	_start.text = "The list of films" if start.is_empty() else Film.title_of(start)
	_start_clear.visible = not start.is_empty()
	_only_watch.visible = not start.is_empty()
	for child in _folders.get_children():
		child.queue_free()
	for folder in app.library.folders:
		var name := UiKit.label(folder, 14, UiTheme.FG_MUTED, UiTheme.MONO)
		name.clip_text = true
		name.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var row := UiKit.row([UiKit.picture("folder-open", 18, UiTheme.FG_SUBTLE), name])
		if folder in app.library.added_folders:
			var drop := func() -> void:
				app.library.drop_folder(folder)
				shown()
			row.add_child(UiKit.button("", "x", drop, "Ghost", "Do not look here any more"))
		_folders.add_child(row)
	_hidden.visible = app.library.hidden_count() > 0
	_hidden.text = "Show %d films again" % app.library.hidden_count()


func _title(text: String) -> void:
	if _column.get_child_count() > 0:
		_column.add_child(UiKit.space(1, 14))
	_column.add_child(UiKit.label(text, 20, UiTheme.FG, UiTheme.FONT_BOLD))


func _switch(title: String, meaning: String, key: String) -> void:
	var changed := func(on: bool) -> void: app.settings.put(key, on)
	_column.add_child(UiKit.setting(title, meaning, UiKit.switch(app.settings.on(key), changed)))


func _playing() -> void:
	_title("Playing")
	_column.add_child(UiKit.setting("Again and again", "A film starts over at its end.", UiKit.switch(
		app.settings.on("loop"), app.set_loop)))
	_switch("Go on where I stopped", "A film that was left in the middle goes on there.", "resume")
	_start = UiKit.label("", 15, UiTheme.FG_MUTED)
	var forget := func() -> void:
		app.settings.put("start_film", "")
		shown()
	_start_clear = UiKit.button("", "x", forget, "Ghost", "Start with the list of films")
	_column.add_child(UiKit.setting(
		"When the player starts, it shows",
		"Choose a film with the three dots on its card: it then plays by itself, again and again. For a kiosk.",
		UiKit.row([_start, _start_clear], 6)
	))
	var way_out := "the menu button of a controller" if app.in_headset() else "Esc"
	_only_watch = UiKit.setting(
		"Visitors can only watch",
		"From the next start on, that film cannot be paused, left or changed. To come back to these pages, hold "
		+ way_out + " for five seconds.",
		UiKit.switch(app.settings.on("only_watch"), func(on: bool) -> void: app.settings.put("only_watch", on)))
	_column.add_child(_only_watch)


func _headset() -> void:
	_title("In the headset")
	_switch("Pause when the headset is taken off", "", "pause_when_removed")
	var width := _metres("flat_screen_width_m", 1.0, 12.0)
	var distance := _metres("flat_screen_distance_m", 1.0, 10.0)
	_column.add_child(UiKit.setting("Width of the screen", "For flat films.", width))
	_column.add_child(UiKit.setting("Distance of the screen", "For flat films.", distance))


func _metres(key: String, from: float, to: float) -> Control:
	var value := UiKit.label("%.1f m" % app.settings.number(key), 15, UiTheme.FG, UiTheme.MONO)
	value.custom_minimum_size.x = 64
	var changed := func(metres: float) -> void:
		value.text = "%.1f m" % metres
		app.settings.put(key, metres)
		app.apply_settings()
	return UiKit.row([UiKit.slider(from, to, 0.1, app.settings.number(key), 260, changed), value], 14)


func _screen() -> void:
	_title("On this computer")
	_switch("Films in full screen", "F11 or a double click changes it at any time.", "fullscreen_films")
	var headset := UiKit.button("Start in the headset", "rectangle-goggles", app.restart_in_headset)
	_column.add_child(UiKit.setting(
		"A VR headset on this computer",
		"SteamVR, Meta Quest Link or Monado has to run already. The player starts again, in the headset.", headset
	))
	var sizes := OptionButton.new()
	for entry: Array in SIZES:
		sizes.add_item(entry[1])
		if int(entry[0]) == int(app.settings.number("max_picture_width")):
			sizes.select(sizes.item_count - 1)
	sizes.focus_mode = Control.FOCUS_NONE
	sizes.item_selected.connect(func(index: int) -> void:
		app.settings.put("max_picture_width", SIZES[index][0])
		app.apply_settings())
	_column.add_child(UiKit.setting(
		"Largest picture", "Automatic: as large as the film, smaller only if this computer cannot keep up.", sizes))
	_column.add_child(UiKit.setting(
		"The graphics card decodes", "Automatic uses it for large H.265, VP9 and AV1 films only.", _choice(
			"hardware_decoding", [["auto", "Automatic"], ["on", "Always"], ["off", "Never"]])))


func _choice(key: String, entries: Array) -> OptionButton:
	var out := OptionButton.new()
	for entry: Array in entries:
		out.add_item(entry[1])
		if entry[0] == app.settings.text(key):
			out.select(out.item_count - 1)
	out.focus_mode = Control.FOCUS_NONE
	out.item_selected.connect(func(index: int) -> void:
		app.settings.put(key, entries[index][0])
		app.apply_settings())
	return out


func _list() -> void:
	_title("Folders")
	_column.add_child(UiKit.paragraph("The list shows the films in these folders, and those you opened from elsewhere."))
	_folders = UiKit.column([], 4)
	_column.add_child(UiKit.padded(_folders, 0, 6))
	var show_all := func() -> void:
		app.library.show_hidden()
		shown()
	_hidden = UiKit.button("", "eye", show_all)
	_hidden.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	_column.add_child(_hidden)


func _about() -> void:
	_title("About")
	var lines := app.about_lines()
	for line in lines:
		var label := UiKit.paragraph(line, 14)
		_column.add_child(label)
