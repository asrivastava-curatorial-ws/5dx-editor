class_name Protocol
extends RefCounted
## 5dx/1 control protocol, player side. Specification: PROTOCOL.md (same document in
## every product package); machine-readable schema: protocol/5dx-protocol-1.0.0.schema.json.
## Every WebSocket text frame is one JSON envelope:
##   {"protocol": "5dx/1", "type": "PLAY", "id": "<hex>", "ts": <sender clock seconds>,
##    "request_id": "<hex>" or null, "payload": {...}}

const PROTOCOL_ID := "5dx/1"
const PROTOCOL_VERSION := "1.0.0"
const DEVICE_TYPE := "vr_player"

const CLIENT_TYPES := ["REGISTER", "AUTHENTICATE", "HEARTBEAT", "TIME_SYNC", "READY", "SYNC", "STATUS", "ERROR"]
const SERVER_TYPES := [
	"AUTHENTICATE", "HEARTBEAT", "TIME_SYNC", "MANIFEST", "PREPARE", "PLAY", "PAUSE", "RESUME",
	"STOP", "RESTART", "SYNC", "BLACK_SCREEN", "ERROR",
]
## Required payload fields (and JSON types) of the messages the player receives.
## TYPE_FLOAT accepts any JSON number.
const REQUIRED := {
	"HEARTBEAT": {"server_time": TYPE_FLOAT},
	"TIME_SYNC": {"t0": TYPE_FLOAT, "t1": TYPE_FLOAT, "t2": TYPE_FLOAT},
	"MANIFEST": {"programmes": TYPE_ARRAY},
	"PREPARE": {"programme": TYPE_DICTIONARY, "timeline_id": TYPE_FLOAT, "deadline_s": TYPE_FLOAT},
	"PLAY": {"programme_id": TYPE_FLOAT, "timeline_id": TYPE_FLOAT, "start_at": TYPE_FLOAT, "duration_s": TYPE_FLOAT},
	"RESTART": {"programme_id": TYPE_FLOAT, "timeline_id": TYPE_FLOAT, "start_at": TYPE_FLOAT, "duration_s": TYPE_FLOAT},
	"PAUSE": {"programme_id": TYPE_FLOAT, "timeline_id": TYPE_FLOAT, "pause_at": TYPE_FLOAT, "position_s": TYPE_FLOAT},
	"RESUME": {"programme_id": TYPE_FLOAT, "timeline_id": TYPE_FLOAT, "resume_at": TYPE_FLOAT, "position_s": TYPE_FLOAT},
	"STOP": {"timeline_id": TYPE_FLOAT, "stop_at": TYPE_FLOAT},
	"SYNC": {"timeline": TYPE_DICTIONARY},
	"BLACK_SCREEN": {"enabled": TYPE_BOOL},
	"ERROR": {"code": TYPE_STRING},
}
const ASSET_FIELDS := ["programme_id", "name", "duration_s", "projection", "stereo", "video"]
const SHA256_PATTERN := "^[0-9a-f]{64}$"
const TIMELINE_STATES := ["IDLE", "PREPARING", "PLAYING", "PAUSED", "STOPPED"]


static func new_id() -> String:
	return Crypto.new().generate_random_bytes(16).hex_encode()


static func make_message(type: String, payload: Dictionary, request_id: Variant = null, ts: float = -1.0) -> Dictionary:
	assert(type in CLIENT_TYPES, "not a client message type: %s" % type)
	return {
		"protocol": PROTOCOL_ID,
		"type": type,
		"id": new_id(),
		"ts": ts if ts >= 0.0 else Time.get_ticks_usec() / 1e6,
		"request_id": request_id,
		"payload": payload,
	}


## Serialises with full float precision (master-clock times are ~1e9 s and need microseconds).
static func encode(message: Dictionary) -> String:
	return JSON.stringify(message, "", false, true)


## Parses and validates a server message.
## Returns {"ok": true, "type", "payload", "request_id", "envelope"} or {"ok": false, "code", "message"}.
static func decode(text: String) -> Dictionary:
	var parsed: Variant = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		return _err("BAD_MESSAGE", "invalid JSON")
	var env: Dictionary = parsed
	var proto: Variant = env.get("protocol")
	if typeof(proto) != TYPE_STRING or not str(proto).begins_with("5dx/"):
		return _err("UNSUPPORTED_PROTOCOL", "unknown protocol")
	if str(proto) != PROTOCOL_ID:
		return _err("UNSUPPORTED_PROTOCOL", "protocol %s not supported (need %s)" % [proto, PROTOCOL_ID])
	var type: Variant = env.get("type")
	if typeof(type) != TYPE_STRING or not str(type) in SERVER_TYPES:
		return _err("BAD_MESSAGE", "unexpected message type %s" % str(type))
	var payload: Variant = env.get("payload", {})
	if typeof(payload) != TYPE_DICTIONARY:
		return _err("BAD_MESSAGE", "payload must be an object")
	var problem := validate_payload(str(type), payload)
	if not problem.is_empty():
		return _err("BAD_MESSAGE", "%s: %s" % [type, problem])
	var request_id: Variant = env.get("request_id")
	if typeof(request_id) != TYPE_STRING:
		request_id = null
	return {"ok": true, "type": str(type), "payload": payload, "request_id": request_id, "envelope": env}


static func validate_payload(type: String, payload: Dictionary) -> String:
	var required: Dictionary = REQUIRED.get(type, {})
	for field in required.keys():
		if not payload.has(field):
			return "missing field '%s'" % field
		var want: int = required[field]
		var got := typeof(payload[field])
		if want == TYPE_FLOAT and (got == TYPE_FLOAT or got == TYPE_INT):
			continue
		if got != want:
			return "field '%s' has the wrong type" % field
	match type:
		"PREPARE":
			return validate_asset(payload["programme"])
		"MANIFEST":
			for item in payload["programmes"]:
				if typeof(item) != TYPE_DICTIONARY:
					return "manifest entries must be objects"
				var problem := validate_asset(item)
				if not problem.is_empty():
					return problem
		"SYNC":
			return validate_timeline(payload["timeline"])
		"AUTHENTICATE":
			var stage := str(payload.get("stage", ""))
			if stage == "challenge":
				if typeof(payload.get("nonce")) != TYPE_STRING:
					return "challenge without nonce"
			elif stage == "result":
				for field in ["content_token", "session_id"]:
					if typeof(payload.get(field)) != TYPE_STRING:
						return "result without %s" % field
				if not _is_number(payload.get("server_time")):
					return "result without server_time"
			else:
				return "unknown authentication stage '%s'" % stage
	return ""


static func validate_asset(asset: Dictionary) -> String:
	for field in ASSET_FIELDS:
		if not asset.has(field):
			return "programme asset missing '%s'" % field
	if not _is_number(asset["programme_id"]) or not _is_number(asset["duration_s"]):
		return "programme_id and duration_s must be numbers"
	if float(asset["duration_s"]) <= 0.0:
		return "programme duration must be positive"
	if not str(asset["projection"]) in VideoFormat.PROJECTIONS:
		return "unknown projection '%s'" % str(asset["projection"])
	if not str(asset["stereo"]) in VideoFormat.STEREO_MODES:
		return "unknown stereo mode '%s'" % str(asset["stereo"])
	var problem := validate_asset_ref(asset["video"], "video")
	if not problem.is_empty():
		return problem
	var motion: Variant = asset.get("motion")
	if motion != null:
		return validate_asset_ref(motion, "motion")
	return ""


static func validate_asset_ref(ref: Variant, label: String) -> String:
	if typeof(ref) != TYPE_DICTIONARY:
		return "%s must be an object" % label
	var d: Dictionary = ref
	for field in ["url", "sha256", "size"]:
		if not d.has(field):
			return "%s missing '%s'" % [label, field]
	var re := RegEx.new()
	re.compile(SHA256_PATTERN)
	if re.search(str(d["sha256"])) == null:
		return "%s sha256 is not 64 lowercase hex digits" % label
	if not _is_number(d["size"]) or int(d["size"]) < 0:
		return "%s size must be a non-negative number" % label
	if not str(d["url"]).begins_with("/") and not str(d["url"]).begins_with("http"):
		return "%s url must be absolute" % label
	return ""


static func validate_timeline(tl: Dictionary) -> String:
	if not str(tl.get("state", "")) in TIMELINE_STATES:
		return "timeline state '%s' unknown" % str(tl.get("state", ""))
	if not _is_number(tl.get("timeline_id", 0)):
		return "timeline_id must be a number"
	if str(tl.get("state")) == "PLAYING" and not _is_number(tl.get("epoch")):
		return "PLAYING timeline without epoch"
	return ""


## Same major version => compatible (semantic versioning).
static func compatible(version: String) -> bool:
	var major := version.get_slice(".", 0)
	return major.is_valid_int() and int(major) == 1


## HMAC-SHA256(device_key, "5dx/1|<device_id>|<nonce>") as lowercase hex.
static func device_mac(device_key: String, device_id: String, nonce: String) -> String:
	var ctx := HMACContext.new()
	ctx.start(HashingContext.HASH_SHA256, device_key.to_utf8_buffer())
	ctx.update(("%s|%s|%s" % [PROTOCOL_ID, device_id, nonce]).to_utf8_buffer())
	return ctx.finish().hex_encode()


static func _is_number(value: Variant) -> bool:
	return typeof(value) == TYPE_INT or typeof(value) == TYPE_FLOAT


static func _err(code: String, message: String) -> Dictionary:
	return {"ok": false, "code": code, "message": message}
