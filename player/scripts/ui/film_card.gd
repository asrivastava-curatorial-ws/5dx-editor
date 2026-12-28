class_name FilmCard
extends Button
## A film in the list: a still, how it is shown, how long it is, and a button for what else can be done.

signal chosen(film: Film)
signal menu_wanted(film: Film)

const NARROWEST := 256.0
const BELOW := 62.0  # the title and the facts under the still

var film: Film
var _picture := TextureRect.new()
var _empty: TextureRect
var _badge := Label.new()
var _title := Label.new()
var _facts := Label.new()
var _over: Control
var _frame := PanelContainer.new()
var _more: Button


func _init(of: Film) -> void:
	film = of
	focus_mode = Control.FOCUS_NONE
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	var plain := UiTheme.box(UiTheme.SUBTLE, 12, UiTheme.BORDER_MUTED)
	var lit := UiTheme.box(UiTheme.OVERLAY, 12, Color(UiTheme.ACCENT, 0.55))
	for state: String in ["normal", "disabled"]:
		add_theme_stylebox_override(state, plain)
	for state: String in ["hover", "pressed", "hover_pressed"]:
		add_theme_stylebox_override(state, lit)
	pressed.connect(func() -> void: chosen.emit(film))
	_build()
	set_width(NARROWEST)
	refresh()


## Cards share the width of the page: everything in one keeps its place.
func set_width(width: float) -> void:
	var still := floorf(width * 9.0 / 16.0)
	custom_minimum_size = Vector2(width, still + BELOW)
	_frame.size = Vector2(width - 2, still)
	_empty.position = Vector2(width / 2 - 20, still / 2 - 20)
	_over.position = Vector2(width / 2 - 26, still / 2 - 26)
	_badge.position = Vector2(9, still - 32)
	_title.position = Vector2(14, still + 9)
	_facts.position = Vector2(14, still + 33)
	for text: Label in [_title, _facts]:
		text.size = Vector2(width - 62, 24)
	_more.position = Vector2(width - 50, still + 11)


func _build() -> void:
	var dark := UiTheme.box(UiTheme.INSET, 11)
	dark.corner_radius_bottom_left = 0
	dark.corner_radius_bottom_right = 0
	_frame.add_theme_stylebox_override("panel", dark)
	_frame.clip_children = CanvasItem.CLIP_CHILDREN_AND_DRAW
	_frame.position = Vector2(1, 1)
	_frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_frame)
	_picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_frame.add_child(_picture)
	_empty = UiKit.picture("film", 40, UiTheme.BORDER)
	add_child(_empty)
	_badge.add_theme_stylebox_override("normal", UiTheme.box(Color(UiTheme.INSET, 0.82), 6, Color.TRANSPARENT, 8, 3))
	_badge.add_theme_font_size_override("font_size", 13)
	_badge.add_theme_font_override("font", UiTheme.FONT_MEDIUM)
	_badge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_badge)
	_title.add_theme_font_override("font", UiTheme.FONT_MEDIUM)
	_title.add_theme_font_size_override("font_size", 16)
	_facts.add_theme_font_size_override("font_size", 13)
	_facts.add_theme_color_override("font_color", UiTheme.FG_MUTED)
	for text: Label in [_title, _facts]:
		text.clip_text = true
		text.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		text.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(text)
	_more = UiKit.button("", "ellipsis", func() -> void: menu_wanted.emit(film), "Ghost", "What else can be done with it")
	_more.size = Vector2(42, 40)
	add_child(_more)
	_over = UiKit.picture("circle-play", 52, UiTheme.FG)
	_over.visible = false
	add_child(_over)
	mouse_entered.connect(func() -> void: _over.visible = true)
	mouse_exited.connect(func() -> void: _over.visible = false)


## Shows what is known about the film now.
func refresh() -> void:
	_title.text = film.title
	tooltip_text = film.path
	_badge.text = film.layout_words()
	_badge.visible = film.looked_at and bool(film.info.get("ok", false))
	if not film.looked_at:
		_facts.text = "looking at it ..."
	elif bool(film.info.get("ok", false)):
		_facts.text = film.facts()
	else:
		_facts.text = "this cannot be played"
		tooltip_text += "\n" + str(film.info.get("error", ""))
	if not film.still.is_empty() and _picture.texture == null and FileAccess.file_exists(film.still):
		var image := Image.load_from_file(film.still)
		if image != null and not image.is_empty():
			_picture.texture = ImageTexture.create_from_image(image)
	_empty.visible = _picture.texture == null
