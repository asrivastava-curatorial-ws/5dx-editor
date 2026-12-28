class_name TheatreLink
extends Node
## This player as a player of 5Dx Editor's theatre: the link to the Control Server, the films it
## publishes (downloaded in the background), and the programme it plays in step with everybody else.
## Without a key for a theatre nothing here does anything.

signal took_over  # the theatre shows something: a film of this device has to go

const ERROR_REPEAT_S := 30.0
const SHOWING := ["SCHEDULED", "PLAYING", "PAUSED"]

var cfg: AppConfig
var client: ServerClient
var cache := MediaCache.new()
var playback: PlaybackController
var xr_words := ""  # for the status messages: how the headset is reached
var _next_status := 0.0
var _reported := {}
var _running := false
var _showed := false


## factory: kind of backend -> VideoBackend. device: VideoFormat.device().
func setup(config: AppConfig, factory: Callable, device: Dictionary) -> void:
	cfg = config
	name = "TheatreLink"
	client = ServerClient.new(cfg)
	client.device = device
	playback = PlaybackController.new(cfg, client.clock, cache, factory)
	playback.device = device
	client.status_provider = playback.status
	client.connected.connect(_on_connected)
	client.disconnected.connect(_on_disconnected)
	client.message_received.connect(_on_message)
	playback.outgoing.connect(_on_outgoing)
	playback.error_raised.connect(_on_error_raised)
	if cfg.has_theatre():
		start()


func start() -> void:
	if _running:
		return
	var cache_error := cache.open(cfg.storage_dir.path_join("media"), cfg.cache_reserve_mb, cfg.keep_unlisted_media)
	if not cache_error.is_empty():
		push_error(cache_error)
	if cfg.verify_cache_on_start:
		cache.verify_all()
	_running = true
	client.start(ClockSync.local_now())


func stop() -> void:
	_running = false
	client.stop()
	playback.unload()


func is_on() -> bool:
	return _running


## The theatre's programme is what the viewer has to see now.
func is_showing() -> bool:
	return _running and (playback.state in SHOWING or playback.black_screen)


## The theatre has a programme for this player, on the screen or being prepared.
func is_busy() -> bool:
	return is_showing() or (_running and playback.state == "PREPARING")


func process(now: float, delta: float) -> void:
	if not _running:
		return
	client.process(now)
	cache.process(now)
	playback.process(now)
	var rig := playback.rig_transform(delta)
	if playback.backend != null:
		playback.backend.set_rig_transform(rig)
	if client.is_online() and now >= _next_status:
		_next_status = now + cfg.status_interval_s
		client.send("STATUS", _status_payload())
	var busy := is_busy()
	if busy and not _showed:
		took_over.emit()
	_showed = busy


func shutdown() -> void:
	if client != null:
		client.stop()
	if playback != null:
		playback.unload()
	cache.shutdown()


## What the waiting screen says ("" while there is something to see).
func waiting_words() -> String:
	var st := playback.state
	if playback.black_screen or not st in ["IDLE", "READY", "STOPPED", "PREPARING", "ERROR", "ENDED"]:
		return ""
	if not client.is_online():
		return "%s\n\n%s - connecting to the theatre server" % [cfg.idle_message, cfg.client_id]
	if st == "PREPARING":
		return "%s\n\n%s - loading the programme" % [cfg.idle_message, cfg.client_id]
	return cfg.idle_message


## One line about the link, for the player's own pages.
func state_words() -> String:
	if not _running:
		return "Not in a theatre"
	if client.is_online():
		return "Connected as %s" % cfg.client_id
	return "Looking for the theatre ..."


func _status_payload() -> Dictionary:
	var status := playback.status()
	status["clock_offset_s"] = client.clock.offset
	status["rtt_s"] = client.clock.rtt
	status["clock_synced"] = client.clock.is_synced()
	status["app_version"] = AppConfig.APP_VERSION
	status["cache"] = cache.summary()
	status["free_storage_bytes"] = cache.free_bytes()
	status["xr"] = xr_words
	status["reconnects"] = client.reconnect_count
	var errors: Array = []
	for e in cfg.errors:
		errors.append("config: %s" % e)
	for e in status["errors"]:
		errors.append(e)
	status["errors"] = errors.slice(maxi(0, errors.size() - 8))
	return status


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
