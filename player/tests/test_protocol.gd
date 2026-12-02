extends "res://tests/test_suite.gd"


func _asset(pid: int) -> Dictionary:
	return {
		"programme_id": pid, "name": "Demo", "revision": 1, "duration_s": 30.0, "projection": "360",
		"stereo": "mono", "loop": true,
		"video": {"url": "/content/v1/video/" + "a".repeat(64), "sha256": "a".repeat(64), "size": 1000,
			"filename": "demo.mp4", "container": "mp4", "width": 3840, "height": 1920},
		"motion": null,
	}


func _envelope(type: String, payload: Dictionary) -> String:
	return JSON.stringify({"protocol": "5dx/1", "type": type, "id": "x1", "ts": 1.0,
		"request_id": "r1", "payload": payload})


func test_hmac_matches_python_reference() -> void:
	var v: Dictionary = read_json("protocol_vectors.json")
	check_eq(Protocol.device_mac(v["key"], v["device_id"], v["nonce"]), v["mac"], "HMAC-SHA256 device MAC")


func test_make_message_and_full_precision_encoding() -> void:
	var msg := Protocol.make_message("TIME_SYNC", {"t0": 1762098765.123456}, null, 5.0)
	check_eq(msg["protocol"], "5dx/1", "protocol id")
	check_eq(str(msg["id"]).length(), 32, "128-bit message id")
	var back: Dictionary = JSON.parse_string(Protocol.encode(msg))
	check_near(float(back["payload"]["t0"]), 1762098765.123456, 2e-6, "microseconds survive JSON")


func test_decode_valid_messages() -> void:
	var r := Protocol.decode(_envelope("PREPARE", {"programme": _asset(3), "timeline_id": 4, "deadline_s": 120}))
	check(bool(r["ok"]), "PREPARE accepted: %s" % str(r.get("message", "")))
	check_eq(r["request_id"], "r1", "request id")
	r = Protocol.decode(_envelope("PLAY", {"programme_id": 3, "timeline_id": 4, "start_at": 100.5, "position_s": 0,
		"duration_s": 30.0, "loop": true}))
	check(bool(r["ok"]), "PLAY accepted")
	r = Protocol.decode(_envelope("SYNC", {"timeline": {"timeline_id": 4, "state": "PLAYING", "programme_id": 3,
		"epoch": 100.5, "position_s": 0, "duration_s": 30, "loop": true}, "force": false, "black_screen": false}))
	check(bool(r["ok"]), "SYNC accepted")
	r = Protocol.decode(_envelope("AUTHENTICATE", {"stage": "challenge", "nonce": "n".repeat(32),
		"algorithm": "HMAC-SHA256", "server_version": "1.0.0"}))
	check(bool(r["ok"]), "challenge accepted")


func test_decode_rejects_bad_messages() -> void:
	check_eq(Protocol.decode("{nope")["code"], "BAD_MESSAGE", "invalid JSON")
	var other := JSON.stringify({"protocol": "5dx/2", "type": "PLAY", "id": "1", "ts": 0, "payload": {}})
	check_eq(Protocol.decode(other)["code"], "UNSUPPORTED_PROTOCOL", "protocol major 2")
	check_eq(Protocol.decode(_envelope("READY", {}))["code"], "BAD_MESSAGE", "client-only type from server")
	check_eq(Protocol.decode(_envelope("PLAY", {"programme_id": 1}))["code"], "BAD_MESSAGE", "missing fields")
	var bad := _asset(1)
	bad["stereo"] = "anaglyph"
	var r := Protocol.decode(_envelope("PREPARE", {"programme": bad, "timeline_id": 1, "deadline_s": 1}))
	check(not bool(r["ok"]), "unknown stereo mode rejected")
	bad = _asset(1)
	bad["video"]["sha256"] = "XYZ"
	r = Protocol.decode(_envelope("MANIFEST", {"programmes": [bad]}))
	check(not bool(r["ok"]), "bad checksum in manifest rejected")
	r = Protocol.decode(_envelope("SYNC", {"timeline": {"timeline_id": 1, "state": "PLAYING"}}))
	check(not bool(r["ok"]), "PLAYING timeline without epoch rejected")


func test_version_compatibility() -> void:
	check(Protocol.compatible("1.0.0"), "1.0.0")
	check(Protocol.compatible("1.4.2"), "minor versions are compatible")
	check(not Protocol.compatible("2.0.0"), "major 2 incompatible")
	check(not Protocol.compatible("x"), "garbage")
