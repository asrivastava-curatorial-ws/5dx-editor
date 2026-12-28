class_name UiTheme
extends RefCounted
## The look of the player's own pages: 5Dx Editor's graphite surfaces, its one accent colour, Inter for
## words and JetBrains Mono for times and numbers (both under the SIL Open Font License, fonts/).

const INSET := Color("0b0d12")
const CANVAS := Color("11141a")
const SUBTLE := Color("191d25")
const OVERLAY := Color("21262f")
const RAISED := Color("272d38")
const HOVER := Color("303846")
const BORDER := Color("353d4b")
const BORDER_MUTED := Color("242a35")
const FG := Color("eceff4")
const FG_MUTED := Color("a4adbc")
const FG_SUBTLE := Color("717b8c")
const ACCENT := Color("45d0e4")
const ACCENT_FILL := Color("22b8ce")
const ON_ACCENT := Color("041418")
const SUCCESS := Color("4fce8a")
const ATTENTION := Color("f7b04a")
const DANGER := Color("ff6b6f")
const DANGER_FILL := Color("d9363e")

const FONT := preload("res://fonts/Inter-Regular.ttf")
const FONT_MEDIUM := preload("res://fonts/Inter-Medium.ttf")
const FONT_BOLD := preload("res://fonts/Inter-SemiBold.ttf")
const MONO := preload("res://fonts/JetBrainsMono-Regular.ttf")
const MONO_MEDIUM := preload("res://fonts/JetBrainsMono-Medium.ttf")
const BASE_SIZE := 16

static var _theme: Theme = null


static func make() -> Theme:
	if _theme != null:
		return _theme
	var t := Theme.new()
	t.default_font = FONT
	t.default_font_size = BASE_SIZE
	t.set_color("font_color", "Label", FG)
	_buttons(t)
	_fields(t)
	_sliders(t)
	t.set_stylebox("panel", "PanelContainer", box(SUBTLE, 12, BORDER_MUTED, 0, 0))
	t.set_stylebox("panel", "TooltipPanel", box(RAISED, 6, BORDER, 10, 6))
	t.set_color("font_color", "TooltipLabel", FG)
	t.set_constant("separation", "HBoxContainer", 10)
	t.set_constant("separation", "VBoxContainer", 10)
	_theme = t
	return t


static func box(
	fill: Color, radius: int = 8, border: Color = Color.TRANSPARENT, pad_x: float = 0.0, pad_y: float = 0.0
) -> StyleBoxFlat:
	var out := StyleBoxFlat.new()
	out.bg_color = fill
	out.set_corner_radius_all(radius)
	out.anti_aliasing_size = 0.8
	if border.a > 0.0:
		out.border_color = border
		out.set_border_width_all(1)
	out.content_margin_left = pad_x
	out.content_margin_right = pad_x
	out.content_margin_top = pad_y
	out.content_margin_bottom = pad_y
	return out


static func _buttons(t: Theme) -> void:
	_button(t, "Button", RAISED, HOVER, BORDER, FG, FG)
	_button(t, "Primary", ACCENT_FILL, ACCENT, Color.TRANSPARENT, ON_ACCENT, ON_ACCENT, FONT_BOLD)
	_button(t, "Danger", DANGER_FILL, DANGER, Color.TRANSPARENT, Color.WHITE, Color.WHITE, FONT_BOLD)
	_button(t, "Ghost", Color(RAISED, 0.0), RAISED, Color.TRANSPARENT, FG_MUTED, FG)
	_button(t, "Tab", Color(RAISED, 0.0), Color(RAISED, 0.6), Color.TRANSPARENT, FG_MUTED, FG)
	_button(t, "Tile", SUBTLE, OVERLAY, BORDER_MUTED, FG, FG)
	for kind: String in ["Tab", "Tile"]:  # the one that is chosen
		t.set_stylebox("pressed", kind, box(Color(ACCENT_FILL, 0.16), 8, Color(ACCENT, 0.7), 14, 9))
		t.set_stylebox("hover_pressed", kind, box(Color(ACCENT_FILL, 0.24), 8, ACCENT, 14, 9))
		t.set_color("font_pressed_color", kind, ACCENT)
		t.set_color("font_hover_pressed_color", kind, ACCENT)
	t.set_stylebox("pressed", "Tab", box(RAISED, 8, Color.TRANSPARENT, 14, 9))
	t.set_stylebox("hover_pressed", "Tab", box(HOVER, 8, Color.TRANSPARENT, 14, 9))
	t.set_color("font_pressed_color", "Tab", FG)
	t.set_color("font_hover_pressed_color", "Tab", FG)


static func _button(
	t: Theme, kind: String, fill: Color, hover: Color, border: Color, text: Color, text_hover: Color,
	font: Font = FONT_MEDIUM
) -> void:
	if kind != "Button":
		t.set_type_variation(kind, "Button")
	t.set_stylebox("normal", kind, box(fill, 8, border, 14, 9))
	t.set_stylebox("hover", kind, box(hover, 8, border, 14, 9))
	t.set_stylebox("pressed", kind, box(hover.darkened(0.12), 8, border, 14, 9))
	t.set_stylebox("disabled", kind, box(Color(fill, fill.a * 0.4), 8, Color(border, border.a * 0.4), 14, 9))
	t.set_stylebox("focus", kind, box(Color.TRANSPARENT, 8, Color(ACCENT, 0.9), 0, 0))
	for state: String in ["font_color", "font_focus_color", "icon_normal_color", "icon_focus_color"]:
		t.set_color(state, kind, text)
	for state: String in ["font_hover_color", "font_pressed_color", "font_hover_pressed_color", "icon_hover_color",
			"icon_pressed_color", "icon_hover_pressed_color"]:
		t.set_color(state, kind, text_hover)
	t.set_color("font_disabled_color", kind, Color(text, 0.4))
	t.set_color("icon_disabled_color", kind, Color(text, 0.4))
	t.set_constant("h_separation", kind, 9)
	t.set_font("font", kind, font)


static func _fields(t: Theme) -> void:
	t.set_stylebox("normal", "LineEdit", box(INSET, 8, BORDER, 12, 9))
	t.set_stylebox("focus", "LineEdit", box(Color.TRANSPARENT, 8, ACCENT, 12, 9))
	t.set_stylebox("read_only", "LineEdit", box(SUBTLE, 8, BORDER_MUTED, 12, 9))
	t.set_color("font_color", "LineEdit", FG)
	t.set_color("font_placeholder_color", "LineEdit", FG_SUBTLE)
	t.set_color("caret_color", "LineEdit", ACCENT)
	t.set_color("selection_color", "LineEdit", Color(ACCENT_FILL, 0.4))
	t.set_font("font", "LineEdit", MONO)
	for state: String in ["normal", "hover", "pressed", "disabled", "hover_pressed", "focus"]:
		t.set_stylebox(state, "CheckButton", StyleBoxEmpty.new())
	t.set_color("font_color", "CheckButton", FG)
	for state: String in ["font_hover_color", "font_pressed_color", "font_hover_pressed_color", "font_focus_color"]:
		t.set_color(state, "CheckButton", FG)
	t.set_icon("checked", "CheckButton", switch_picture(true))
	t.set_icon("unchecked", "CheckButton", switch_picture(false))


static func _sliders(t: Theme) -> void:
	for kind: String in ["HSlider"]:
		var groove := box(Color(FG, 0.18), 3)
		groove.content_margin_top = 3
		groove.content_margin_bottom = 3
		var filled := box(ACCENT_FILL, 3)
		filled.content_margin_top = 3
		filled.content_margin_bottom = 3
		t.set_stylebox("slider", kind, groove)
		t.set_stylebox("grabber_area", kind, filled)
		t.set_stylebox("grabber_area_highlight", kind, box(ACCENT, 3))
		t.set_icon("grabber", kind, knob(16, FG))
		t.set_icon("grabber_highlight", kind, knob(20, Color.WHITE))
		t.set_icon("grabber_disabled", kind, knob(16, FG_SUBTLE))
	var bar := box(Color(FG, 0.0), 4)
	bar.content_margin_left = 5
	bar.content_margin_right = 5
	t.set_stylebox("scroll", "VScrollBar", bar)
	t.set_stylebox("scroll_focus", "VScrollBar", bar)
	t.set_stylebox("grabber", "VScrollBar", box(Color(FG, 0.22), 4))
	t.set_stylebox("grabber_highlight", "VScrollBar", box(Color(FG, 0.36), 4))
	t.set_stylebox("grabber_pressed", "VScrollBar", box(Color(FG, 0.45), 4))
	t.set_stylebox("panel", "ScrollContainer", StyleBoxEmpty.new())


## A round knob, as sharp as its size allows.
static func knob(size: int, colour: Color) -> Texture2D:
	return _drawn(size, size, "<circle cx='%.1f' cy='%.1f' r='%.1f' fill='#%s'/>" % [
		size / 2.0, size / 2.0, size / 2.0 - 0.5, colour.to_html(false)])


static func switch_picture(on: bool) -> Texture2D:
	var groove := "<rect x='1' y='2' width='42' height='22' rx='11' fill='#%s'/>" % (
		(ACCENT_FILL if on else HOVER).to_html(false))
	return _drawn(44, 26, groove + "<circle cx='%d' cy='13' r='8' fill='#%s'/>" % [
		32 if on else 12, (ON_ACCENT if on else FG_MUTED).to_html(false)])


static func _drawn(width: int, height: int, inside: String) -> Texture2D:
	var image := Image.new()
	image.load_svg_from_string(
		"<svg xmlns='http://www.w3.org/2000/svg' width='%d' height='%d'>%s</svg>" % [width, height, inside], 2.0
	)
	var out := ImageTexture.create_from_image(image)
	out.set_size_override(Vector2i(width, height))  # drawn at twice the size: sharp on large screens too
	return out
