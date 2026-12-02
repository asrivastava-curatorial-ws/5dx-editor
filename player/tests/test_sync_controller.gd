extends "res://tests/test_suite.gd"


func _ctrl() -> SyncController:
	var s := SyncController.new()
	s.deadband_s = 0.015
	s.rate_gain = 0.5
	s.max_rate_delta = 0.03
	s.hard_resync_s = 0.25
	s.cooldown_s = 5.0
	s.seek_latency_s = 0.12
	return s


func test_deadband_keeps_nominal_rate() -> void:
	var s := _ctrl()
	for i in 20:
		var d := s.update(10.0 + i * 0.1 + 0.005, 10.0 + i * 0.1, 60.0, true, i * 0.1)
		check(str(d["action"]) == "none", "no correction inside the deadband")
	check_near(s.rate, 1.0, 1e-9, "rate 1")


func test_rate_correction_direction_and_limit() -> void:
	var s := _ctrl()
	var d := {}
	for i in 10:
		d = s.update(10.04, 10.0, 60.0, true, i * 0.1)  # video 40 ms ahead
	check(s.rate < 1.0, "ahead -> slower (%.4f)" % s.rate)
	check_near(s.rate, 1.0 - 0.5 * 0.04, 0.002, "proportional")
	s = _ctrl()
	for i in 10:
		d = s.update(10.0, 10.2, 60.0, true, i * 0.1)  # 200 ms behind
	check_near(s.rate, 1.03, 1e-9, "limited to +3 %")
	check(str(d["action"]) != "seek", "200 ms is below the hard threshold")


func test_hard_resync_after_consecutive_samples_and_cooldown() -> void:
	var s := _ctrl()
	var d := s.update(15.0, 10.0, 60.0, true, 0.0)
	check(str(d["action"]) != "seek", "one sample is not enough")
	d = s.update(15.0, 10.0, 60.0, true, 0.1)
	d = s.update(15.0, 10.0, 60.0, true, 0.2)
	check_eq(str(d["action"]), "seek", "third sample triggers the resync")
	check_near(float(d["seek_to"]), 10.12, 1e-9, "expected + seek latency")
	check_eq(s.resync_count, 1, "counted")
	var seeks := 0
	for i in 10:
		d = s.update(15.0, 10.0, 60.0, true, 1.0 + i * 0.1)
		seeks += 1 if str(d["action"]) == "seek" else 0
	check_eq(seeks, 0, "cooldown prevents a second seek")
	for i in 3:
		d = s.update(15.0, 10.0, 60.0, true, 6.0 + i * 0.1)
		seeks += 1 if str(d["action"]) == "seek" else 0
	check_eq(seeks, 1, "one more seek after the cooldown")
	check_eq(s.resync_count, 2, "two resyncs in total")


func test_loop_boundary_is_not_drift() -> void:
	var s := _ctrl()
	var d := s.update(59.995, 0.01, 60.0, true, 0.0)
	check_near(s.drift_s, -0.015, 1e-9, "circular drift")
	check(str(d["action"]) != "seek", "no resync at the loop point")


func test_forced_resync() -> void:
	var s := _ctrl()
	s.request_hard_resync()
	var d := s.update(10.05, 10.0, 60.0, true, 0.0)
	check_eq(str(d["action"]), "seek", "operator SYNC ALL seeks when outside the deadband")
	check_near(float(d["seek_to"]), 10.12, 1e-9, "seek target")
	s.request_hard_resync()
	d = s.update(10.0, 10.0, 60.0, true, 10.0)
	check(str(d["action"]) != "seek", "in sync: no seek")
