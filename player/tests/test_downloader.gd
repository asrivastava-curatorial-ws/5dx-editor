extends "res://tests/test_suite.gd"


func test_split_base_url() -> void:
	var u := Downloader.split_base_url("http://192.168.10.2:8080")
	check_eq(u["host"], "192.168.10.2", "host")
	check_eq(u["port"], 8080, "port")
	check(not bool(u["tls"]), "plain http")
	u = Downloader.split_base_url("https://theatre.local")
	check_eq(u["port"], 443, "https default port")
	check(bool(u["tls"]), "tls")


func test_plan_response() -> void:
	check_eq(Downloader.plan_response(206, "bytes 1000-1999/2000", 1000, 2000), "append", "resume")
	check_eq(Downloader.plan_response(206, "bytes 0-1999/2000", 1000, 2000), "restart", "wrong range")
	check_eq(Downloader.plan_response(200, "", 1000, 2000), "restart", "range ignored")
	check_eq(Downloader.plan_response(416, "", 2000, 2000), "complete", "already complete")
	check_eq(Downloader.plan_response(416, "", 500, 2000), "restart", "bad partial file")
	check_eq(Downloader.plan_response(404, "", 0, 2000), "error", "missing")


func test_fingerprint_and_hash() -> void:
	var dir := temp_dir("dl")
	var path := dir.path_join("x.bin")
	var f := FileAccess.open(path, FileAccess.WRITE)
	f.store_buffer("abc".to_utf8_buffer())
	f.close()
	var v: Dictionary = read_json("protocol_vectors.json")
	var digest := Downloader.hash_file(path, func() -> bool: return false, func(_d: int, _t: int) -> void: pass)
	check_eq(digest, v["sha256_abc"], "SHA-256 of 'abc'")
	var fp := Downloader.fingerprint(path)
	check_eq(fp.length(), 64, "fingerprint")
	var res := Downloader.verify_file({"dest": path, "sha256": v["sha256_abc"], "size": 3},
		func() -> bool: return false, func(_d: int, _t: int) -> void: pass)
	check(bool(res["ok"]), "verify ok")
	res = Downloader.verify_file({"dest": path, "sha256": "0".repeat(64), "size": 3},
		func() -> bool: return false, func(_d: int, _t: int) -> void: pass)
	check(not bool(res["ok"]) and not bool(res["retry"]), "mismatch is reported, not retried")
