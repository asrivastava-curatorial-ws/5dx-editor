class_name PlayerApp
extends Node3D
## 5Dx Player's main node (res://scenes/main.tscn). It joins the parts:
##   the films of this device   FilmLibrary, FilmSession
##   the theatre                TheatreLink (Control Server), HubLink (interactive hub), TheatreFinder
##   what the viewer sees       the video backends, PlayerUi; in a headset UiPanel and UiPointer
## and turns keys, the mouse and controllers into what they do. README.md says how it behaves.

const HIDE_CONTROLS_S := 2.8  # the controls over a film vanish after this without a touch ...
const HIDE_CONTROLS_HEADSET_S := 6.0  # ... and in a headset
const CLICK_S := 0.28  # a second click within this makes it a double click
const HOLD_MENU_S := 1.2
const HOLD_UNLOCK_S := 5.0  # Esc or the menu button held for so long ends "visitors only watch"
const NEXT_VISITOR_S := 10.0  # a headset taken off for longer: the next visitor sees the film from its start
const FIRST_FILM_AGAIN_S := 5.0  # the film for the start may come late (a USB drive): it is looked for again
const STICK_EVERY_S := 0.45
const NEAREST_FOV := 30.0
const WIDEST_FOV := 110.0
const NORMAL_FOV := 75.0
const PREVIEW_FOV := 62.0
const VIDEO_PERMISSIONS := ["android.permission.READ_MEDIA_VIDEO", "android.permission.READ_EXTERNAL_STORAGE"]

var cfg: AppConfig
var settings: UserSettings
var xr := XRSetup.new()
var ffmpeg := ""
var device := {}
var library := FilmLibrary.new()
var session: FilmSession
var theatre := TheatreLink.new()
var hub := HubLink.new()
var finder := TheatreFinder.new()
var ui := PlayerUi.new()
var panel: UiPanel = null
var pointer: UiPointer = null
var backdrop: Backdrop = null
var diagnostics := Diagnostics.new()
var window := PlayerWindow.new()
var message_label := Label3D.new()
var _locked := false  # visitors only watch, see only_watch()
var _menu_open := false  # the pages are wanted although the theatre's waiting screen would be there
var _touched := 0.0
var _controls_on := true
var _yaw := 0.0
var _pitch := 0.0
var _dragging := false
var _dragged := 0.0
var _click_at := 0.0
var _hold := 0.0
var _stick_wait := 0.0
var _trigger_was := false
var _removed_at := -1.0  # when the headset was taken off while a film was playing
var _dialog: FileDialog = null
var _preview := false  # --preview-headset: the headset's panel in a window, the mouse as the pointer

@onready var origin: XROrigin3D = $XROrigin3D
@onready var camera: XRCamera3D = $XROrigin3D/XRCamera3D
@onready var left_hand: XRController3D = $XROrigin3D/LeftHand
@onready var right_hand: XRController3D = $XROrigin3D/RightHand


func _ready() -> void:
	cfg = AppConfig.load_default()
	settings = UserSettings.load_from()
	settings.apply_to(cfg)
	_preview = AppConfig.parse_args(OS.get_cmdline_user_args()).has("preview-headset")
	var where := "%s of the theatre %s" % [cfg.client_id, cfg.http_base_url()] if cfg.has_theatre() else "no theatre"
	print("%s %s, mode %s, %s, settings: %s" % [
		AppConfig.APP_NAME, AppConfig.APP_VERSION, cfg.mode, where,
		cfg.source_path if not cfg.source_path.is_empty() else "the player's own"
	])
	for w in cfg.warnings:
		push_warning(w)
	for e in cfg.errors:
		push_error("configuration: %s" % e)
	var wanted_headset := not cfg.no_xr
	var xr_ok := xr.initialize(get_viewport(), cfg)
	print(xr.message)
	if not xr_ok:
		if wanted_headset:
			cfg.mode = "flat"  # a headset was asked for and is not there: show the picture in a window
			cfg.no_xr = true
		camera.current = true
		camera.position = Vector3.ZERO
		camera.fov = NORMAL_FOV if cfg.mode != "dome" else 90.0
		window.open(get_window(), cfg)
		if cfg.mode == "dome":
			Input.mouse_mode = Input.MOUSE_MODE_HIDDEN
	xr.recentered.connect(_on_recentered)
	xr.taken_off.connect(_on_taken_off)
	ffmpeg = FfmpegTool.find(cfg.ffmpeg_program)
	device = VideoFormat.device(not ffmpeg.is_empty(), CompositorBackend.available())
	print("films are played with %s" % _decoder_words())
	session = FilmSession.new(create_backend, device, cfg.video_backend)
	session.volume = settings.number("volume")
	session.muted = settings.on("muted")
	session.loop = settings.on("loop")
	library.open(cfg.storage_dir.path_join("films"), _film_places(), ffmpeg)
	theatre.setup(cfg, create_backend, device)
	theatre.xr_words = xr.message
	theatre.took_over.connect(_on_theatre)
	hub.setup(cfg, camera, get_node_or_null("/root/FiveDx"))
	for part: Node in [finder, theatre, hub, diagnostics]:
		add_child(part)
	_setup_message_label()
	_setup_pages()
	if cfg.show_diagnostics:
		diagnostics.set_shown(true, camera)
	for hand: XRController3D in [left_hand, right_hand]:
		var side := "left" if hand == left_hand else "right"
		hand.pose = &"aim"
		hand.button_pressed.connect(_on_controller_button.bind(side, true))
		hand.button_released.connect(_on_controller_button.bind(side, false))
	get_window().files_dropped.connect(_on_files_dropped)
	get_tree().on_request_permissions_result.connect(_on_permission)
	_add_extra_scene()
	touch()
	if wanted_headset and not xr_ok:
		ui.say("No headset answered, so the player runs in this window. %s" % xr.advice(), true)
	_open_first_film()


func _process(delta: float) -> void:
	var now := ClockSync.local_now()
	theatre.process(now, delta)
	session.process()
	library.process()
	settings.save_if_needed()
	var pulled := false
	if pointer != null:
		pulled = pointer.process(delta)
	else:
		pulled = _trigger_pulled()
	hub.process(now, delta, pulled, theatre.playback.black_screen)
	_update_controllers(delta)
	_update_menu_hold(delta)
	_update_click(now)
	_update_pages(now)
	_update_look()
	_update_diagnostics_toggle(delta)
	diagnostics.refresh(delta, _diagnostic_lines())
	_update_message()


func _notification(what: int) -> void:
	match what:
		NOTIFICATION_WM_CLOSE_REQUEST, NOTIFICATION_EXIT_TREE:
			_shutdown()
		NOTIFICATION_APPLICATION_PAUSED:
			_on_taken_off(true)
		NOTIFICATION_APPLICATION_RESUMED:
			_on_taken_off(false)


func _shutdown() -> void:
	if session == null or cfg == null:
		return
	session.close()
	hub.close()
	theatre.shutdown()
	library.shutdown()
	settings.save_if_needed()
	session = null


## kind of backend -> a new one in the scene.
func create_backend(kind: String) -> VideoBackend:
	var out: VideoBackend = null
	match kind:
		VideoFormat.BACKEND_FFMPEG:
			var with_program := FfmpegBackend.new()
			with_program.setup(cfg, origin, camera, ffmpeg)
			out = with_program
		VideoFormat.BACKEND_TEXTURE:
			var texture := TextureBackend.new()
			texture.setup(cfg, origin, camera)
			out = texture
		VideoFormat.BACKEND_COMPOSITOR:
			var layer := CompositorBackend.new()
			layer.setup(cfg, origin, camera)
			out = layer
		VideoFormat.BACKEND_BUILTIN:
			var builtin := BuiltinBackend.new()
			builtin.setup(cfg, origin, camera)
			out = builtin
	if out != null:
		add_child(out)
	return out


# ------------------------------------------------------------------ what the pages ask for
func in_headset() -> bool:
	return xr.active or _preview


func open_film(film: Film, from_s: float = -1.0) -> void:
	if theatre.is_showing():
		ui.say("The show is running.", true)
		return
	theatre.playback.unload()
	if from_s < 0.0:
		from_s = FilmSession.resume_position(film) if settings.on("resume") else 0.0
	if not film.looked_at:
		film.learn(FilmLibrary.look_at_film(film.path, ffmpeg))
	_yaw = 0.0
	_pitch = 0.0
	session.open(film, from_s)
	if session.is_open():
		library.save_soon()
		if settings.on("fullscreen_films") and not in_headset():
			_set_fullscreen(true)
	touch()


## Opens a film by its path and keeps it in the list.
func open_path(path: String, from_s: float = -1.0) -> void:
	var film := library.add(path)
	open_film(film, from_s)


func close_film() -> void:
	session.close()
	library.save_soon()
	ui.show_page("films")
	touch()


func ask_for_film() -> void:
	_ask(FileDialog.FILE_MODE_OPEN_FILES, "Open a film")


func ask_for_folder() -> void:
	_ask(FileDialog.FILE_MODE_OPEN_DIR, "Show all films of a folder")


func set_volume(volume: float) -> void:
	session.set_muted(false)
	session.set_volume(volume)
	settings.put("volume", session.volume)
	settings.put("muted", false)
	touch()


func toggle_mute() -> void:
	session.set_muted(not session.muted)
	settings.put("muted", session.muted)
	touch()


func set_loop(on: bool) -> void:
	session.set_loop(on)
	settings.put("loop", on)


func resize_screen(by: float) -> void:
	cfg.flat_screen_width_m = clampf(cfg.flat_screen_width_m * by, 1.0, 12.0)
	settings.put("flat_screen_width_m", cfg.flat_screen_width_m)


## The settings page changed something that the configuration holds too.
func apply_settings() -> void:
	settings.apply_to(cfg)


func toggle_fullscreen() -> void:
	_set_fullscreen(not is_fullscreen())


func is_fullscreen() -> bool:
	return not xr.active and PlayerWindow.is_full()


## Straight ahead is where the viewer looks now (a headset), or the middle of the film again (a screen).
func recentre() -> void:
	if xr.active:
		xr.recentre()
	_yaw = 0.0
	_pitch = 0.0
	camera.fov = NORMAL_FOV if not xr.active else camera.fov
	_apply_look()


func hide_menu() -> void:
	_menu_open = false
	if not theatre.is_on() and panel != null:
		_controls_on = not _controls_on


func leave_theatre() -> void:
	theatre.stop()
	var problem := cfg.save_theatre(cfg.client_id, cfg.server_url, "")
	if not problem.is_empty():
		ui.say(problem, true)
	get_tree().call_group("theatre_pages", "refresh")


## Somebody at the theatre's computer let this player in.
func _on_finder() -> void:
	if finder.state != TheatreFinder.ACCEPTED:
		return
	var problem := cfg.save_theatre(finder.client_id, finder.device_url(), finder.device_key)
	if not problem.is_empty():
		ui.say(problem, true)
	theatre.start()
	_menu_open = true
	finder.cancel()
	ui.say("This player is %s now." % cfg.client_id)
	get_tree().call_group("theatre_pages", "refresh")


## How this device calls itself when it asks to be let into a theatre.
func device_name() -> String:
	var model := OS.get_model_name()
	if model.is_empty() or model == "GenericDevice":
		model = OS.get_environment("COMPUTERNAME")  # Windows
		if model.is_empty() and FileAccess.file_exists("/etc/hostname"):
			model = FileAccess.get_file_as_string("/etc/hostname").strip_edges()
	if model.is_empty():
		model = "a computer (%s)" % OS.get_name()
	return model


## The films of a PC in a headset: OpenXR can only be switched on when the program starts.
func restart_in_headset() -> void:
	var arguments: PackedStringArray = []
	if OS.has_feature("editor"):
		arguments.append_array(["--path", ProjectSettings.globalize_path("res://")])
	arguments.append_array(["--xr-mode", "on", "--", "--mode=pcvr"])
	for argument in OS.get_cmdline_user_args():
		if argument != "--no-xr" and not argument.begins_with("--mode"):
			arguments.append(argument)
	if OS.create_process(OS.get_executable_path(), arguments) > 0:
		get_tree().quit()
	else:
		ui.say("The player could not be started again.", true)


func wants_film_permission() -> bool:
	if OS.get_name() != "Android":
		return false
	for permission: String in OS.get_granted_permissions():
		if permission in VIDEO_PERMISSIONS:
			return false
	return true


func ask_film_permission() -> void:
	var build: Variant = JavaClassWrapper.wrap("android.os.Build$VERSION")
	var level := int(build.SDK_INT) if build != null else 33
	OS.request_permission(VIDEO_PERMISSIONS[0 if level >= 33 else 1])


func about_lines() -> PackedStringArray:
	var out: PackedStringArray = [
		"%s %s, part of 5Dx Editor. MIT licence." % [AppConfig.APP_NAME, AppConfig.APP_VERSION],
		"Films are played with %s." % _decoder_words(),
	]
	if not ffmpeg.is_empty():
		out.append(ffmpeg)
	out.append("This player's folder: %s" % cfg.storage_dir)
	out.append("Made with Godot, Lucide icons, the fonts Inter and JetBrains Mono (THIRD_PARTY.md).")
	return out


func _decoder_words() -> String:
	if bool(device["android"]):
		return "the headset's own decoder"
	if not ffmpeg.is_empty():
		return "FFmpeg %s" % FfmpegTool.version(ffmpeg)
	return "Godot's own decoder: .ogv films only (FFmpeg was not found)"


# ------------------------------------------------------------------ the pages and the controls
func _setup_pages() -> void:
	finder.state_changed.connect(_on_finder)
	if in_headset():
		panel = UiPanel.new()
		origin.add_child(panel)
		backdrop = Backdrop.new()
		origin.add_child(backdrop)
		ui.setup(self)
		panel.viewport.add_child(ui)
		pointer = UiPointer.new()
		var hands: Array[XRController3D] = [left_hand, right_hand]
		pointer.setup(panel, camera, hands)
		pointer.pulled_beside.connect(_on_film_clicked)
		add_child(pointer)
	else:
		ui.setup(self)
		add_child(ui)
	(ui._pages["theatre"] as Node).add_to_group("theatre_pages")


## Which pages are to be seen: the films (no film is open), the controls (a film plays), or none of them
## (the theatre's programme, its waiting screen, a player without menus).
func _update_pages(now: float) -> void:
	var allowed := not only_watch() and cfg.mode != "dome" and not theatre.is_showing()
	var home := allowed and not session.is_open() and (_menu_open or cfg.menu == "on" or not theatre.is_on())
	if in_headset() and not theatre.is_on() and not session.is_open():
		home = home and _controls_on
	var film := allowed and session.is_open()
	var idle := now - _touched
	var limit := HIDE_CONTROLS_HEADSET_S if in_headset() else HIDE_CONTROLS_S
	var busy := ui.is_asking() or not session.is_playing() or (pointer != null and pointer.is_over_pages())
	if film and in_headset():
		if busy and _controls_on:
			_touched = now
		elif idle > limit:
			_controls_on = false
	var controls := film and (_controls_on if in_headset() else (busy or idle < limit or _is_over_bar()))
	ui.refresh(home, controls)
	if panel != null:
		var shown := home or controls or (ui.is_saying() and allowed)
		panel.set_shown(shown, camera)
		backdrop.set_shown(home, camera)
	elif cfg.mode == "flat":
		var hide_mouse := (film and not controls) or (theatre.is_showing() and is_fullscreen())
		Input.mouse_mode = Input.MOUSE_MODE_HIDDEN if hide_mouse else Input.MOUSE_MODE_VISIBLE


func _is_over_bar() -> bool:
	return ui.bar.visible and ui.bar.get_global_rect().has_point(ui.get_global_mouse_position())


## The viewer did something: the controls are there again for a while.
func touch() -> void:
	_touched = ClockSync.local_now()
	_controls_on = true


## A click on the film itself, or a trigger pulled beside the pages.
func _on_film_clicked() -> void:
	if only_watch():
		return
	if in_headset():
		if _controls_on and session.is_open():
			_controls_on = false
		else:
			touch()
	elif session.is_open():
		session.toggle()
		touch()


## Visitors can only watch and look around: "menu": "off" in config.json, or the setting of that name with
## a film for the start (then Esc or the menu button, held for five seconds, opens the pages again).
func only_watch() -> bool:
	return cfg.menu == "off" or (_locked and not theatre.is_on())


## In a theatre the pages stay away from visitors: Esc, or the menu button, has to be held.
func _update_menu_hold(delta: float) -> void:
	var held := Input.is_key_pressed(KEY_ESCAPE) or _is_menu_button_down()
	var locked := only_watch()
	if not held or cfg.menu == "off" or not (locked or (theatre.is_on() and not session.is_open())):
		_hold = 0.0
		return
	var before := _hold
	_hold += delta
	if locked:
		if _hold >= HOLD_UNLOCK_S:
			_locked = false
			_set_fullscreen(false)
			close_film()
	elif before < HOLD_MENU_S and _hold >= HOLD_MENU_S:
		_menu_open = not _menu_open
		if _menu_open:
			ui.show_page("theatre")


func _is_menu_button_down() -> bool:
	return left_hand.is_button_pressed("menu_button") or right_hand.is_button_pressed("menu_button")


func _on_theatre() -> void:
	_menu_open = false
	if session.is_open():
		session.close()
	ui.hide_sheets()


func _open_first_film(looked_before: bool = false) -> void:
	var first := cfg.film
	var again := false
	if first.is_empty():
		first = cfg.start_film if not cfg.start_film.is_empty() else settings.text("start_film")
		again = not first.is_empty()
	if first.is_empty() or theatre.is_on() or session.is_open():
		return
	_locked = again and settings.on("only_watch")
	if first.is_relative_path():
		first = library.own_folder.path_join(first)
	if not FileAccess.file_exists(first):
		if not looked_before:
			ui.say("The film for the start is not there yet: %s" % first, true)
		get_tree().create_timer(FIRST_FILM_AGAIN_S).timeout.connect(_open_first_film.bind(true))
		return
	if again:
		session.loop = cfg.start_film_loop
	open_path(first, 0.0)


# ------------------------------------------------------------------ opening files
func _ask(mode: FileDialog.FileMode, title: String) -> void:
	if _dialog == null:
		_dialog = FileDialog.new()
		_dialog.access = FileDialog.ACCESS_FILESYSTEM
		_dialog.use_native_dialog = true
		_dialog.files_selected.connect(_on_files)
		_dialog.dir_selected.connect(func(folder: String) -> void: library.add_folder(folder))
		ui.add_child(_dialog)
	_dialog.file_mode = mode
	_dialog.title = title
	var endings: PackedStringArray = []
	for ending: String in Film.ENDINGS:
		endings.append("*." + ending)
	_dialog.filters = PackedStringArray([",".join(endings) + ";Films", "*;All files"])
	if _dialog.current_dir.is_empty() or _dialog.current_dir == "/":
		_dialog.current_dir = OS.get_system_dir(OS.SYSTEM_DIR_MOVIES)
	_dialog.popup_centered(Vector2i(900, 600))


## One film is played at once; several go into the list.
func _on_files(paths: PackedStringArray) -> void:
	if paths.size() == 1:
		open_path(paths[0])
		return
	for path in paths:
		library.add(path)
	ui.say("%d films are in the list now." % paths.size())


func _on_files_dropped(paths: PackedStringArray) -> void:
	var films: PackedStringArray = []
	for path in paths:
		if DirAccess.dir_exists_absolute(path):
			library.add_folder(path)
		elif Film.is_film(path):
			films.append(path)
	if not films.is_empty():
		_on_files(films)
	elif paths.size() > 0 and not DirAccess.dir_exists_absolute(paths[0]):
		ui.say("%s is not a film the player knows." % paths[0].get_file(), true)


## Where a device keeps films besides this player's own folder.
func _film_places() -> PackedStringArray:
	if OS.get_name() == "Android":
		return ["/sdcard/Movies", "/sdcard/Download", "/sdcard/5Dx"]
	var beside := OS.get_executable_path().get_base_dir().path_join("films")
	return [beside] if DirAccess.dir_exists_absolute(beside) else []


func _on_permission(_permission: String, granted: bool) -> void:
	if granted:
		library.scan()
	library.changed.emit()


# ------------------------------------------------------------------ keys, the mouse, a game controller
func _unhandled_input(event: InputEvent) -> void:
	var key := event as InputEventKey
	if key != null:
		if not key.echo or key.keycode in [KEY_LEFT, KEY_RIGHT, KEY_UP, KEY_DOWN]:
			_on_key(key)
		return
	var joy := event as InputEventJoypadButton
	if joy != null:
		hub.seat_button(SeatInput.button_of_joypad(joy.button_index), joy.pressed)
		return
	if xr.active or cfg.mode == "dome":
		return
	if _preview:
		_preview_mouse(event)
		return
	_on_mouse(event)


func _input(event: InputEvent) -> void:
	if event is InputEventMouseMotion or event is InputEventMouseButton:
		if not in_headset():
			_touched = ClockSync.local_now()


func _on_key(key: InputEventKey) -> void:
	if hub.key(key.keycode, key.pressed) or not key.pressed or _dome_key(key.keycode):
		return
	match key.keycode:
		KEY_F3:
			diagnostics.toggle(camera)
			return
		KEY_F11:
			toggle_fullscreen()
			return
		KEY_O:
			if key.is_command_or_control_pressed() and not theatre.is_showing() and not only_watch():
				ask_for_film()
			return
		KEY_Q:
			if key.is_command_or_control_pressed():
				get_tree().root.propagate_notification(NOTIFICATION_WM_CLOSE_REQUEST)
				get_tree().quit()
			return
		KEY_ESCAPE:
			_escape()
			return
	if session.is_open():
		_film_key(key)
	elif theatre.is_showing():
		_turn_key(key.keycode)


## Esc goes back one step: the sheet, the full screen, the film.
func _escape() -> void:
	if only_watch():
		return
	if ui.is_asking():
		ui.hide_sheets()
	elif is_fullscreen():
		_set_fullscreen(false)
	elif session.is_open():
		close_film()


func _film_key(key: InputEventKey) -> void:
	if only_watch():
		_look_key(key.keycode)
		return
	touch()
	var minute := 60.0 if key.shift_pressed else FilmBar.JUMP_S
	match key.keycode:
		KEY_SPACE, KEY_K:
			session.toggle()
		KEY_LEFT:
			session.seek_by(-minute)
		KEY_RIGHT:
			session.seek_by(minute)
		KEY_HOME:
			session.seek(0.0)
		KEY_UP:
			set_volume(session.volume + 0.05)
		KEY_DOWN:
			set_volume(session.volume - 0.05)
		KEY_M:
			toggle_mute()
		KEY_L:
			set_loop(not session.loop)
		KEY_F:
			ui.toggle_layout_sheet()
		_:
			_look_key(key.keycode)


func _look_key(keycode: Key) -> void:
	match keycode:
		KEY_0, KEY_KP_0:
			recentre()
		KEY_EQUAL, KEY_PLUS, KEY_KP_ADD:
			_zoom(-5.0)
		KEY_MINUS, KEY_KP_SUBTRACT:
			_zoom(5.0)


## A programme of the theatre cannot be moved from here: the arrow keys look around in it.
func _turn_key(keycode: Key) -> void:
	if not _looks_around():
		return
	match keycode:
		KEY_LEFT:
			_yaw += 15.0
		KEY_RIGHT:
			_yaw -= 15.0
		_:
			_look_key(keycode)
	_apply_look()


## A screen: drag the picture to look around in a 180/360 film, turn the wheel to go nearer; click it to
## pause, twice for the full screen; click an answer.
func _on_mouse(event: InputEvent) -> void:
	var button := event as InputEventMouseButton
	if button != null:
		match button.button_index:
			MOUSE_BUTTON_LEFT:
				_on_left_button(button)
			MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN:
				var up := button.button_index == MOUSE_BUTTON_WHEEL_UP
				if button.pressed and _looks_around():
					_zoom(-4.0 if up else 4.0)
				elif button.pressed and session.is_open() and not only_watch():
					set_volume(session.volume + (0.05 if up else -0.05))
		return
	var motion := event as InputEventMouseMotion
	if motion != null and _dragging:
		_dragged += motion.relative.length()
		if _looks_around() and _dragged > 5.0:
			var degrees := camera.fov / maxf(get_viewport().get_visible_rect().size.y, 1.0)
			_yaw += motion.relative.x * degrees
			_pitch = clampf(_pitch + motion.relative.y * degrees, -85.0, 85.0)
			_apply_look()


func _on_left_button(button: InputEventMouseButton) -> void:
	if button.pressed:
		if hub.click(camera.project_ray_origin(button.position), camera.project_ray_normal(button.position)):
			return
		_dragging = true
		_dragged = 0.0
		if button.double_click and (session.is_open() or theatre.is_showing()) and not only_watch():
			_click_at = 0.0
			_dragging = false
			toggle_fullscreen()
	else:
		if _dragging and _dragged < 5.0 and session.is_open() and not only_watch():
			_click_at = ClockSync.local_now() + CLICK_S
		_dragging = false


func _update_click(now: float) -> void:
	if _click_at > 0.0 and now >= _click_at:
		_click_at = 0.0
		_on_film_clicked()


## The headset's pages in a window: the mouse is the pointer, its button the trigger.
func _preview_mouse(event: InputEvent) -> void:
	var mouse := event as InputEventMouse
	if mouse == null:
		return
	var button := event as InputEventMouseButton
	if button != null and button.button_index != MOUSE_BUTTON_LEFT:
		return
	pointer.stand_in = {
		"from": camera.project_ray_origin(mouse.position),
		"direction": camera.project_ray_normal(mouse.position),
		"pulled": bool(pointer.stand_in.get("pulled", false)) or (button != null and button.pressed),
		"released": not button.pressed if button != null else bool(pointer.stand_in.get("released", false)),
	}


# ------------------------------------------------------------------ the headset's controllers
func _on_controller_button(action: String, hand: String, pressed: bool) -> void:
	if hub.seat_button(SeatInput.button_of_controller(hand, action), pressed) or not pressed or only_watch():
		return
	match action:
		"ax_button":
			if session.is_open():
				session.toggle()
				touch()
		"by_button", "menu_button":
			if theatre.is_on() and not session.is_open():
				return  # it has to be held there
			if _controls_on:
				_controls_on = false
			else:
				touch()


## Thumbsticks: to the side 10 seconds back or on, up and down the volume.
func _update_controllers(delta: float) -> void:
	_stick_wait = maxf(_stick_wait - delta, 0.0)
	if not session.is_open() or _stick_wait > 0.0 or only_watch() or (pointer != null and pointer.is_over_pages()):
		return
	for hand: XRController3D in [left_hand, right_hand]:
		if not hand.get_is_active():
			continue
		var stick := hand.get_vector2("primary")
		if absf(stick.x) > 0.7:
			session.seek_by(FilmBar.JUMP_S * signf(stick.x))
			_stick_wait = STICK_EVERY_S
			touch()
		elif absf(stick.y) > 0.7:
			set_volume(session.volume + 0.05 * signf(stick.y))
			_stick_wait = STICK_EVERY_S / 3.0


func _trigger_pulled() -> bool:
	var pulled := (
		(left_hand.get_is_active() and left_hand.get_float("trigger") > 0.6)
		or (right_hand.get_is_active() and right_hand.get_float("trigger") > 0.6)
	)
	var out := pulled and not _trigger_was
	_trigger_was = pulled
	return out


## The headset was taken off or put on again, or the system's own menu is open.
func _on_taken_off(off: bool) -> void:
	if session == null or not settings.on("pause_when_removed"):
		return
	var now := ClockSync.local_now()
	if off and session.is_playing():
		_removed_at = now
		session.pause()
	elif not off and _removed_at >= 0.0:
		if only_watch() and now - _removed_at > NEXT_VISITOR_S:
			session.seek(0.0)
			recentre()
		_removed_at = -1.0
		session.play()


func _on_recentered() -> void:
	if diagnostics.shown:
		diagnostics.set_shown(true, camera)
	hub.recentre()
	if panel != null and panel.visible:
		panel.place(camera)


# ------------------------------------------------------------------ looking around on a screen
## A screen looks around in a 180/360 film only; a flat one stays in front of the camera.
func _looks_around() -> bool:
	return not xr.active and _projection() in ["180", "360"]


func _projection() -> String:
	if session.is_open():
		return session.film.projection
	if theatre.playback.backend != null:
		return str(theatre.playback.backend.asset.get("projection", "flat"))
	return "flat"


## After a 180/360 film, a flat one is seen straight ahead again.
func _update_look() -> void:
	if xr.active or cfg.mode != "flat" or _looks_around():
		return
	var fov := PREVIEW_FOV if _preview else NORMAL_FOV
	if _yaw != 0.0 or _pitch != 0.0 or camera.fov != fov:
		_yaw = 0.0
		_pitch = 0.0
		camera.fov = fov
		_apply_look()


func _apply_look() -> void:
	if not xr.active:
		camera.rotation = Vector3(deg_to_rad(_pitch), deg_to_rad(_yaw), 0.0)


func _zoom(degrees: float) -> void:
	if _looks_around() and cfg.mode == "flat":
		camera.fov = clampf(camera.fov + degrees, NEAREST_FOV, WIDEST_FOV)


# ------------------------------------------------------------------ the window
func _set_fullscreen(on: bool) -> void:
	if not xr.active:
		PlayerWindow.set_full(on)


## Mode dome, fisheye picture: the arrow keys turn it (15 degrees), Page Up/Down tilt it (5), + and -
## change its field of view (5). Until the player restarts; F3 shows the values for config.json.
func _dome_key(keycode: Key) -> bool:
	if cfg.mode != "dome" or cfg.dome_projection != "fisheye":
		return false
	match keycode:
		KEY_LEFT:
			cfg.dome_yaw_deg = wrapf(cfg.dome_yaw_deg - 15.0, -180.0, 180.0)
		KEY_RIGHT:
			cfg.dome_yaw_deg = wrapf(cfg.dome_yaw_deg + 15.0, -180.0, 180.0)
		KEY_PAGEUP:
			cfg.dome_tilt_deg = clampf(cfg.dome_tilt_deg + 5.0, -90.0, 90.0)
		KEY_PAGEDOWN:
			cfg.dome_tilt_deg = clampf(cfg.dome_tilt_deg - 5.0, -90.0, 90.0)
		KEY_EQUAL, KEY_PLUS, KEY_KP_ADD:
			cfg.dome_fov_deg = clampf(cfg.dome_fov_deg + 5.0, 90.0, 360.0)
		KEY_MINUS, KEY_KP_SUBTRACT:
			cfg.dome_fov_deg = clampf(cfg.dome_fov_deg - 5.0, 90.0, 360.0)
		_:
			return false
	return true


# ------------------------------------------------------------------ the waiting screen and diagnostics
## Dim text shown when nothing is playing (never during BLACK_SCREEN or playback).
func _setup_message_label() -> void:
	message_label.name = "Message"
	message_label.font = UiTheme.FONT
	message_label.font_size = 36
	message_label.pixel_size = 0.004
	message_label.modulate = Color(0.55, 0.55, 0.6)
	message_label.outline_size = 0
	message_label.position = Vector3(0.0, 0.0, -4.0)
	message_label.width = 900.0
	message_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	origin.add_child(message_label)


func _update_message() -> void:
	var words := ""
	if not session.is_open() and not ui.home.visible:
		if theatre.is_on():
			words = theatre.waiting_words()
		elif cfg.menu == "off" or cfg.mode == "dome":
			words = "Not configured: %s" % cfg.problem() if not cfg.problem().is_empty() else cfg.idle_message
	message_label.visible = not words.is_empty()
	message_label.text = words


## A scene of the project named in config.json ("extra_scene"), added under the XR origin.
func _add_extra_scene() -> void:
	if cfg.extra_scene.is_empty():
		return
	var packed: PackedScene = null
	if ResourceLoader.exists(cfg.extra_scene):
		packed = load(cfg.extra_scene) as PackedScene
	if packed == null:
		push_error("extra_scene %s is not a scene of this build" % cfg.extra_scene)
		return
	var node := packed.instantiate()
	node.name = "ExtraScene"
	origin.add_child(node)
	print("extra scene %s added" % cfg.extra_scene)


func _diagnostic_lines() -> PackedStringArray:
	if not diagnostics.shown:
		return PackedStringArray()
	var info := {
		"version": AppConfig.APP_VERSION,
		"mode": cfg.mode,
		"theatre": theatre.is_on(),
		"client_id": cfg.client_id,
		"free_bytes": theatre.cache.free_bytes() if theatre.is_on() else -1,
		"xr": xr.message,
		"play": hub.words(),
		"dome": _dome_line(),
		"frames": Engine.get_frames_per_second(),
	}
	if session.is_open():
		info["film"] = session.film.title
		info["film_state"] = "%s at %s of %s" % [
			session.state, Film.clock(session.position()), Film.clock(session.duration())]
		info["film_info"] = session.info()
	var playing := theatre.playback.status()
	if theatre.playback.backend != null:
		info["film_info"] = theatre.playback.backend.info()
	return Diagnostics.format_lines(info, theatre.client.diagnostics(), playing, theatre.cache.summary())


func _update_diagnostics_toggle(delta: float) -> void:
	var both := (
		not _are_bare_hands()
		and left_hand.get_is_active()
		and right_hand.get_is_active()
		and left_hand.get_float("grip") > 0.8
		and right_hand.get_float("grip") > 0.8
	)
	if diagnostics.update_hold(both, delta, cfg.diagnostics_hold_s):
		diagnostics.toggle(camera)


## Hands without controllers: two fists are not meant for the diagnostics.
func _are_bare_hands() -> bool:
	var tracker := XRServer.get_tracker(&"left_hand") as XRPositionalTracker
	return tracker != null and tracker.profile.contains("hand_interaction")


func _dome_line() -> String:
	if cfg.mode != "dome":
		return ""
	if cfg.dome_projection != "fisheye":
		return "camera view (dome_projection = view)"
	return "fisheye: dome_fov_deg %.0f, dome_tilt_deg %.0f, dome_yaw_deg %.0f" % [
		cfg.dome_fov_deg, cfg.dome_tilt_deg, cfg.dome_yaw_deg
	]
