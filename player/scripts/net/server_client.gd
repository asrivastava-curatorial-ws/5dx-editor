class_name ServerClient
extends RefCounted
## WebSocket link to the Control Server (5dx/1, PROTOCOL.md).
##
## REGISTER -> AUTHENTICATE challenge -> HMAC response -> AUTHENTICATE result (content token), then
## heartbeats, TIME_SYNC (burst of 8, then every time_sync_interval_s) and server commands.
## The link is supervised: no message from the server for offline_timeout + heartbeat interval =>
## the socket is dropped and re-opened with exponential back-off (1 s .. 10 s). Playback is not
## touched by connection loss; the PlaybackController keeps the local timeline running.

signal connected(auth: Dictionary)
signal disconnected(code: int, reason: String)
signal message_received(type: String, payload: Dictionary, request_id: Variant)
signal protocol_error(message: String)

enum Phase { DISCONNECTED, CONNECTING, REGISTERING, AUTHENTICATING, ONLINE }

const PHASE_NAMES := ["DISCONNECTED", "CONNECTING", "REGISTERING", "AUTHENTICATING", "ONLINE"]
const CONNECT_TIMEOUT_S := 6.0
const HANDSHAKE_TIMEOUT_S := 10.0
const BURST_SAMPLES := 8
const BURST_SPACING_S := 0.05
const MAX_BACKOFF_S := 10.0
const AUTH_BACKOFF_S := 15.0
const INBOUND_BUFFER := 8 * 1024 * 1024

var cfg: AppConfig
var clock := ClockSync.new()
var phase := Phase.DISCONNECTED
var content_token := ""
var session_id := ""
var server_version := ""
var heartbeat_interval_s := 1.0
var offline_timeout_s := 5.0
var connect_count := 0
var reconnect_count := 0
var messages_in := 0
var messages_out := 0
var last_error := ""
var last_close_code := 0
var status_provider: Callable
var _ws: WebSocketPeer = null
var _started_at := 0.0
var _phase_deadline := 0.0
var _next_attempt := 0.0
var _backoff := 1.0
var _last_rx := 0.0
var _next_heartbeat := 0.0
var _next_time_sync := 0.0
var _burst_left := 0
var _auth_sent_at := 0.0
var _running := false


func _init(config: AppConfig) -> void:
	cfg = config


func start(now: float) -> void:
	_running = true
	_started_at = now
	_next_attempt = now


func stop() -> void:
	_running = false
	if _ws != null:
		_ws.close(1000, "player shutting down")
	phase = Phase.DISCONNECTED


func phase_name() -> String:
	return PHASE_NAMES[phase]


func is_online() -> bool:
	return phase == Phase.ONLINE


## Sends a client message; returns false when the link is not open.
func send(type: String, payload: Dictionary, request_id: Variant = null) -> bool:
	if _ws == null or _ws.get_ready_state() != WebSocketPeer.STATE_OPEN:
		return false
	if phase != Phase.ONLINE and not type in ["REGISTER", "AUTHENTICATE"]:
		return false
	var text := Protocol.encode(Protocol.make_message(type, payload, request_id, ClockSync.local_now()))
	if _ws.send_text(text) != OK:
		return false
	messages_out += 1
	return true


## Requests an immediate clock re-estimation (after reconnect or operator SYNC ALL).
func time_sync_burst() -> void:
	_burst_left = BURST_SAMPLES
	_next_time_sync = 0.0


## Drives the connection; call every frame with ClockSync.local_now().
func process(now: float) -> void:
	if not _running:
		return
	if _ws == null:
		if now >= _next_attempt:
			_open(now)
		return
	_ws.poll()
	var ready_state := _ws.get_ready_state()
	if ready_state == WebSocketPeer.STATE_CLOSED:
		_closed(now, _ws.get_close_code(), _ws.get_close_reason())
		return
	if phase == Phase.CONNECTING:
		if ready_state == WebSocketPeer.STATE_OPEN:
			_register(now)
		elif now > _phase_deadline:
			_drop(now, "connection timeout")
		return
	while _ws.get_available_packet_count() > 0:
		var packet := _ws.get_packet()
		_last_rx = now
		messages_in += 1
		_handle(packet.get_string_from_utf8(), now)
		if _ws == null:
			return
	if phase in [Phase.REGISTERING, Phase.AUTHENTICATING] and now > _phase_deadline:
		_drop(now, "handshake timeout")
		return
	if phase == Phase.ONLINE:
		_online_tasks(now)


func _open(now: float) -> void:
	_ws = WebSocketPeer.new()
	_ws.inbound_buffer_size = INBOUND_BUFFER
	_ws.max_queued_packets = 4096
	var err := _ws.connect_to_url(cfg.server_url)
	if err != OK:
		_ws = null
		last_error = "cannot connect to %s (error %d)" % [cfg.server_url, err]
		_schedule_retry(now, _backoff)
		return
	phase = Phase.CONNECTING
	_phase_deadline = now + CONNECT_TIMEOUT_S


func _register(now: float) -> void:
	phase = Phase.REGISTERING
	_phase_deadline = now + HANDSHAKE_TIMEOUT_S
	_last_rx = now
	send("REGISTER", {
		"device_id": cfg.client_id,
		"device_type": Protocol.DEVICE_TYPE,
		"app_version": AppConfig.APP_VERSION,
		"protocol_version": Protocol.PROTOCOL_VERSION,
		"capabilities": _capabilities(),
		"hardware": _hardware(),
	})


func _capabilities() -> Dictionary:
	var compositor := CompositorBackend.available()
	var layouts: Array[String] = []
	for layout in VideoFormat.all_layouts():
		layouts.append("%s/%s" % [layout["projection"], layout["stereo"]])
	return {
		"backends": ["builtin", "compositor"] if compositor else ["builtin"],
		"builtin_containers": VideoFormat.builtin_containers(),
		"compositor_containers": VideoFormat.COMPOSITOR_CONTAINERS if compositor else [],
		"layouts": layouts,
		"mode": cfg.mode,
		"ffmpeg": VideoFormat.ffmpeg_available,
		"motion_compensation": cfg.motion_compensation,
		"motion_format": "1.0",
	}


func _hardware() -> Dictionary:
	var version: Dictionary = Engine.get_version_info()
	return {
		"os": OS.get_name(),
		"model": OS.get_model_name(),
		"engine": str(version.get("string", "")),
		"xr_runtime": XRSetup.runtime_name(),
		"renderer": RenderingServer.get_current_rendering_driver_name(),
	}


func _handle(text: String, now: float) -> void:
	var msg := Protocol.decode(text)
	if not bool(msg["ok"]):
		last_error = "%s: %s" % [msg["code"], msg["message"]]
		protocol_error.emit(last_error)
		if phase == Phase.ONLINE:
			send("ERROR", {"code": str(msg["code"]), "message": str(msg["message"]).left(1000), "fatal": false})
		return
	var type := str(msg["type"])
	var payload: Dictionary = msg["payload"]
	match type:
		"AUTHENTICATE":
			_on_authenticate(payload, now)
		"TIME_SYNC":
			clock.add_sample(float(payload["t0"]), float(payload["t1"]), float(payload["t2"]), now)
		"HEARTBEAT":
			pass
		"ERROR":
			last_error = "%s: %s" % [str(payload.get("code", "")), str(payload.get("message", ""))]
			if phase != Phase.ONLINE:
				var code := str(payload.get("code", ""))
				var backoff := AUTH_BACKOFF_S if code in ["AUTH_FAILED", "DEVICE_DISABLED"] else _backoff
				_drop(now, last_error, backoff)
				return
			message_received.emit(type, payload, msg["request_id"])
		_:
			if phase == Phase.ONLINE:
				message_received.emit(type, payload, msg["request_id"])


func _on_authenticate(payload: Dictionary, now: float) -> void:
	var stage := str(payload["stage"])
	if stage == "challenge" and phase == Phase.REGISTERING:
		if not Protocol.compatible(str(payload.get("protocol_version", "1.0.0"))):
			_drop(now, "server protocol %s is incompatible" % str(payload.get("protocol_version")), AUTH_BACKOFF_S)
			return
		var nonce := str(payload["nonce"])
		phase = Phase.AUTHENTICATING
		_auth_sent_at = now
		send("AUTHENTICATE", {
			"stage": "response",
			"device_id": cfg.client_id,
			"nonce": nonce,
			"mac": Protocol.device_mac(cfg.device_key, cfg.client_id, nonce),
		})
	elif stage == "result" and phase == Phase.AUTHENTICATING:
		content_token = str(payload["content_token"])
		session_id = str(payload["session_id"])
		server_version = str(payload.get("server_version", ""))
		heartbeat_interval_s = clampf(float(payload.get("heartbeat_interval_s", 1.0)), 0.2, 30.0)
		offline_timeout_s = clampf(float(payload.get("offline_timeout_s", 5.0)), 1.0, 120.0)
		# the result is itself a time sample: server_time lies between our response and its arrival
		var server_time := float(payload["server_time"])
		if not clock.is_synced():
			clock.add_sample(_auth_sent_at, server_time, server_time, now)
		phase = Phase.ONLINE
		connect_count += 1
		if connect_count > 1:
			reconnect_count += 1
		_backoff = 1.0
		last_error = ""
		_next_heartbeat = now
		time_sync_burst()
		connected.emit(payload)
	else:
		_drop(now, "unexpected AUTHENTICATE %s" % stage)


func _online_tasks(now: float) -> void:
	if now - _last_rx > offline_timeout_s + heartbeat_interval_s:
		_drop(now, "no message from the server for %.1f s" % (now - _last_rx))
		return
	if now >= _next_heartbeat:
		_next_heartbeat = now + heartbeat_interval_s
		var status: Dictionary = status_provider.call() if status_provider.is_valid() else {}
		send("HEARTBEAT", {
			"state": str(status.get("state", "UNKNOWN")).left(32),
			"programme_id": status.get("programme_id"),
			"uptime_s": snappedf(now - _started_at, 0.1),
		})
	if now >= _next_time_sync:
		send("TIME_SYNC", {"t0": ClockSync.local_now()})
		if _burst_left > 0:
			_burst_left -= 1
			_next_time_sync = now + BURST_SPACING_S
		else:
			_next_time_sync = now + cfg.time_sync_interval_s


func _drop(now: float, reason: String, backoff: float = -1.0) -> void:
	last_error = reason
	if _ws != null:
		_ws.close(1000, reason.left(120))
	_ws = null
	var was_online := phase == Phase.ONLINE
	phase = Phase.DISCONNECTED
	_schedule_retry(now, backoff if backoff > 0.0 else _backoff)
	if was_online:
		disconnected.emit(0, reason)


func _closed(now: float, code: int, reason: String) -> void:
	last_close_code = code
	var was_online := phase == Phase.ONLINE
	_ws = null
	phase = Phase.DISCONNECTED
	var backoff := _backoff
	match code:
		4401, 4403:
			backoff = AUTH_BACKOFF_S
			last_error = "server rejected this device (code %d): check client_id/device_key" % code
		4409:
			last_error = "another connection with client id %s replaced this one" % cfg.client_id
		_:
			if last_error.is_empty() or was_online:
				last_error = "connection closed (code %d %s)" % [code, reason]
	_schedule_retry(now, backoff)
	if was_online:
		disconnected.emit(code, reason)


func _schedule_retry(now: float, delay: float) -> void:
	_next_attempt = now + delay
	_backoff = minf(maxf(_backoff, 1.0) * 2.0, MAX_BACKOFF_S)


func diagnostics() -> Dictionary:
	return {
		"phase": phase_name(),
		"url": cfg.server_url,
		"server_version": server_version,
		"offset_s": clock.offset,
		"rtt_s": clock.rtt,
		"drift_ppm": clock.drift * 1e6,
		"samples": clock.sample_count(),
		"connects": connect_count,
		"reconnects": reconnect_count,
		"last_error": last_error,
	}
