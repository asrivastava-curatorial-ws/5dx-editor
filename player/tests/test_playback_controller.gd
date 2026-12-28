extends "res://tests/test_suite.gd"
## End-to-end tests of the playback state machine with a simulated decoder and a simulated master
## clock (master = local + 1000 s). Covers: PREPARE/READY, scheduled start, drift correction by
## rate, hard resync, looping, PAUSE/RESUME at exact positions, BLACK_SCREEN, STOP, reconnection
## without restart, programme switch, stale commands, late join via SYNC, non-looping end.

const FakeBackend := preload("res://tests/fake_backend.gd")
const OFFSET := 1000.0
const SHA1 := "1111111111111111111111111111111111111111111111111111111111111111"
const SHA2 := "2222222222222222222222222222222222222222222222222222222222222222"
const SHA3 := "3333333333333333333333333333333333333333333333333333333333333333"

var cfg := AppConfig.new()
var clock := ClockSync.new()
var cache := MediaCache.new()
var fake: FakeBackend = null
var ctrl: PlaybackController
var sent: Array[Dictionary] = []
var made: Array[String] = []  # the kinds of backend that were asked for
var now := 10.0


func _setup() -> void:
	cfg.device_key = "k"
	for t0 in [1.0, 2.0, 3.0]:
		clock.add_sample(t0, t0 + OFFSET, t0 + OFFSET, t0)
	cache.open(temp_dir("pb"), 0, false)
	for sha in [SHA1, SHA2, SHA3]:
		var path := cache.dir.path_join(sha + ".ogv")
		var f := FileAccess.open(path, FileAccess.WRITE)
		f.store_buffer(sha.to_utf8_buffer())
		f.close()
		cache.entries[sha] = {"sha256": sha, "size": 64, "path": path, "fingerprint": Downloader.fingerprint(path)}
	fake = FakeBackend.new()
	ctrl = PlaybackController.new(cfg, clock, cache, _make)
	ctrl.device = {"ffmpeg": false, "android": false, "layers": false}
	ctrl.outgoing.connect(_capture)


func _make(kind: String) -> VideoBackend:
	made.append(kind)
	for link: Dictionary in fake.failed.get_connections():
		fake.failed.disconnect(link["callable"])  # the same one again, where a real player makes a new one
	fake.kind_name = kind
	return fake


func _capture(type: String, payload: Dictionary, rid: Variant) -> void:
	sent.append({"type": type, "payload": payload, "request_id": rid})


func cleanup() -> void:
	if fake != null:
		fake.free()
		fake = null


func _asset(pid: int, sha: String, duration: float, loop: bool) -> Dictionary:
	return {
		"programme_id": pid, "name": "Programme %d" % pid, "revision": 1, "duration_s": duration,
		"projection": "360", "stereo": "ou", "loop": loop,
		"video": {"url": "/content/v1/video/" + sha, "sha256": sha, "size": 64, "filename": "p%d.ogv" % pid,
			"container": "ogv", "width": 2048, "height": 2048},
		"motion": null,
	}


func _master() -> float:
	return now + OFFSET


func _send(type: String, payload: Dictionary, rid: Variant = null) -> void:
	ctrl.handle_message(type, payload, rid, now)


func _run(seconds: float, step: float = 0.02) -> void:
	var end := now + seconds
	while now < end - 1e-9:
		now += step
		fake.now = now
		ctrl.process(now)


func _last(type: String) -> Dictionary:
	for i in range(sent.size() - 1, -1, -1):
		if str(sent[i]["type"]) == type:
			return sent[i]
	return {}


func _drift() -> float:
	return Timeline.circular_difference(fake.get_position(), ctrl.timeline.position_at(_master()), fake.get_duration())


func test_full_show_cycle() -> void:
	_setup()
	fake.now = now
	_send("MANIFEST", {"programmes": [_asset(1, SHA1, 30.0, true), _asset(2, SHA2, 20.0, true)]})
	_send("PREPARE", {"programme": _asset(1, SHA1, 30.0, true), "timeline_id": 1, "deadline_s": 120}, "req-1")
	_run(0.1)
	var ready := _last("READY")
	check(not ready.is_empty(), "READY sent")
	check(bool(ready["payload"]["ok"]), "READY ok")
	check_eq(ready["request_id"], "req-1", "READY carries the PREPARE request id")
	check_eq(int(ready["payload"]["timeline_id"]), 1, "READY timeline id")
	check_eq(ctrl.state, "READY", "state READY")

	# scheduled start, 5 s ahead on the master clock
	var start_at := _master() + 5.0
	_send("PLAY", {"programme_id": 1, "timeline_id": 1, "start_at": start_at, "position_s": 0, "duration_s": 30.0,
		"loop": true}, "req-2")
	_run(2.0)
	check_eq(ctrl.state, "SCHEDULED", "waiting for start_at")
	check(not fake.playing and not fake.visible_video, "not playing / black before the start")
	_run(3.1)
	check(fake.playing, "started")
	check_eq(ctrl.start_count, 1, "started once (no pause/play toggling in the start window)")
	check_eq(ctrl.state, "PLAYING", "PLAYING")
	check(fake.visible_video, "visible while playing")
	check(absf(_drift()) < 0.02, "on time at the start (drift %.4f)" % _drift())

	# small drift -> rate correction, no seek
	_run(2.0)
	var seeks := fake.seeks
	fake.jump(0.06)
	_run(0.6)
	check(fake.rate < 1.0, "ahead -> slowed down (rate %.4f)" % fake.rate)
	check_eq(fake.seeks, seeks, "no seek for 60 ms")
	_run(10.0)
	check(absf(_drift()) < 0.015, "drift corrected by rate (%.4f)" % _drift())

	# large drift -> controlled hard resync
	fake.jump(1.5)
	_run(1.5)
	check_eq(fake.seeks, seeks + 1, "one hard resync")
	_run(1.0)
	check(absf(_drift()) < 0.03, "back in sync after resync (%.4f)" % _drift())

	# loop point passes without a resync
	var loops_before := ctrl.timeline.loop_count(_master())
	_run(16.0)
	check(ctrl.timeline.loop_count(_master()) > loops_before, "looped")
	check_eq(fake.seeks, seeks + 1, "no seek at the loop point")
	check(absf(_drift()) < 0.03, "in sync after the loop (%.4f)" % _drift())

	# PAUSE lands on the exact position
	var pause_at := _master() + 0.5
	var pause_pos := ctrl.timeline.position_at(pause_at)
	_send("PAUSE", {"programme_id": 1, "timeline_id": 2, "pause_at": pause_at, "position_s": pause_pos}, "req-3")
	_run(0.3)
	check(fake.playing, "still playing before pause_at")
	_run(0.4)
	check_eq(ctrl.state, "PAUSED", "PAUSED")
	check(not fake.playing, "decoder paused")
	check_near(fake.get_position(), pause_pos, 0.001, "paused exactly at the server position")
	_run(2.0)
	check_near(fake.get_position(), pause_pos, 0.001, "stays paused")

	# RESUME from the same position at resume_at
	var resume_at := _master() + 1.0
	_send("RESUME", {"programme_id": 1, "timeline_id": 3, "resume_at": resume_at, "position_s": pause_pos}, "req-4")
	_run(0.8)
	check(not fake.playing, "not before resume_at")
	_run(1.5)
	check(fake.playing, "resumed")
	check(absf(_drift()) < 0.03, "resumed in sync (%.4f)" % _drift())

	# BLACK SCREEN keeps the programme running
	_send("BLACK_SCREEN", {"enabled": true})
	_run(0.5)
	check(fake.playing and not fake.visible_video, "black but still playing")
	check_near(fake.volume, 0.0, 1e-9, "muted")
	_send("BLACK_SCREEN", {"enabled": false})
	_run(0.1)
	check(fake.visible_video, "picture back")

	# reconnection: server re-sends MANIFEST + PREPARE of the running programme -> no reload/restart
	var opened := fake.opened
	var seeks_before := fake.seeks
	sent.clear()
	_send("MANIFEST", {"programmes": [_asset(1, SHA1, 30.0, true), _asset(2, SHA2, 20.0, true)]})
	_send("PREPARE", {"programme": _asset(1, SHA1, 30.0, true), "timeline_id": 3, "deadline_s": 120}, "req-5")
	_run(0.1)
	check(bool(_last("READY")["payload"]["ok"]), "immediate READY after reconnect")
	check_eq(fake.opened, opened, "video not reopened")
	var tl := ctrl.timeline.to_dict()
	_send("SYNC", {"timeline": tl, "force": false, "black_screen": false})
	_run(1.0)
	check_eq(fake.seeks, seeks_before, "same timeline: no seek, no restart")
	check(fake.playing, "still playing")

	# stale command ignored
	_send("PLAY", {"programme_id": 2, "timeline_id": 2, "start_at": _master(), "duration_s": 20.0, "loop": true})
	check_eq(ctrl.timeline.timeline_id, 3, "older timeline id ignored")

	# STOP at stop_at
	_send("STOP", {"programme_id": 1, "timeline_id": 4, "stop_at": _master() + 0.1}, "req-6")
	_run(0.3)
	check_eq(ctrl.state, "STOPPED", "STOPPED")
	check(not fake.playing and not fake.visible_video, "stopped and black")

	# switch to programme 2 (the server sends PREPARE, waits for READY, then PLAY)
	_send("PREPARE", {"programme": _asset(2, SHA2, 20.0, true), "timeline_id": 5, "deadline_s": 120}, "req-7")
	_run(0.1)
	check(bool(_last("READY")["payload"]["ok"]), "programme 2 ready")
	check_eq(int(_last("READY")["payload"]["programme_id"]), 2, "READY for programme 2")
	check_eq(fake.opened, opened + 1, "programme 2 loaded")
	_send("PLAY", {"programme_id": 2, "timeline_id": 5, "start_at": _master() + 3.0, "duration_s": 20.0, "loop": true})
	_run(3.5)
	check_eq(ctrl.state, "PLAYING", "programme 2 playing")
	check_eq(ctrl.status()["programme_id"], 2, "status programme id")
	_run(25.0)
	check(absf(_drift()) < 0.03, "programme 2 looped in sync (%.4f)" % _drift())
	check(ctrl.status()["drift_s"] != null, "drift reported while playing")
	cleanup()


func test_late_join_via_sync_and_end_of_programme() -> void:
	_setup()
	fake.now = now
	_send("MANIFEST", {"programmes": [_asset(1, SHA1, 30.0, true), _asset(3, SHA3, 5.0, false)]})
	# the device connects 12 s into programme 1: the server only sends SYNC
	var tl := {"timeline_id": 7, "state": "PLAYING", "programme_id": 1, "epoch": _master() - 12.0,
		"position_s": 0.0, "duration_s": 30.0, "loop": true, "start_at": _master() - 12.0}
	_send("SYNC", {"timeline": tl, "force": false, "black_screen": false})
	_run(1.0)
	check(not _last("READY").is_empty(), "self-initiated READY")
	check(_last("READY")["request_id"] == null, "no request id for a self-initiated READY")
	check(fake.playing, "joined")
	_run(2.0)
	check(absf(_drift()) < 0.03, "late joiner in sync (%.4f)" % _drift())

	# non-looping programme ends and stays ended
	_send("PREPARE", {"programme": _asset(3, SHA3, 5.0, false), "timeline_id": 8, "deadline_s": 120})
	_run(0.1)
	_send("PLAY", {"programme_id": 3, "timeline_id": 8, "start_at": _master() + 1.0, "duration_s": 5.0, "loop": false})
	_run(4.0)
	check_eq(ctrl.state, "PLAYING", "short programme playing")
	_run(3.0)
	check_eq(ctrl.state, "ENDED", "ended")
	check(not fake.playing, "decoder stopped at the end")
	cleanup()


func test_prepare_failure_is_reported() -> void:
	_setup()
	fake.now = now
	var missing := "f".repeat(64)
	var asset := _asset(9, missing, 10.0, true)
	_send("PREPARE", {"programme": asset, "timeline_id": 1, "deadline_s": 0.5}, "req-9")
	_run(1.0)
	var ready := _last("READY")
	check(not ready.is_empty() and not bool(ready["payload"]["ok"]), "READY ok=false after the deadline")
	check(str(ready["payload"]["detail"]).contains("deadline"), "explains why")
	var mp4 := _asset(10, SHA1, 10.0, true)
	mp4["video"]["container"] = "mp4"
	_send("PREPARE", {"programme": mp4, "timeline_id": 2, "deadline_s": 10}, "req-10")
	_run(0.1)
	ready = _last("READY")
	check(not bool(ready["payload"]["ok"]), "mp4 refused by a PC without FFmpeg")
	check(str(ready["payload"]["detail"]).contains("FFmpeg program"), "tells the operator what is missing")
	cleanup()


func test_the_next_way_to_play_is_tried() -> void:
	_setup()
	fake.now = now
	ctrl.device = {"ffmpeg": false, "android": true, "layers": true}
	fake.refuses = ["texture"]
	var mono := _asset(1, SHA1, 30.0, true)
	mono["stereo"] = "mono"
	mono["video"]["container"] = "mp4"
	_send("PREPARE", {"programme": mono, "timeline_id": 1, "deadline_s": 10}, "req-1")
	_run(0.1)
	check_eq(made, ["texture", "compositor"], "the headset's second way after the first one failed")
	check(bool(_last("READY")["payload"]["ok"]), "and that one is ready")
	made.clear()
	var stereo := _asset(2, SHA2, 30.0, true)
	stereo["video"]["container"] = "mp4"
	_send("PREPARE", {"programme": stereo, "timeline_id": 2, "deadline_s": 10}, "req-2")
	_run(0.1)
	check(not bool(_last("READY")["payload"]["ok"]), "a 3D film has only the first way")
	check(str(_last("READY")["payload"]["detail"]).contains("does not like"), "the reason is passed on")
	cleanup()
