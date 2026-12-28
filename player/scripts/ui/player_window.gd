class_name PlayerWindow
extends RefCounted
## The player's window on a computer (the modes flat and dome): which screen, how large, full screen, and
## how large the pages are drawn in it.

const SMALLEST := Vector2(860.0, 560.0)
const PAGES_FOR := Vector2(1920.0, 1080.0)  # a window larger than this gets larger pages
const MANY_DOTS_DPI := 144

var _window: Window
var _cfg: AppConfig


## A player of a theatre fills the chosen screen at once; one for the viewer's own films opens a window.
func open(window: Window, cfg: AppConfig) -> void:
	_window = window
	_cfg = cfg
	if cfg.screen >= 0 and cfg.screen < DisplayServer.get_screen_count():
		DisplayServer.window_set_current_screen(cfg.screen)
	var scale := desktop_scale()
	var room := Rect2(DisplayServer.screen_get_usable_rect(DisplayServer.window_get_current_screen()))
	window.min_size = Vector2i((SMALLEST * scale).min(room.size))
	if scale > 1.0:
		var size := (Vector2(window.size) * scale).min(room.size * 0.9)
		window.size = Vector2i(size)
		window.position = Vector2i(room.position + (room.size - size) / 2.0)
	if cfg.fullscreen and (cfg.has_theatre() or cfg.is_given("fullscreen") or cfg.mode == "dome"):
		set_full(true)
	# the project runs without v-sync for the headsets (their runtime paces the frames); a screen needs it
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED)
	window.size_changed.connect(_fit_pages)
	_fit_pages()


static func set_full(on: bool) -> void:
	DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN if on else DisplayServer.WINDOW_MODE_WINDOWED)


static func is_full() -> bool:
	return DisplayServer.window_get_mode() in [
		DisplayServer.WINDOW_MODE_FULLSCREEN, DisplayServer.WINDOW_MODE_EXCLUSIVE_FULLSCREEN]


## How large the pages are drawn: as the desktop asks, larger on a screen of many small dots.
func desktop_scale() -> float:
	if _cfg.ui_scale > 0.0:
		return clampf(_cfg.ui_scale, 1.0, 4.0)
	var scale := DisplayServer.screen_get_scale()
	if DisplayServer.screen_get_dpi() > MANY_DOTS_DPI:
		scale = maxf(scale, DisplayServer.screen_get_dpi() / 96.0)
	return clampf(snappedf(scale, 0.05), 1.0, 4.0)


## A large picture gets larger pages: a television or a projector is seen from further away.
func _fit_pages() -> void:
	var share := Vector2(_window.size) / PAGES_FOR
	var by_size := minf(share.x, share.y) if _cfg.ui_scale <= 0.0 else 0.0
	_window.content_scale_factor = clampf(snappedf(maxf(desktop_scale(), by_size), 0.05), 1.0, 4.0)
