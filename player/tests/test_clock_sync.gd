extends "res://tests/test_suite.gd"


func test_offset_from_noisy_samples() -> void:
	var c := ClockSync.new()
	var rng := RandomNumberGenerator.new()
	rng.seed = 42
	var true_offset := 1762000000.25
	for i in 60:
		var t0 := 10.0 + i * 0.5
		var up := 0.002 + rng.randf() * (0.03 if i % 3 == 0 else 0.003)  # some slow, asymmetric samples
		var down := 0.002 + rng.randf() * 0.003
		var t1 := t0 + up + true_offset
		var t2 := t1 + 0.0002
		var t3 := t2 - true_offset + down
		c.add_sample(t0, t1, t2, t3)
	check(c.is_synced(), "synced")
	check_near(c.offset, true_offset, 0.002, "offset within 2 ms")
	check(c.rtt < 0.01, "best-RTT samples used (rtt %.4f)" % c.rtt)
	check_near(c.master_time(20.0), 20.0 + true_offset, 0.002, "master time")


func test_drift_estimation() -> void:
	var c := ClockSync.new()
	var drift := 50e-6  # 50 ppm
	for i in 40:
		var t0 := 100.0 + i
		var offset := 5.0 + drift * (t0 - 100.0)
		c.add_sample(t0, t0 + 0.001 + offset, t0 + 0.0011 + offset, t0 + 0.0021)
	check_near(c.drift, drift, 5e-6, "drift slope")
	check_near(c.master_time(160.0), 160.0 + 5.0 + drift * 60.0, 0.0005, "extrapolated master time")


func test_median_and_window() -> void:
	var values: Array[float] = [3.0, 1.0, 2.0, 10.0]
	check_near(ClockSync.median(values), 2.5, 1e-12, "even median")
	var c := ClockSync.new()
	for i in 100:
		c.add_sample(i, i + 1.0, i + 1.0, i + 0.001)
	check_eq(c.sample_count(), ClockSync.WINDOW, "window bounded")
	check_eq(c.samples_total, 100, "total counted")
