extends "res://tests/test_suite.gd"


func test_position_matches_server_definition() -> void:
	var tl := Timeline.playing(3, 1, 1000.0, 1000.0, 30.0, true)
	check_near(tl.position_at(999.0), -1.0, 1e-9, "negative while scheduled")
	check_near(tl.position_at(1010.0), 10.0, 1e-9, "running")
	check_near(tl.position_at(1065.0), 5.0, 1e-9, "looped twice")
	check_eq(tl.loop_count(1065.0), 2, "loop count")
	tl.loop = false
	check_near(tl.position_at(1065.0), 30.0, 1e-9, "non-looping clamps at the end")
	check(tl.has_ended(1065.0), "ended")


func test_resume_timeline_uses_start_at() -> void:
	# RESUME at master 2000 from position 12.5: epoch = 1987.5
	var tl := Timeline.playing(5, 1, 1987.5, 2000.0, 30.0, true)
	check(not tl.is_started(1999.0), "not started before resume_at")
	check_near(tl.play_position_at(1999.0), 12.5, 1e-9, "cued at the paused position")
	check_near(tl.play_position_at(2001.0), 13.5, 1e-9, "running after resume_at")


func test_from_dict_handles_nulls() -> void:
	var tl := Timeline.from_dict({"timeline_id": 9, "state": "STOPPED", "programme_id": null, "epoch": null,
		"position_s": 0.0, "duration_s": 0.0, "loop": true, "start_at": null})
	check_eq(tl.programme_id, -1, "no programme")
	check(not tl.has_epoch and not tl.has_start, "no epoch/start")
	var d := tl.to_dict()
	check(d["epoch"] == null and d["programme_id"] == null, "round trip keeps nulls")


func test_circular_difference() -> void:
	check_near(Timeline.circular_difference(0.02, 29.99, 30.0), 0.03, 1e-9, "across the loop point")
	check_near(Timeline.circular_difference(29.99, 0.02, 30.0), -0.03, 1e-9, "other direction")
	check_near(Timeline.circular_difference(10.0, 9.5, 30.0), 0.5, 1e-9, "plain")
	check_near(Timeline.circular_difference(10.0, 9.5, 0.0), 0.5, 1e-9, "no period")
	check_near(Timeline.wrap_position(31.0, 30.0), 1.0, 1e-9, "wrap")
