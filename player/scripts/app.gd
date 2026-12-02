extends Node3D
## 5Dx Player main node: configuration, XR or a screen, the Control Server link, the media
## cache, playback, the interactive hub (through the 5Dx plug-in) and diagnostics.
## Scene: res://scenes/main.tscn. Behaviour is documented in README.md and PROTOCOL.md.

const ERROR_REPEAT_S := 30.0
## The script of the plug-in's autoload "FiveDx" (addons/fivedx), for typed access to it.
const Hub := preload("res://addons/fivedx/fivedx.gd")

var cfg: AppConfig
var xr := XRSetup.new()
var client: ServerClient
var cache := MediaCache.new()
var playback: PlaybackController
var diagnostics := Diagnostics.new()
var hub: Hub = null
var seat_input := SeatInput.new()
var prompt_panel := PromptPanel.new()
var message_label := Label3D.new()
var _next_status := 0.0
var _last_now := 0.0
var _reported := {}
var _desktop_yaw := 0.0
var _desktop_pitch := 0.0
var _dragging := false
var _trigger_was := false
var _direct_choice := -1

@onready var origin: XROrigin3D = $XROrigin3D
@onready var camera: XRCamera3D = $XROrigin3D/XRCamera3D
@onready var left_hand: XRController3D = $XROrigin3D/LeftHand
@onready var right_hand: XRController3D = $XROrigin3D/RightHand


func _ready() -> void:
	cfg = AppConfig.load_default()
	print("%s %s, client %s, mode %s, config %s" % [
		AppConfig.APP_NAME, AppConfig.APP_VERSION, cfg.client_id, cfg.mode, cfg.source_path
	])
	for w in cfg.warnings:
		push_warning(w)
	for e in cfg.errors:
		push_error("configuration: %s" % e)
	var xr_ok := xr.initialize(get_viewport(), cfg)
	print(xr.message)
	if not xr_ok:
		if not cfg.no_xr:
			cfg.mode = "flat"  # a headset was asked for and is not there: show the picture in a window
			cfg.no_xr = true
		camera.current = true
		camera.position = Vector3(0.0, 0.0, 0.0)
		_setup_screen()
	xr.recentered.connect(_on_recentered)
	print("FFmpeg add-on (MP4 on a PC): %s" % ("installed" if VideoFormat.detect_ffmpeg() else "not in this build"))

	var cache_error := cache.open(cfg.storage_dir.path_join("media"), cfg.cache_reserve_mb, cfg.keep_unlisted_media)
	if not cache_error.is_empty():
		push_error(cache_error)
	if cfg.verify_cache_on_start:
		cache.verify_all()

	client = ServerClient.new(cfg)
	playback = PlaybackController.new(cfg, client.clock, cache, _create_backend)
	playback.compositor_available = xr_ok and CompositorBackend.available()
	client.status_provider = playback.status
	client.connected.connect(_on_connected)
	client.disconnected.connect(_on_disconnected)
	client.message_received.connect(_on_message)
	playback.outgoing.connect(_on_outgoing)
	playback.error_raised.connect(_on_error_raised)

	add_child(diagnostics)
	_setup_message_label()
	if cfg.show_diagnostics:
		diagnostics.set_shown(true, camera)
	_last_now = ClockSync.local_now()
	client.start(_last_now)
	add_child(prompt_panel)
	for hand: XRController3D in [left_hand, right_hand]:
		var side := "left" if hand == left_hand else "right"
		hand.button_pressed.connect(_on_controller_button.bind(side, true))
		hand.button_released.connect(_on_controller_button.bind(side, false))
	_setup_hub()
	_add_extra_scene()


func _process(delta: float) -> void:
	var now := ClockSync.local_now()
	_last_now = now
	client.process(now)
	cache.process(now)
	playback.process(now)
	var rig := playback.rig_transform(delta)
	if playback.backend != null:
		playback.backend.set_rig_transform(rig)
	if client.is_online() and now >= _next_status:
		_next_status = now + cfg.status_interval_s
		client.send("STATUS", _status_payload())
	_update_questions(now, delta)
	_update_desktop_look()
	_update_diagnostics_toggle(delta)
	diagnostics.refresh(delta, _diagnostic_lines())
	_update_message()


## Keys, the mouse and a game controller (a screen, or a headset's PC).
func _unhandled_input(event: InputEvent) -> void:
	var key := event as InputEventKey
	if key != null and not key.echo:
		_on_key(key.keycode, key.pressed)
		return
	var joy := event as InputEventJoypadButton
	if joy != null:
		_seat_button(SeatInput.button_of_joypad(joy.button_index), joy.pressed)
		return
	if xr.active or cfg.mode == "dome":
		return
	# a screen: drag the picture to look around a 360/180 video; click an answer
	var button := event as InputEventMouseButton
	if button != null and button.button_index == MOUSE_BUTTON_LEFT:
		if button.pressed and prompt_panel.visible and prompt_panel.model.is_open():
			var from := camera.project_ray_origin(button.position)
			var choice := prompt_panel.choice_along(from, camera.project_ray_normal(button.position))
			if choice >= 0:
				_direct_choice = choice
				return
		_dragging = button.pressed
		return
	var motion := event as InputEventMouseMotion
	if motion != null and _dragging and _looks_around():
		_desktop_yaw += motion.relative.x * 0.15
		_desktop_pitch = clampf(_desktop_pitch + motion.relative.y * 0.15, -80.0, 80.0)
		_apply_desktop_look()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST or what == NOTIFICATION_EXIT_TREE:
		if client != null:
			client.stop()
		if is_instance_valid(hub):
			hub.close()
		cache.shutdown()


func _create_backend(kind: String) -> VideoBackend:
	if kind == VideoFormat.BACKEND_COMPOSITOR:
		var comp := CompositorBackend.new()
		comp.setup(cfg, origin, camera)
		add_child(comp)
		return comp
	var builtin := BuiltinBackend.new()
	builtin.setup(cfg, origin, camera)
	add_child(builtin)
	return builtin


func _on_connected(auth: Dictionary) -> void:
	print("connected to the control server %s (session %s)" % [cfg.server_url, str(auth.get("session_id", ""))])
	cache.set_server(cfg.http_base_url(), client.content_token)
	_next_status = 0.0
	# ask for the authoritative timeline (also sent by the server after REGISTER)
	client.send("SYNC", {"reason": "connected"})


func _on_disconnected(code: int, reason: String) -> void:
	print("control server connection lost (%d %s); playback continues on the local timeline" % [code, reason])


func _on_message(type: String, payload: Dictionary, request_id: Variant) -> void:
	if type == "SYNC" and bool(payload.get("force", false)):
		client.time_sync_burst()
	if type == "MANIFEST" or type == "PREPARE":
		cache.set_server(cfg.http_base_url(), client.content_token)
	playback.handle_message(type, payload, request_id, ClockSync.local_now())


func _on_outgoing(type: String, payload: Dictionary, request_id: Variant) -> void:
	client.send(type, payload, request_id)
	if type == "READY":
		_next_status = 0.0


func _on_error_raised(code: String, message: String) -> void:
	var now := ClockSync.local_now()
	if now - float(_reported.get(message, -1e9)) < ERROR_REPEAT_S:
		return
	_reported[message] = now
	client.send("ERROR", {"code": code, "message": message.left(1000), "fatal": false})


func _on_recentered() -> void:
	if diagnostics.shown:
		diagnostics.set_shown(true, camera)
	if prompt_panel.visible:
		prompt_panel.place(camera, cfg.prompt_distance_m)


# ------------------------------------------------------------------ the keyboard
func _on_key(keycode: Key, pressed: bool) -> void:
	if cfg.answer_keys:
		var seat_button := SeatInput.button_of_key(keycode)
		if seat_button >= 0:
			_seat_button(seat_button, pressed)
			return
		if pressed and SeatInput.answer_of_key(keycode) >= 0:
			_direct_choice = SeatInput.answer_of_key(keycode)
			return
	if not pressed or _dome_key(keycode):
		return
	match keycode:
		KEY_F3:
			diagnostics.toggle(camera)
		KEY_LEFT:
			_desktop_turn(15.0)
		KEY_RIGHT:
			_desktop_turn(-15.0)
		KEY_F11:
			_set_fullscreen(DisplayServer.window_get_mode() != DisplayServer.WINDOW_MODE_FULLSCREEN)
		KEY_ESCAPE:
			_set_fullscreen(false)


func _set_fullscreen(on: bool) -> void:
	if xr.active:
		return
	DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN if on else DisplayServer.WINDOW_MODE_WINDOWED)


# ------------------------------------------------------------------ the interactive hub
## Connects the plug-in's autoload "FiveDx" (addons/fivedx) to the hub named in play_url, as
## this seat's headset. The player shows the hub's questions and sends answers and seat buttons;
## a scene of your own (extra_scene) can use the same FiveDx for everything else the plug-in offers.
func _setup_hub() -> void:
	hub = get_node_or_null("/root/FiveDx") as Hub
	if hub == null:
		push_warning("the 5Dx plug-in is switched off in this project (no autoload FiveDx): no questions")
		return
	hub.connected.connect(_on_hub_connected)
	hub.disconnected.connect(_on_hub_disconnected)
	hub.refused.connect(_on_hub_refused)
	hub.prompt_opened.connect(_on_hub_prompt)
	hub.prompt_closed.connect(_on_hub_prompt_end)
	hub.message_received.connect(_on_hub_message)
	if cfg.play_url.is_empty():
		return
	hub.url = cfg.play_url
	hub.role = "headset"
	hub.seat = cfg.play_seat()
	hub.player_name = cfg.client_id
	hub.open()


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


## Drives the question panel. An answer is chosen by looking at it for prompt_dwell_s, by looking at
## it and pulling a trigger, with the keys 1-4, a click, or a seat button (see _seat_button).
func _update_questions(now: float, delta: float) -> void:
	var pulled := _trigger_pulled()
	var confirm := pulled and not _trigger_was
	_trigger_was = pulled
	var choice := prompt_panel.process(now, delta, camera, confirm, cfg.prompt_dwell_s, _direct_choice)
	_direct_choice = -1
	if choice >= 0 and hub != null:
		hub.answer(choice, prompt_panel.model.id)
	prompt_panel.visible = prompt_panel.model.is_visible(now) and not playback.black_screen


## A seat button (the keys A-D, a game controller's A B X Y, the headset controllers' A B X Y):
## while a question is open it answers it; otherwise it goes to the hub as this seat's button, for
## the show's logic blocks.
func _seat_button(index: int, pressed: bool) -> void:
	if index < 0:
		return
	if pressed and prompt_panel.model.is_open():
		_direct_choice = index
		return
	if hub == null or not cfg.seat_buttons or not hub.is_online():
		return
	if seat_input.change(index, pressed):
		hub.button(seat_input.name_of(index), pressed)


func _on_controller_button(action: String, hand: String, pressed: bool) -> void:
	_seat_button(SeatInput.button_of_controller(hand, action), pressed)


func _trigger_pulled() -> bool:
	return (
		(left_hand.get_is_active() and left_hand.get_float("trigger") > 0.6)
		or (right_hand.get_is_active() and right_hand.get_float("trigger") > 0.6)
	)


func _on_hub_connected(welcome: Dictionary) -> void:
	print("interactive hub: connected for seat %s (%s)" % [hub.seat, str(welcome.get("title", ""))])
	seat_input.clear()
	seat_input.set_names(welcome.get("buttons"))
	if typeof(welcome.get("prompt")) != TYPE_DICTIONARY:
		prompt_panel.clear()  # an open question follows as prompt_opened


func _on_hub_prompt(prompt: Dictionary) -> void:
	prompt_panel.show_prompt(prompt, ClockSync.local_now(), camera, cfg.prompt_distance_m)


func _on_hub_prompt_end(result: Dictionary) -> void:
	prompt_panel.end_prompt(result, ClockSync.local_now(), cfg.prompt_result_s)


func _on_hub_message(type: String, message: Dictionary) -> void:
	if type == "answered":
		prompt_panel.model.acknowledge(message)


func _on_hub_disconnected(code: int, reason: String) -> void:
	print("interactive hub: connection lost (%d %s); the film goes on" % [code, reason])
	seat_input.clear()
	prompt_panel.clear()


func _on_hub_refused(code: String, message: String) -> void:
	push_warning("interactive hub refused this player (%s): %s" % [code, message])


func _play_line() -> String:
	if hub == null:
		return "off (the 5Dx plug-in is switched off)"
	if cfg.play_url.is_empty():
		return "off (no play_url)"
	if hub.is_online():
		return "online, seat %s" % hub.seat
	return "connecting, seat %s  %s" % [hub.seat, hub.last_error()]


# ------------------------------------------------------------------ status and diagnostics
func _status_payload() -> Dictionary:
	var status := playback.status()
	status["clock_offset_s"] = client.clock.offset
	status["rtt_s"] = client.clock.rtt
	status["clock_synced"] = client.clock.is_synced()
	status["app_version"] = AppConfig.APP_VERSION
	status["cache"] = cache.summary()
	status["free_storage_bytes"] = cache.free_bytes()
	status["xr"] = xr.message
	status["reconnects"] = client.reconnect_count
	var errors: Array = []
	for e in cfg.errors:
		errors.append("config: %s" % e)
	for e in status["errors"]:
		errors.append(e)
	status["errors"] = errors.slice(maxi(0, errors.size() - 8))
	return status


func _diagnostic_lines() -> PackedStringArray:
	if not diagnostics.shown:
		return PackedStringArray()
	var info := {
		"version": AppConfig.APP_VERSION,
		"client_id": "%s, mode %s" % [cfg.client_id, cfg.mode],
		"free_bytes": cache.free_bytes(),
		"xr": xr.message,
		"play": _play_line(),
		"dome": _dome_line(),
	}
	return Diagnostics.format_lines(info, client.diagnostics(), playback.status(), cache.summary())


func _update_diagnostics_toggle(delta: float) -> void:
	var both := (
		left_hand.get_is_active()
		and right_hand.get_is_active()
		and left_hand.get_float("grip") > 0.8
		and right_hand.get_float("grip") > 0.8
	)
	if diagnostics.update_hold(both, delta, cfg.diagnostics_hold_s):
		diagnostics.toggle(camera)


## Dim text shown when nothing is playing (never during BLACK_SCREEN or playback).
func _setup_message_label() -> void:
	message_label.name = "Message"
	message_label.font_size = 36
	message_label.pixel_size = 0.004
	message_label.modulate = Color(0.55, 0.55, 0.6)
	message_label.outline_size = 0
	message_label.position = Vector3(0.0, 0.0, -4.0)
	message_label.width = 900.0
	message_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	origin.add_child(message_label)


func _update_message() -> void:
	var st := playback.state
	var wanted := not playback.black_screen and st in ["IDLE", "READY", "STOPPED", "PREPARING", "ERROR", "ENDED"]
	message_label.visible = wanted
	if not wanted:
		return
	var text := cfg.idle_message
	if not cfg.problem().is_empty():
		text = cfg.problem()
	elif not client.is_online():
		text = "%s\n\n%s - connecting to the theatre server" % [cfg.idle_message, cfg.client_id]
	elif st == "PREPARING":
		text = "%s\n\n%s - loading the programme" % [cfg.idle_message, cfg.client_id]
	message_label.text = text


# ------------------------------------------------------------------ a screen instead of a headset
## The modes flat and dome: a window (full screen on the chosen screen), no XR. A dome hides the
## pointer and looks along the dome's axis.
func _setup_screen() -> void:
	if cfg.screen >= 0 and cfg.screen < DisplayServer.get_screen_count():
		DisplayServer.window_set_current_screen(cfg.screen)
	if cfg.fullscreen:
		DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN)
	# the project runs without v-sync for the headsets (their runtime paces the frames); a screen needs it
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED)
	if cfg.mode == "dome":
		Input.mouse_mode = Input.MOUSE_MODE_HIDDEN
		camera.fov = 90.0


func _desktop_turn(degrees: float) -> void:
	if xr.active or not _looks_around():
		return
	_desktop_yaw += degrees
	_apply_desktop_look()


## A screen looks around in a 180/360 programme only; a flat programme stays in front of the camera.
func _looks_around() -> bool:
	return playback.backend != null and str(playback.backend.asset.get("projection", "flat")) != "flat"


## After a 180/360 programme, a flat one is seen straight ahead again.
func _update_desktop_look() -> void:
	if xr.active or cfg.mode != "flat" or _looks_around():
		return
	if _desktop_yaw != 0.0 or _desktop_pitch != 0.0:
		_desktop_yaw = 0.0
		_desktop_pitch = 0.0
		_apply_desktop_look()


func _apply_desktop_look() -> void:
	camera.rotation = Vector3(deg_to_rad(_desktop_pitch), deg_to_rad(_desktop_yaw), 0.0)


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


func _dome_line() -> String:
	if cfg.mode != "dome":
		return ""
	if cfg.dome_projection != "fisheye":
		return "camera view (dome_projection = view)"
	return "fisheye: dome_fov_deg %.0f, dome_tilt_deg %.0f, dome_yaw_deg %.0f" % [
		cfg.dome_fov_deg, cfg.dome_tilt_deg, cfg.dome_yaw_deg
	]
