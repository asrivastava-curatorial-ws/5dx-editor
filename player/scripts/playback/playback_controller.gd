class_name PlaybackController
extends RefCounted
## Programme state machine of 5Dx Player.
##
## The Control Server owns one timeline for the whole theatre. This controller keeps a local copy
## and continuously steers the video backend towards it:
## * PREPARE: make sure the programme's media is cached and verified, load it, answer READY.
## * PLAY/RESTART/RESUME: the timeline gets an epoch and a start_at in the future; the player waits
##   cued and starts exactly at start_at on the shared master clock (never "play on receipt").
## * PAUSE/STOP: take effect at pause_at/stop_at (scheduled), PAUSE lands on the exact position.
## * SYNC: authoritative state from the server (late join, reconnect, operator SYNC ALL).
## * While playing: drift = video position - timeline position; corrected by playback rate first,
##   by a controlled seek beyond the hard threshold (SyncController).
## * Network loss: nothing stops - the local timeline and clock estimate keep the programme running
##   and looping; after reconnection the server state is applied without restarting.

signal outgoing(type: String, payload: Dictionary, request_id: Variant)
signal error_raised(code: String, message: String)

const SAMPLE_INTERVAL_S := 0.1
const CUE_TOLERANCE_S := 0.001
const START_TOLERANCE_S := 0.08
const END_GUARD_S := 0.25
const MAX_ERRORS := 20
const START_RETRY_S := 1.0
const DEFAULT_PREPARE_DEADLINE_S := 120.0

var cfg: AppConfig
var clock: ClockSync
var cache: MediaCache
var sync := SyncController.new()
var timeline := Timeline.new()
var state := "IDLE"
var black_screen := false
var programmes := {}  # programme_id -> programme asset (MANIFEST / PREPARE)
var backend: VideoBackend = null
var loaded := {}  # {"programme_id", "video_sha256", "motion_sha256", "filename", "revision", "name"}
var motion: MotionTrack = null
var position_s := 0.0
var expected_s := 0.0
var motion_position_s := 0.0
var motion_engagement := 0.0
var errors: PackedStringArray = []
var last_request_id: Variant = null
var max_timeline_id := -1
var device := {}  # what this device plays films with: VideoFormat.device()
var start_count := 0
var _factory: Callable
var _prepare_failed := false
var _prepare := {}
var _untried: Array[String] = []  # backends still to be tried for the programme being prepared
var _pending: Array[Dictionary] = []
var _next_sample := 0.0
var _cue_target := -1.0
var _last_start := -1e9
var _now := 0.0
var _master := 0.0
var _visible_wanted := false


func _init(config: AppConfig, clock_sync: ClockSync, media_cache: MediaCache, backend_factory: Callable) -> void:
	cfg = config
	clock = clock_sync
	cache = media_cache
	_factory = backend_factory
	sync.configure(cfg)


# ------------------------------------------------------------------ messages from the server

func handle_message(type: String, payload: Dictionary, request_id: Variant, now: float) -> void:
	_now = now
	if request_id != null:
		last_request_id = request_id
	match type:
		"MANIFEST":
			_on_manifest(payload)
		"PREPARE":
			_on_prepare(payload, request_id, now)
		"PLAY", "RESTART":
			_on_play(payload, now)
		"PAUSE":
			_on_pause(payload)
		"RESUME":
			_on_resume(payload, now)
		"STOP":
			_on_stop(payload)
		"SYNC":
			_on_sync(payload, now)
		"BLACK_SCREEN":
			black_screen = bool(payload["enabled"])
		"ERROR":
			_add_error("server: %s %s" % [str(payload.get("code", "")), str(payload.get("message", ""))], "")


func _on_manifest(payload: Dictionary) -> void:
	var list: Array = payload["programmes"]
	for item in list:
		var asset: Dictionary = item
		programmes[int(asset["programme_id"])] = asset
	cache.set_manifest(list, cfg.motion_compensation, cfg.prefetch_all)


func _on_prepare(payload: Dictionary, request_id: Variant, now: float) -> void:
	var asset: Dictionary = payload["programme"]
	programmes[int(asset["programme_id"])] = asset
	var tid := int(payload["timeline_id"])
	if tid < max_timeline_id:
		return  # superseded by a newer command
	_begin_prepare(asset, tid, request_id, now + float(payload["deadline_s"]))


func _on_play(p: Dictionary, now: float) -> void:
	var tid := int(p["timeline_id"])
	if tid < max_timeline_id:
		return
	_accept(tid)
	var start_at := float(p["start_at"])
	var position := float(p.get("position_s", 0.0))
	timeline = Timeline.playing(
		tid, int(p["programme_id"]), start_at - position, start_at, float(p["duration_s"]), bool(p.get("loop", true))
	)
	_cue_target = -1.0
	sync.reset()
	_ensure_programme(timeline.programme_id, tid, now)


func _on_pause(p: Dictionary) -> void:
	var tid := int(p["timeline_id"])
	if tid < max_timeline_id:
		return
	_accept(tid)
	var tl := Timeline.frozen(
		tid, "PAUSED", int(p["programme_id"]), float(p["position_s"]), timeline.duration_s, timeline.loop
	)
	_schedule(float(p["pause_at"]), tl)


func _on_resume(p: Dictionary, now: float) -> void:
	var tid := int(p["timeline_id"])
	if tid < max_timeline_id:
		return
	_accept(tid)
	var pid := int(p["programme_id"])
	var position := float(p["position_s"])
	var resume_at := float(p["resume_at"])
	var duration := timeline.duration_s
	var loop := timeline.loop
	if programmes.has(pid):
		var asset: Dictionary = programmes[pid]
		duration = float(asset["duration_s"])
		loop = bool(asset.get("loop", true))
	timeline = Timeline.playing(tid, pid, resume_at - position, resume_at, duration, loop)
	_cue_target = -1.0
	sync.reset()
	_ensure_programme(pid, tid, now)


func _on_stop(p: Dictionary) -> void:
	var tid := int(p["timeline_id"])
	if tid < max_timeline_id:
		return
	_accept(tid)
	var tl := Timeline.frozen(tid, "STOPPED", timeline.programme_id, 0.0, timeline.duration_s, timeline.loop)
	_schedule(float(p["stop_at"]), tl)


func _on_sync(p: Dictionary, now: float) -> void:
	var tl := Timeline.from_dict(p["timeline"])
	var force := bool(p.get("force", false))
	black_screen = bool(p.get("black_screen", black_screen))
	if tl.timeline_id < max_timeline_id and not force:
		return
	var same := (
		tl.timeline_id == timeline.timeline_id
		and tl.state == timeline.state
		and tl.programme_id == timeline.programme_id
	)
	_accept(tl.timeline_id)
	_pending.clear()
	if force or not same:
		timeline = tl
		_cue_target = -1.0
	if force:
		sync.request_hard_resync()
	if tl.programme_id >= 0 and tl.state in ["PLAYING", "PAUSED", "PREPARING"]:
		_ensure_programme(tl.programme_id, tl.timeline_id, now)


func _accept(timeline_id: int) -> void:
	max_timeline_id = maxi(max_timeline_id, timeline_id)
	var kept: Array[Dictionary] = []
	for ev in _pending:
		var tl: Timeline = ev["timeline"]
		if tl.timeline_id >= timeline_id:
			kept.append(ev)
	_pending = kept


func _schedule(at: float, tl: Timeline) -> void:
	_pending.append({"at": at, "timeline": tl})
	_pending.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return float(a["at"]) < float(b["at"]))


## Loads a programme the timeline refers to when the server did not send PREPARE (reconnect,
## late join, or a programme whose download finished late).
func _ensure_programme(pid: int, tid: int, now: float) -> void:
	if _is_loaded_id(pid) or (not _prepare.is_empty() and int(_prepare["programme_id"]) == pid):
		return
	if not programmes.has(pid):
		_add_error("programme %d is not in the manifest" % pid, "CONTENT_ERROR")
		return
	_begin_prepare(programmes[pid], tid, null, now + DEFAULT_PREPARE_DEADLINE_S)


# ------------------------------------------------------------------ preparation

func _begin_prepare(asset: Dictionary, tid: int, request_id: Variant, deadline: float) -> void:
	var pid := int(asset["programme_id"])
	_prepare = {
		"asset": asset, "programme_id": pid, "timeline_id": tid, "request_id": request_id,
		"deadline": deadline, "loading": false,
	}
	if _is_loaded(asset):
		_finish_prepare(true, "already loaded")
		return
	for ref in MediaCache.asset_refs(asset, cfg.motion_compensation):
		cache.ensure(ref, true)


func _process_prepare(now: float) -> void:
	if _prepare.is_empty():
		return
	var asset: Dictionary = _prepare["asset"]
	var vsha := str(asset["video"]["sha256"])
	if now > float(_prepare["deadline"]):
		var why := cache.state_of(vsha)
		var failure := cache.failure_of(vsha)
		if not failure.is_empty():
			why += ": " + str(failure["message"])
		_finish_prepare(false, "not ready before the deadline (video %s)" % why)
		return
	if bool(_prepare["loading"]):
		var st := backend.open_state() if backend != null else "error"
		if st == "ready":
			_finish_prepare(true, "")
		elif st == "error":
			var why := backend.error_message if backend != null else "no video backend"
			if _untried.is_empty():
				_finish_prepare(false, why)
				return
			_add_error("%s; trying another way" % why, "")
			var again := _open_next(asset)
			if not again.is_empty():
				_finish_prepare(false, again)
		return
	if not cache.is_ready(vsha):
		var failure := cache.failure_of(vsha)
		if not failure.is_empty() and bool(failure.get("fatal", false)):
			_finish_prepare(false, "video download failed: %s" % str(failure["message"]))
		return
	var problem := cache.verify_quick(vsha)
	if not problem.is_empty():
		_add_error("cached video %s is corrupted (%s); downloading it again" % [vsha.left(12), problem], "CHECKSUM_MISMATCH")
		cache.invalidate(vsha, problem)
		return
	var err := _load_video(asset)
	if not err.is_empty():
		_finish_prepare(false, err)
		return
	_prepare["loading"] = true


func _load_video(asset: Dictionary) -> String:
	var choice := VideoFormat.candidates(
		cfg.video_backend, str(asset["projection"]), str(asset["stereo"]), VideoFormat.container_of(asset), device
	)
	_untried.assign(choice["backends"])
	if _untried.is_empty():
		return str(choice["reason"])
	return _open_next(asset)


## Opens the programme with the next backend that takes it. Returns "" or why none does.
func _open_next(asset: Dictionary) -> String:
	var vsha := str(asset["video"]["sha256"])
	var err := ""
	while not _untried.is_empty():
		var kind: String = _untried.pop_front()
		if backend != null and backend.kind() != kind:
			backend.dispose()
			backend = null
		if backend == null:
			backend = _factory.call(kind)
			if backend == null:
				err = "cannot create the %s video backend" % kind
				continue
			backend.failed.connect(_on_backend_failed)
		err = backend.open(cache.path_for(vsha), asset)
		if err.is_empty():
			_note_loaded(asset, vsha)
			return ""
	loaded = {}
	return err


func _note_loaded(asset: Dictionary, vsha: String) -> void:
	var motion_ref: Variant = asset.get("motion")
	loaded = {
		"programme_id": int(asset["programme_id"]),
		"video_sha256": vsha,
		"motion_sha256": str(motion_ref["sha256"]) if typeof(motion_ref) == TYPE_DICTIONARY else "",
		"filename": str(asset["video"].get("filename", "")),
		"revision": int(asset.get("revision", 0)),
		"name": str(asset.get("name", "")),
	}
	motion = null
	motion_engagement = 0.0
	_cue_target = -1.0
	sync.reset()
	sync.seek_latency_s = backend.seek_latency_s(cfg.seek_latency_ms / 1000.0)
	cache.set_in_use(PackedStringArray([vsha, str(loaded["motion_sha256"])]))
	backend.set_video_visible(false)


## Lets go of the programme (the viewer opens a film of this device).
func unload() -> void:
	if backend != null:
		backend.dispose()
		backend = null
	loaded = {}
	motion = null


func _start_latency() -> float:
	return backend.start_latency_s(cfg.start_latency_ms / 1000.0)


func _finish_prepare(ok: bool, detail: String) -> void:
	var asset: Dictionary = _prepare["asset"]
	var pid := int(asset["programme_id"])
	var payload := {
		"programme_id": pid,
		"timeline_id": int(_prepare["timeline_id"]),
		"ok": ok,
		"detail": detail.left(500),
		"video_sha256": str(asset["video"]["sha256"]),
	}
	var motion_ref: Variant = asset.get("motion")
	if typeof(motion_ref) == TYPE_DICTIONARY:
		payload["motion_sha256"] = str(motion_ref["sha256"])
	outgoing.emit("READY", payload, _prepare["request_id"])
	_prepare = {}
	_prepare_failed = not ok
	if not ok:
		_add_error("programme %d not ready: %s" % [pid, detail], "CONTENT_ERROR")


func _is_loaded(asset: Dictionary) -> bool:
	return (
		_is_loaded_id(int(asset["programme_id"]))
		and str(loaded["video_sha256"]) == str(asset["video"]["sha256"])
	)


func _is_loaded_id(pid: int) -> bool:
	return (
		backend != null
		and backend.open_state() == "ready"
		and not loaded.is_empty()
		and int(loaded["programme_id"]) == pid
	)


func _on_backend_failed(message: String) -> void:
	_add_error("video backend: %s" % message, "PLAYBACK_ERROR")


# ------------------------------------------------------------------ per-frame update

## Call every frame with the local monotonic time (ClockSync.local_now()).
func process(now: float) -> void:
	_now = now
	_master = clock.master_time(now)
	while not _pending.is_empty() and float(_pending[0]["at"]) <= _master:
		var ev: Dictionary = _pending.pop_front()
		var tl: Timeline = ev["timeline"]
		if tl.timeline_id >= timeline.timeline_id:
			timeline = tl
			_cue_target = -1.0
	_process_prepare(now)
	_load_motion()
	_reconcile(_master, now)


func _reconcile(master: float, now: float) -> void:
	_visible_wanted = false
	var ready := backend != null and backend.open_state() == "ready" and not loaded.is_empty()
	if not ready or int(loaded["programme_id"]) != timeline.programme_id:
		if ready:
			_park()
		_set_state(_idle_state(ready))
		return
	match timeline.state:
		"PLAYING":
			if timeline.has_ended(master):
				# always: a video that stopped by itself at its end still counts as playing for its backend
				backend.pause()
				position_s = timeline.duration_s
				expected_s = timeline.duration_s
				motion_position_s = timeline.duration_s
				_set_state("ENDED")
			elif not timeline.is_started(master):
				expected_s = timeline.cue_position()
				motion_position_s = expected_s
				_set_state("SCHEDULED")
				if master < timeline.start_time() - _start_latency():
					_cue(timeline.cue_position())
				elif not backend.is_playing():
					# start start_latency early so that the first frame appears exactly at start_at
					_start(master, now)
				position_s = backend.get_position()
			else:
				if backend.is_playing():
					_correct_drift(master, now)
				elif not timeline.loop and timeline.position_at(master) >= timeline.duration_s - END_GUARD_S:
					pass  # a non-looping video finishing a few ms early: let it end, do not restart it
				elif now - _last_start >= START_RETRY_S:
					_start(master, now)
				motion_position_s = timeline.position_at(master)
				_visible_wanted = true
				_set_state("PLAYING")
		"PAUSED":
			_cue(timeline.position_s)
			expected_s = timeline.position_s
			motion_position_s = expected_s
			position_s = backend.get_position()
			_visible_wanted = true
			_set_state("PAUSED")
		"PREPARING":
			_cue(0.0)
			_set_state("READY")
		_:
			_park()
			_set_state("STOPPED" if timeline.state == "STOPPED" else "READY")
	_apply_output()


## State to report while the loaded programme is not the timeline's programme.
func _idle_state(programme_loaded: bool) -> String:
	if not _prepare.is_empty():
		return "PREPARING"
	if timeline.state in ["PLAYING", "PAUSED"] and timeline.programme_id >= 0:
		return "ERROR" if _prepare_failed else "PREPARING"
	if timeline.state == "STOPPED":
		return "STOPPED"
	return "READY" if programme_loaded else "IDLE"


func _set_state(new_state: String) -> void:
	state = new_state


func _apply_output() -> void:
	var show := _visible_wanted and not black_screen
	backend.set_video_visible(show)
	var mute := (black_screen and cfg.black_screen_mutes_audio) or not _visible_wanted
	backend.set_volume(0.0 if mute else cfg.volume)


## Holds the video paused at a programme position (scheduled start, pause).
func _cue(position: float) -> void:
	if backend.is_playing():
		backend.pause()
	if absf(_cue_target - position) > 0.0005:
		_cue_target = position
		if absf(backend.get_position() - position) > CUE_TOLERANCE_S:
			backend.seek(position)
		position_s = position


## Stopped: paused at the beginning, picture hidden.
func _park() -> void:
	if backend.is_playing():
		backend.pause()
	if _cue_target != 0.0:
		_cue_target = 0.0
		backend.seek(0.0)
	backend.set_video_visible(false)
	backend.set_volume(0.0)
	position_s = 0.0
	expected_s = 0.0


## Starts playback so that the picture matches the timeline when it appears. A late start (joining
## a running programme) seeks first; the picture then appears after the larger of the start and
## seek latencies, so the seek target is the timeline position at that moment.
func _start(master: float, now: float) -> void:
	_last_start = now
	start_count += 1
	var lead := _start_latency()
	var duration := timeline.duration_s
	var target := maxf(timeline.position_at(master + lead), 0.0)
	var current := backend.get_position()
	var off := Timeline.circular_difference(current, target, duration) if timeline.loop else current - target
	if absf(off) > START_TOLERANCE_S:
		var seek_to := maxf(timeline.position_at(master + maxf(lead, sync.seek_latency_s)), 0.0)
		backend.seek(Timeline.wrap_position(seek_to, duration) if timeline.loop else minf(seek_to, duration))
	backend.set_rate(1.0)
	backend.play()
	_cue_target = -1.0
	sync.reset()
	sync.settle(now, 0.5)
	_next_sample = now + 0.5


func _correct_drift(master: float, now: float) -> void:
	if now < _next_sample:
		return
	_next_sample = now + SAMPLE_INTERVAL_S
	var actual := backend.get_position()
	var expected := timeline.position_at(master)
	position_s = actual
	expected_s = expected
	var decision := sync.update(actual, expected, timeline.duration_s, timeline.loop, now)
	match str(decision["action"]):
		"seek":
			backend.seek(float(decision["seek_to"]))
			backend.set_rate(1.0)
		"rate":
			backend.set_rate(float(decision["rate"]))


func _load_motion() -> void:
	if not cfg.motion_compensation or loaded.is_empty() or motion != null:
		return
	var msha := str(loaded["motion_sha256"])
	if msha.is_empty() or not cache.is_ready(msha):
		return
	var track := MotionTrack.new()
	var err := track.load_file(cache.path_for(msha))
	if err.is_empty() and track.programme_id != int(loaded["programme_id"]):
		err = "motion file is for programme %d" % track.programme_id
	if not err.is_empty():
		_add_error("motion compensation disabled for programme %d: %s" % [int(loaded["programme_id"]), err], "")
		loaded["motion_sha256"] = ""
		return
	motion = track


## Rig transform for this frame: yaw offset, plus the platform pose when motion compensation is on
## (blended in/out over motion_engage_s, like the platform's engage ramp).
func rig_transform(delta: float) -> Transform3D:
	var yaw := Transform3D(Basis(Vector3.UP, deg_to_rad(cfg.yaw_offset_deg)), Vector3.ZERO)
	if not cfg.motion_compensation or motion == null:
		motion_engagement = 0.0
		return yaw
	var target := 1.0 if state in ["PLAYING", "PAUSED"] else 0.0
	motion_engagement = move_toward(motion_engagement, target, delta / cfg.motion_engage_s)
	if motion_engagement <= 0.0:
		return yaw
	var weight := MotionTrack.smootherstep(motion_engagement)
	var pose := motion.pose_at(motion_position_s)
	for i in 6:
		pose[i] *= weight
	var pivot := Vector3(0.0, -cfg.compensation_pivot_below_eyes_m, 0.0)
	return yaw * MotionTrack.pose_to_transform(pose, pivot)


# ------------------------------------------------------------------ reporting

func status() -> Dictionary:
	var playing := state == "PLAYING"
	var out := {
		"state": state,
		"programme_id": timeline.programme_id if timeline.programme_id >= 0 else null,
		"programme_name": str(loaded.get("name", "")),
		"timeline_id": timeline.timeline_id,
		"timeline_state": timeline.state,
		"position_s": position_s,
		"expected_position_s": expected_s,
		"drift_s": sync.drift_filtered_s if playing else null,
		"drift_raw_s": sync.drift_s if playing else null,
		"playback_rate": sync.rate,
		"resync_count": sync.resync_count,
		"loop_count": timeline.loop_count(_master),
		"black_screen": black_screen,
		"backend": backend.kind() if backend != null else "",
		"video_filename": str(loaded.get("filename", "")),
		"video_sha256": str(loaded.get("video_sha256", "")),
		"motion_compensation": cfg.motion_compensation and motion != null,
		"last_request_id": last_request_id,
		"errors": errors.slice(maxi(0, errors.size() - 5)),
	}
	return out


func _add_error(message: String, code: String) -> void:
	var line := "%s %s" % [Time.get_time_string_from_system(), message]
	if not errors.is_empty() and errors[errors.size() - 1].ends_with(message):
		return
	errors.append(line.left(300))
	if errors.size() > MAX_ERRORS:
		errors.remove_at(0)
	push_warning(message)
	if not code.is_empty():
		error_raised.emit(code, message)


func clear_errors() -> void:
	errors.clear()
