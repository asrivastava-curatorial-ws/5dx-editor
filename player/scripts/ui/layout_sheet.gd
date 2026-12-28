class_name LayoutSheet
extends PanelContainer
## "How is this film stored?" - the nine layouts as pictures to choose from, both eyes swapped or not,
## and the player's own guess again. The film changes at once behind it.

signal chosen(projection: String, stereo: String, swap_eyes: bool)
signal guess_wanted
signal closed

var _tiles := {}
var _swap: CheckButton
var _swap_words: Label
var _why: Label


## One layout as a small picture: the frame of the film, what is in it, and how it is divided.
class LayoutPicture:
	extends Control
	var projection := "flat"
	var stereo := "mono"
	var lit := false

	func _init(new_projection: String, new_stereo: String) -> void:
		projection = new_projection
		stereo = new_stereo
		custom_minimum_size = Vector2(92, 54)
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		var colour := UiTheme.ACCENT if lit else UiTheme.FG_MUTED
		var frame := Rect2(1, 1, size.x - 2, size.y - 2)
		draw_rect(frame, Color(colour, 0.1))
		if stereo == "sbs":
			_scene(Rect2(1, 1, frame.size.x / 2, frame.size.y), colour)
			_scene(Rect2(1 + frame.size.x / 2, 1, frame.size.x / 2, frame.size.y), colour)
		elif stereo == "ou":
			_scene(Rect2(1, 1, frame.size.x, frame.size.y / 2), colour)
			_scene(Rect2(1, 1 + frame.size.y / 2, frame.size.x, frame.size.y / 2), colour)
		else:
			_scene(frame, colour)
		draw_rect(frame, Color(colour, 0.9), false, 1.5)

	func _scene(at: Rect2, colour: Color) -> void:
		var line := Color(colour, 0.55)
		var middle := at.get_center()
		if projection == "flat":  # hills and a sun
			var base := at.end.y - at.size.y * 0.12
			var top := at.position.y + at.size.y * 0.42
			var points := PackedVector2Array([
				Vector2(at.position.x + at.size.x * 0.1, base), Vector2(at.position.x + at.size.x * 0.38, top),
				Vector2(at.position.x + at.size.x * 0.55, base - at.size.y * 0.22),
				Vector2(at.position.x + at.size.x * 0.68, top + at.size.y * 0.1), Vector2(at.end.x - at.size.x * 0.1, base),
			])
			draw_polyline(points, line, 1.5, true)
			draw_circle(Vector2(at.end.x - at.size.x * 0.24, at.position.y + at.size.y * 0.26), at.size.y * 0.09, line)
		else:  # a globe's lines, a whole one or a half
			var across := 4 if projection == "360" else 2
			for i in range(1, across):
				var x := at.position.x + at.size.x * i / across
				draw_line(Vector2(x, at.position.y), Vector2(x, at.end.y), line, 1.0)
			for bend: float in [-0.3, 0.0, 0.3]:
				var points := PackedVector2Array()
				for i in 13:
					var t := i / 12.0
					points.append(Vector2(
						at.position.x + at.size.x * t,
						middle.y + bend * at.size.y * (0.55 + 0.45 * absf(cos(t * PI * across / 2.0)))
					))
				draw_polyline(points, line, 1.0, true)
		draw_rect(at, Color(colour, 0.45), false, 1.0)


func _init() -> void:
	add_theme_stylebox_override("panel", UiTheme.box(Color(UiTheme.CANVAS, 0.97), 14, UiTheme.BORDER, 24, 20))
	var grid := GridContainer.new()
	grid.columns = 4
	grid.add_theme_constant_override("h_separation", 12)
	grid.add_theme_constant_override("v_separation", 12)
	grid.add_child(UiKit.space(1, 1))
	for stereo: String in VideoFormat.STEREO_MODES:
		var head := UiKit.label(VideoFormat.STEREO_WORDS[stereo], 14, UiTheme.FG_MUTED)
		head.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		grid.add_child(head)
	for projection: String in VideoFormat.PROJECTIONS:
		var heading := UiKit.label(VideoFormat.PROJECTION_WORDS[projection], 16, UiTheme.FG, UiTheme.FONT_MEDIUM)
		heading.custom_minimum_size.x = 54
		heading.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		heading.size_flags_vertical = Control.SIZE_FILL
		grid.add_child(heading)
		for stereo: String in VideoFormat.STEREO_MODES:
			grid.add_child(_tile(projection, stereo))
	_swap = UiKit.switch(false, func(_on: bool) -> void: _choose_again())
	_swap_words = UiKit.label("Swap left and right eye", 15)
	_why = UiKit.label("", 14, UiTheme.FG_MUTED)
	var head_row := UiKit.row([
		UiKit.label("How is this film stored?", 20, UiTheme.FG, UiTheme.FONT_BOLD), UiKit.space(),
		UiKit.button("", "x", func() -> void: closed.emit(), "Ghost", "Close"),
	])
	var foot := UiKit.row([_swap, _swap_words, UiKit.space(), _why, UiKit.button("Guess again", "search", func() -> void:
		guess_wanted.emit(), "Ghost", "Let the player guess again")])
	add_child(UiKit.column([head_row, grid, foot], 16))


func _tile(projection: String, stereo: String) -> Button:
	var tile := UiKit.button("", "", func() -> void: chosen.emit(projection, stereo, _swap.button_pressed), "Tile")
	tile.toggle_mode = true
	tile.custom_minimum_size = Vector2(122, 78)
	tile.tooltip_text = VideoFormat.words(projection, stereo)
	var drawing := LayoutPicture.new(projection, stereo)
	drawing.position = Vector2(15, 12)
	drawing.size = drawing.custom_minimum_size
	tile.add_child(drawing)
	_tiles["%s/%s" % [projection, stereo]] = [tile, drawing]
	return tile


func show_film(film: Film) -> void:
	for key: String in _tiles:
		var is_it := key == "%s/%s" % [film.projection, film.stereo]
		var pair: Array = _tiles[key]
		(pair[0] as Button).set_pressed_no_signal(is_it)
		(pair[1] as LayoutPicture).lit = is_it
		(pair[1] as LayoutPicture).queue_redraw()
	_swap.set_pressed_no_signal(film.swap_eyes)
	_swap.disabled = film.stereo == "mono"
	_swap_words.modulate.a = 0.45 if _swap.disabled else 1.0
	_why.text = "your choice" if film.chosen else "a guess, %s" % film.guessed_by


func _choose_again() -> void:
	for key: String in _tiles:
		if ((_tiles[key] as Array)[0] as Button).button_pressed:
			var parts := key.split("/")
			chosen.emit(parts[0], parts[1], _swap.button_pressed)
			return
