extends "res://tests/test_suite.gd"


func test_reads_python_written_files() -> void:
	var expect: Dictionary = read_json("sample_motion_expect.json")
	for name in ["sample_zlib.motion", "sample_none.motion"]:
		var m := MotionTrack.new()
		var err := m.load_file(fixture_path(name))
		check_eq(err, "", "%s loads" % name)
		check_eq(m.programme_id, int(expect["programme_id"]), "programme id")
		check_eq(m.sample_count, int(expect["sample_count"]), "sample count")
		check_near(m.sample_rate_hz, float(expect["sample_rate_hz"]), 1e-9, "rate")
		check_eq(m.video_sha256, str(expect["video_sha256"]), "video checksum recorded")
		for probe in expect["probe"]:
			var pose := m.pose_at(float(probe["t"]))
			for c in 6:
				check_near(pose[c], float(probe["pose"][c]), 1e-6, "%s t=%s ch%d" % [name, str(probe["t"]), c])


func test_detects_corruption() -> void:
	var m := MotionTrack.new()
	var err := m.load_file(fixture_path("sample_corrupt.motion"))
	check(err.contains("checksum"), "corrupted sample block detected (%s)" % err)
	var junk := PackedByteArray([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17])
	check(m.parse(junk).contains("magic"), "not a motion file")


func test_pose_axes_follow_the_platform_convention() -> void:
	# positive pitch = nose down: the forward vector (-Z) tilts below the horizon
	var pitch := MotionTrack.pose_to_transform(PackedFloat32Array([0, 0, 0, 0, 0.2, 0]), Vector3.ZERO)
	check((pitch.basis * Vector3.FORWARD).y < -0.15, "pitch nose down")
	# positive roll = right side down: the right vector (+X) tilts down
	var roll := MotionTrack.pose_to_transform(PackedFloat32Array([0, 0, 0, 0.2, 0, 0]), Vector3.ZERO)
	check((roll.basis * Vector3.RIGHT).y < -0.15, "roll right side down")
	# positive yaw = nose left: forward turns towards -X
	var yaw := MotionTrack.pose_to_transform(PackedFloat32Array([0, 0, 0, 0, 0, 0.2]), Vector3.ZERO)
	check((yaw.basis * Vector3.FORWARD).x < -0.15, "yaw nose left")
	# surge forward, sway left, heave up
	var lin := MotionTrack.pose_to_transform(PackedFloat32Array([0.1, 0.05, 0.02, 0, 0, 0]), Vector3.ZERO)
	check(lin.origin.is_equal_approx(Vector3(-0.05, 0.02, -0.1)), "translation axes %s" % str(lin.origin))
	# rotation about a pivot below the eyes moves the eye point
	var piv := MotionTrack.pose_to_transform(PackedFloat32Array([0, 0, 0, 0, 0.1, 0]), Vector3(0, -0.7, 0))
	check((piv * Vector3.ZERO).z < -0.05, "pitching about the seat moves the head forward")
	check_near(MotionTrack.smootherstep(0.5), 0.5, 1e-9, "smootherstep midpoint")
