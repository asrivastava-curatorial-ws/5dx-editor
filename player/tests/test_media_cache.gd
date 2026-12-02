extends "res://tests/test_suite.gd"


func _put(cache: MediaCache, sha: String, data: PackedByteArray) -> String:
	var path := cache.dir.path_join(sha + ".mp4")
	var f := FileAccess.open(path, FileAccess.WRITE)
	f.store_buffer(data)
	f.close()
	cache.entries[sha] = {"sha256": sha, "size": data.size(), "path": path,
		"fingerprint": Downloader.fingerprint(path), "kind": "video"}
	cache._save_index()
	return path


func _programme(pid: int, sha: String) -> Dictionary:
	return {"programme_id": pid, "revision": 1, "name": "P%d" % pid, "duration_s": 10.0,
		"projection": "flat", "stereo": "mono",
		"video": {"url": "/content/v1/video/" + sha, "sha256": sha, "size": 4, "filename": "p.mp4"},
		"motion": {"url": "/content/v1/motion/" + "c".repeat(64), "sha256": "c".repeat(64), "size": 9}}


func test_index_persistence_and_quick_verify() -> void:
	var cache := MediaCache.new()
	check_eq(cache.open(temp_dir("cache"), 0, false), "", "opens")
	var sha := "a".repeat(64)
	var path := _put(cache, sha, PackedByteArray([1, 2, 3, 4]))
	check(cache.is_ready(sha), "ready")
	check_eq(cache.verify_quick(sha), "", "intact")
	var again := MediaCache.new()
	again.open(cache.dir, 0, false)
	check(again.is_ready(sha), "index reloaded")
	var f := FileAccess.open(path, FileAccess.READ_WRITE)
	f.seek(1)
	f.store_8(99)
	f.close()
	check_eq(again.verify_quick(sha), "fingerprint mismatch", "corruption detected")
	again.invalidate(sha, "test")
	check(not again.is_ready(sha) and not FileAccess.file_exists(path), "corrupted file removed")


func test_truncated_file_dropped_on_open() -> void:
	var cache := MediaCache.new()
	cache.open(temp_dir("cache"), 0, false)
	var sha := "b".repeat(64)
	_put(cache, sha, PackedByteArray([1, 2, 3, 4]))
	cache.entries[sha]["size"] = 10
	cache._save_index()
	var again := MediaCache.new()
	again.open(cache.dir, 0, false)
	check(not again.is_ready(sha), "size mismatch -> removed")


func test_manifest_queue_cleanup_and_versions() -> void:
	var cache := MediaCache.new()
	cache.open(temp_dir("cache"), 0, false)
	var old := "d".repeat(64)
	var old_path := _put(cache, old, PackedByteArray([5, 6, 7, 8]))
	var new_sha := "e".repeat(64)
	cache.set_manifest([_programme(1, new_sha)], false, true)
	check(not FileAccess.file_exists(old_path), "old revision deleted when no longer listed")
	check_eq(cache.state_of(new_sha), "queued", "new revision queued")
	check(not cache.queue.has("c".repeat(64)), "motion not fetched without compensation")
	cache.set_manifest([_programme(1, new_sha)], true, true)
	check(cache.queue.has("c".repeat(64)), "motion fetched with compensation")
	cache.process(0.0)
	check_eq(cache.status, "waiting for server", "no download before authentication")
	var refs := MediaCache.asset_refs(_programme(2, new_sha), true)
	check_eq(refs.size(), 2, "video + motion refs")
	check_eq(MediaCache._extension(refs[1]), "motion", "motion extension")
