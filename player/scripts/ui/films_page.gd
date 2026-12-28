class_name FilmsPage
extends VBoxContainer
## The films of this device.

var app: PlayerApp
var _heading: Label
var _grid := HFlowContainer.new()
var _empty: Control
var _empty_text: Label
var _scroll := ScrollContainer.new()
var _notice: PanelContainer
var _cards := {}  # path -> FilmCard
var _folders_button: Button
var _card_width := FilmCard.NARROWEST


func setup(player: PlayerApp) -> void:
	app = player
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_theme_constant_override("separation", 16)
	_heading = UiKit.label("Films", 24, UiTheme.FG, UiTheme.FONT_BOLD)
	var tools := UiKit.row([_heading, UiKit.space()])
	if app.in_headset():
		tools.add_child(UiKit.button("Look again", "refresh-cw", app.library.scan, "", "Look through the folders again"))
	else:
		_folders_button = UiKit.button("Add a folder…", "folder-plus", app.ask_for_folder, "", "Show all films of a folder")
		tools.add_child(_folders_button)
		tools.add_child(UiKit.button("Open a film…", "folder-open", app.ask_for_film, "Primary", "Ctrl+O"))
	add_child(tools)
	_notice = _permission_notice()
	add_child(_notice)
	_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_grid.add_theme_constant_override("h_separation", 16)
	_grid.add_theme_constant_override("v_separation", 16)
	_scroll.add_child(_grid)
	add_child(_scroll)
	_empty = _empty_page()
	add_child(_empty)
	app.library.changed.connect(refresh)
	_scroll.resized.connect(_share_width)
	refresh()


## As many cards beside each other as there is room for; together they fill the page.
func _share_width() -> void:
	var gap := 16.0
	var room := _scroll.size.x - 12.0  # the scroll bar
	var columns := maxi(int((room + gap) / (FilmCard.NARROWEST + gap)), 1)
	_card_width = floorf((room - gap * (columns - 1)) / columns)
	for card: FilmCard in _cards.values():
		card.set_width(_card_width)


## Shows the list as it is now; the cards that stay are kept.
func refresh() -> void:
	var films := app.library.shown()
	var there := {}
	var place := 0
	for film in films:
		var card: FilmCard = _cards.get(film.path)
		if card == null or card.film != film:
			if card != null:
				card.queue_free()
			card = FilmCard.new(film)
			card.chosen.connect(app.open_film)
			card.menu_wanted.connect(app.ui.show_film_menu)
			card.set_width(_card_width)
			_cards[film.path] = card
			_grid.add_child(card)
		card.refresh()
		_grid.move_child(card, place)
		place += 1
		there[film.path] = true
	for path: String in _cards.keys():
		if not there.has(path):
			(_cards[path] as FilmCard).queue_free()
			_cards.erase(path)
	_empty.visible = films.is_empty()
	_scroll.visible = not films.is_empty()
	_notice.visible = app.wants_film_permission()
	_heading.text = "Films" if films.is_empty() else "Films  ·  %d" % films.size()


func _empty_page() -> Control:
	var words := "Drop a film here, or open one." if not app.in_headset() else "No films on this headset yet."
	var how := (
		"Any film: flat, 180° or 360°, in 2D or 3D. Films you open stay in this list."
		if not app.in_headset()
		else (
			"Connect the headset to a computer with its cable, allow access in the headset, and copy films into its folder "
			+ "Movies or Download. Then press “Look again”."
		)
	)
	_empty_text = UiKit.paragraph(how)
	_empty_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_empty_text.custom_minimum_size.x = 460
	_empty_text.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	var picture := UiKit.picture("film", 64, UiTheme.BORDER)
	var title := UiKit.label(words, 20, UiTheme.FG, UiTheme.FONT_MEDIUM)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var column := UiKit.column([picture, title, _empty_text], 14)
	column.alignment = BoxContainer.ALIGNMENT_CENTER
	if not app.in_headset():
		var open := UiKit.button("Open a film…", "folder-open", app.ask_for_film, "Primary")
		open.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		column.add_child(UiKit.space(1, 4))
		column.add_child(open)
	var box := UiTheme.box(Color(UiTheme.SUBTLE, 0.55), 16, UiTheme.BORDER_MUTED)
	var out := UiKit.panel(column, box)
	out.size_flags_vertical = Control.SIZE_EXPAND_FILL
	return out


## A headset: the films in Movies and Download can only be seen with the viewer's leave.
func _permission_notice() -> PanelContainer:
	var words := UiKit.paragraph("The player may not see the films in Movies and Download yet.", 15, UiTheme.FG)
	var allow := UiKit.button("Allow", "eye", app.ask_film_permission, "Primary")
	return UiKit.panel(
		UiKit.row([UiKit.picture("info", 22, UiTheme.ATTENTION), words, allow], 14),
		UiTheme.box(Color(UiTheme.ATTENTION, 0.1), 10, Color(UiTheme.ATTENTION, 0.4)), 16, 10
	)
