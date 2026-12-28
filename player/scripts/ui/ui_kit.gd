class_name UiKit
extends RefCounted
## Small makers for the player's pages: a label, a button with an icon, a row, a column.


static func label(text: String, size: int = 16, colour: Color = UiTheme.FG, font: Font = null) -> Label:
	var out := Label.new()
	out.text = text
	out.add_theme_font_size_override("font_size", size)
	out.add_theme_color_override("font_color", colour)
	if font != null:
		out.add_theme_font_override("font", font)
	out.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return out


## A text that takes the width it is given and breaks into lines.
static func paragraph(text: String, size: int = 15, colour: Color = UiTheme.FG_MUTED) -> Label:
	var out := label(text, size, colour)
	out.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	out.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	out.custom_minimum_size.x = 120.0
	return out


## A button. icon: a name of UiIcons; kind: "" (plain), "Primary", "Ghost", "Danger", "Tab", "Tile".
static func button(text: String, icon: String, pressed: Callable, kind: String = "", hint: String = "") -> Button:
	var out := Button.new()
	out.text = text
	if not kind.is_empty():
		out.theme_type_variation = kind
	if not icon.is_empty():
		set_icon(out, icon)
		if text.is_empty():
			out.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	out.tooltip_text = hint
	out.focus_mode = Control.FOCUS_NONE
	out.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	if pressed.is_valid():
		out.pressed.connect(pressed)
	return out


## White, so that the button's own colours tint it.
static func set_icon(on: Button, icon: String, size: int = 20) -> void:
	on.icon = UiIcons.texture(icon, size * 2, Color.WHITE)
	on.expand_icon = false
	on.add_theme_constant_override("icon_max_width", size)


static func picture(icon: String, size: int, colour: Color) -> TextureRect:
	var out := TextureRect.new()
	out.texture = UiIcons.texture(icon, size * 2, colour)
	out.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	out.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	out.custom_minimum_size = Vector2(size, size)
	out.mouse_filter = Control.MOUSE_FILTER_IGNORE
	out.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	return out


static func row(children: Array, gap: int = 10) -> HBoxContainer:
	var out := HBoxContainer.new()
	out.add_theme_constant_override("separation", gap)
	out.mouse_filter = Control.MOUSE_FILTER_IGNORE
	for child: Node in children:
		out.add_child(child)
	return out


static func column(children: Array, gap: int = 10) -> VBoxContainer:
	var out := VBoxContainer.new()
	out.add_theme_constant_override("separation", gap)
	out.mouse_filter = Control.MOUSE_FILTER_IGNORE
	for child: Node in children:
		out.add_child(child)
	return out


static func space(width: float = 0.0, height: float = 0.0) -> Control:
	var out := Control.new()
	out.custom_minimum_size = Vector2(width, height)
	out.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if width == 0.0 and height == 0.0:
		out.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return out


static func padded(child: Control, x: int, y: int) -> MarginContainer:
	var out := MarginContainer.new()
	out.mouse_filter = Control.MOUSE_FILTER_IGNORE
	for side: String in ["left", "right"]:
		out.add_theme_constant_override("margin_" + side, x)
	for side: String in ["top", "bottom"]:
		out.add_theme_constant_override("margin_" + side, y)
	out.add_child(child)
	return out


## No wider than this, however wide the page is: long lines are hard to read.
static func limited(child: Control, widest: float, right: int = 18) -> MarginContainer:
	var out := padded(child, 0, 0)
	out.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	out.resized.connect(func() -> void:
		out.add_theme_constant_override("margin_right", maxi(int(out.size.x - widest), right)))
	return out


static func panel(child: Control, style: StyleBox, x: int = 0, y: int = 0) -> PanelContainer:
	var out := PanelContainer.new()
	out.add_theme_stylebox_override("panel", style)
	out.add_child(padded(child, x, y) if x > 0 or y > 0 else child)
	return out


## A line of settings: what it is and what it means on the left, its control on the right.
static func setting(title: String, meaning: String, control: Control) -> Control:
	var words := column([label(title, 16, UiTheme.FG, UiTheme.FONT_MEDIUM)], 3)
	if not meaning.is_empty():
		words.add_child(paragraph(meaning, 14))
	words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	control.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	return padded(row([words, control], 24), 0, 9)


static func switch(is_on: bool, changed: Callable) -> CheckButton:
	var out := CheckButton.new()
	out.button_pressed = is_on
	out.focus_mode = Control.FOCUS_NONE
	out.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	out.toggled.connect(changed)
	return out


static func slider(from: float, to: float, step: float, value: float, width: float, changed: Callable) -> HSlider:
	var out := HSlider.new()
	out.min_value = from
	out.max_value = to
	out.step = step
	out.value = value
	out.custom_minimum_size = Vector2(width, 28)
	out.focus_mode = Control.FOCUS_NONE
	out.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	if changed.is_valid():
		out.value_changed.connect(changed)
	return out


static func fill(control: Control) -> Control:
	control.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	return control
