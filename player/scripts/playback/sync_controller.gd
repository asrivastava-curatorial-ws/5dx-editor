class_name SyncController
extends RefCounted
## Drift measurement and correction policy of 5Dx Player (pure logic, unit-tested).
##
## drift = video position - expected timeline position (circular on looping programmes).
## * |filtered drift| <= deadband        -> playback rate 1.0
## * deadband < |filtered drift|         -> proportional playback-rate correction, limited to
##                                          1 +- max_rate_delta (smooth, no visible jump)
## * |drift| > hard_resync for 3 samples -> controlled hard resync (seek to the expected position
##                                          plus the measured seek latency), at most once per cooldown
## Samples are taken every ~100 ms by PlaybackController.

const OVER_SAMPLES := 3
const SETTLE_S := 0.6
const EMA_ALPHA := 0.25

var deadband_s := 0.015
var rate_gain := 0.5
var max_rate_delta := 0.03
var hard_resync_s := 0.25
var cooldown_s := 5.0
var seek_latency_s := 0.12

var drift_s := 0.0
var drift_filtered_s := 0.0
var rate := 1.0
var resync_count := 0
var last_action := "none"
var _primed := false
var _correcting := false
var _over := 0
var _last_resync := -1e9
var _settle_until := -1e9
var _force := false


func configure(cfg: AppConfig) -> void:
	deadband_s = cfg.drift_deadband_ms / 1000.0
	rate_gain = cfg.drift_rate_gain
	max_rate_delta = cfg.drift_max_rate_delta
	hard_resync_s = cfg.drift_hard_resync_ms / 1000.0
	cooldown_s = cfg.drift_resync_cooldown_s
	seek_latency_s = cfg.seek_latency_ms / 1000.0


func reset() -> void:
	drift_s = 0.0
	drift_filtered_s = 0.0
	rate = 1.0
	last_action = "none"
	_primed = false
	_correcting = false
	_over = 0


## Operator "SYNC ALL": the next sample re-aligns with a seek if the drift exceeds the deadband.
func request_hard_resync() -> void:
	_force = true


## Ignore samples for a short time (after a seek, start or pause the reported position settles).
func settle(now_s: float, seconds: float = SETTLE_S) -> void:
	_settle_until = maxf(_settle_until, now_s + seconds)
	_primed = false
	_over = 0


## One measurement. Returns {"action": "none"|"rate"|"seek", "rate": float, "seek_to": float}.
func update(actual_s: float, expected_s: float, duration_s: float, loop: bool, now_s: float) -> Dictionary:
	var drift := Timeline.circular_difference(actual_s, expected_s, duration_s) if loop else actual_s - expected_s
	drift_s = drift
	if now_s < _settle_until:
		return _decide("none", rate, 0.0)
	if not _primed:
		drift_filtered_s = drift
		_primed = true
	else:
		drift_filtered_s += EMA_ALPHA * (drift - drift_filtered_s)
	var seek_to := expected_s + seek_latency_s
	if loop and duration_s > 0.0:
		seek_to = Timeline.wrap_position(seek_to, duration_s)
	elif duration_s > 0.0:
		seek_to = clampf(seek_to, 0.0, duration_s)
	if _force:
		_force = false
		if absf(drift) > deadband_s:
			return _resync(seek_to, now_s)
	if absf(drift) > hard_resync_s:
		_over += 1
	else:
		_over = 0
	if _over >= OVER_SAMPLES and now_s - _last_resync >= cooldown_s:
		return _resync(seek_to, now_s)
	# proportional rate correction with hysteresis (enter above the deadband, leave below half of it)
	var magnitude := absf(drift_filtered_s)
	if _correcting and magnitude < deadband_s * 0.5:
		_correcting = false
	elif not _correcting and magnitude > deadband_s:
		_correcting = true
	var new_rate := 1.0
	if _correcting:
		new_rate = 1.0 - clampf(rate_gain * drift_filtered_s, -max_rate_delta, max_rate_delta)
	if absf(new_rate - rate) < 0.0005:
		return _decide("none", rate, 0.0)
	return _decide("rate", new_rate, 0.0)


func _resync(seek_to: float, now_s: float) -> Dictionary:
	resync_count += 1
	_last_resync = now_s
	_over = 0
	_correcting = false
	settle(now_s)
	return _decide("seek", 1.0, seek_to)


func _decide(action: String, new_rate: float, seek_to: float) -> Dictionary:
	rate = new_rate
	last_action = action
	return {"action": action, "rate": new_rate, "seek_to": seek_to}
