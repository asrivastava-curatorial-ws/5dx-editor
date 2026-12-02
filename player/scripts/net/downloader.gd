class_name Downloader
extends RefCounted
## Background worker for the media cache: resumable HTTP downloads with incremental SHA-256
## verification, and full-file verification of cached media. One job at a time, on a Thread, so
## that hashing gigabytes of video never drops a VR frame.
##
## Download job:  {"mode": "download", "base_url", "url", "token", "sha256", "size", "part", "dest"}
## Verify job:    {"mode": "verify", "sha256", "size", "dest"}
## Result:        {"ok": bool, "sha256", "path", "bytes", "fingerprint", "message", "retry": bool}
## Resume: an interrupted download keeps "<sha>.part"; the next attempt hashes the existing bytes
## and asks the server for the rest with "Range: bytes=<n>-" (the server answers 206).

const CHUNK := 262144
const STALL_TIMEOUT_MS := 20000
const CONNECT_TIMEOUT_MS := 10000
const FINGERPRINT_BYTES := 1048576

var job: Dictionary = {}
var _thread: Thread = null
var _mutex := Mutex.new()
var _cancel := false
var _done_bytes := 0
var _total_bytes := 0


func is_busy() -> bool:
	return _thread != null


func start(new_job: Dictionary) -> bool:
	if _thread != null:
		return false
	job = new_job
	_cancel = false
	_done_bytes = 0
	_total_bytes = int(new_job.get("size", 0))
	_thread = Thread.new()
	return _thread.start(_run.bind(new_job)) == OK


## Returns the job result once the worker has finished, otherwise null.
func poll() -> Variant:
	if _thread == null or _thread.is_alive():
		return null
	var result: Variant = _thread.wait_to_finish()
	_thread = null
	job = {}
	return result


func cancel() -> void:
	_mutex.lock()
	_cancel = true
	_mutex.unlock()


## Blocks until the worker has stopped (used on shutdown).
func shutdown() -> void:
	if _thread != null:
		cancel()
		_thread.wait_to_finish()
		_thread = null


func progress() -> Dictionary:
	_mutex.lock()
	var out := {"bytes": _done_bytes, "total": _total_bytes}
	_mutex.unlock()
	return out


func _run(j: Dictionary) -> Dictionary:
	if str(j.get("mode", "download")) == "verify":
		return verify_file(j, _is_cancelled, _report)
	return download(j, _is_cancelled, _report)


func _is_cancelled() -> bool:
	_mutex.lock()
	var c := _cancel
	_mutex.unlock()
	return c


func _report(done: int, total: int) -> void:
	_mutex.lock()
	_done_bytes = done
	_total_bytes = total
	_mutex.unlock()


# ------------------------------------------------------------------ pure helpers (unit-tested)

## Splits "http://host:port" into its parts.
static func split_base_url(base_url: String) -> Dictionary:
	var tls := base_url.begins_with("https://")
	var rest := base_url.substr(base_url.find("://") + 3) if base_url.contains("://") else base_url
	var slash := rest.find("/")
	if slash >= 0:
		rest = rest.substr(0, slash)
	var host := rest
	var port := 443 if tls else 80
	var colon := rest.rfind(":")
	if colon > 0 and rest.substr(colon + 1).is_valid_int():
		host = rest.substr(0, colon)
		port = int(rest.substr(colon + 1))
	return {"tls": tls, "host": host, "port": port}


## Decides how to treat an HTTP response to a (possibly ranged) download request.
## Returns "append" | "restart" | "complete" | "error".
static func plan_response(code: int, content_range: String, existing: int, size: int) -> String:
	if code == 206:
		# "bytes <first>-<last>/<total>"
		var first := content_range.trim_prefix("bytes ").get_slice("-", 0)
		if first.is_valid_int() and int(first) == existing:
			return "append"
		return "restart"
	if code == 200:
		return "restart"
	if code == 416:
		return "complete" if existing == size else "restart"
	return "error"


## SHA-256 of the first and last FINGERPRINT_BYTES of a file (+ size): a cheap corruption check
## that runs before every playback; the full hash is checked after every download.
static func fingerprint(path: String) -> String:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return ""
	var size := f.get_length()
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	ctx.update(str(size).to_utf8_buffer())
	ctx.update(f.get_buffer(mini(FINGERPRINT_BYTES, size)))
	if size > FINGERPRINT_BYTES:
		f.seek(maxi(FINGERPRINT_BYTES, size - FINGERPRINT_BYTES))
		ctx.update(f.get_buffer(size - f.get_position()))
	f.close()
	return ctx.finish().hex_encode()


static func hash_file(path: String, should_cancel: Callable, report: Callable) -> String:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return ""
	var size := f.get_length()
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	var done := 0
	while done < size:
		if should_cancel.call():
			f.close()
			return ""
		var chunk := f.get_buffer(mini(4 * CHUNK, size - done))
		if chunk.is_empty():
			break
		ctx.update(chunk)
		done += chunk.size()
		report.call(done, size)
	f.close()
	return ctx.finish().hex_encode() if done == size else ""


static func verify_file(j: Dictionary, should_cancel: Callable, report: Callable) -> Dictionary:
	var path := str(j["dest"])
	var sha := str(j["sha256"])
	if not FileAccess.file_exists(path):
		return _result(false, sha, path, 0, "file missing", false)
	var digest := hash_file(path, should_cancel, report)
	if digest.is_empty():
		return _result(false, sha, path, 0, "verification interrupted", true)
	if digest != sha:
		return _result(false, sha, path, 0, "checksum mismatch (corrupted file)", false)
	var res := _result(true, sha, path, int(j.get("size", 0)), "verified", false)
	res["fingerprint"] = fingerprint(path)
	return res


## The download itself (runs on the worker thread; also callable synchronously).
static func download(j: Dictionary, should_cancel: Callable, report: Callable) -> Dictionary:
	var sha := str(j["sha256"])
	var size := int(j["size"])
	var part := str(j["part"])
	var dest := str(j["dest"])
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	var existing := 0
	if FileAccess.file_exists(part):
		var pf := FileAccess.open(part, FileAccess.READ)
		if pf != null:
			existing = pf.get_length()
			if existing > size:
				existing = 0
			var hashed := 0
			while hashed < existing:
				if should_cancel.call():
					pf.close()
					return _result(false, sha, dest, hashed, "cancelled", true)
				var chunk := pf.get_buffer(mini(4 * CHUNK, existing - hashed))
				if chunk.is_empty():
					break
				ctx.update(chunk)
				hashed += chunk.size()
			pf.close()
			if hashed != existing:
				existing = 0
				ctx = HashingContext.new()
				ctx.start(HashingContext.HASH_SHA256)
	report.call(existing, size)
	if existing == size and size > 0:
		return _finish(ctx, sha, size, part, dest)

	var url := split_base_url(str(j["base_url"]))
	var http := HTTPClient.new()
	http.read_chunk_size = CHUNK
	var tls: TLSOptions = TLSOptions.client() if url["tls"] else null
	var err := http.connect_to_host(str(url["host"]), int(url["port"]), tls)
	if err != OK:
		return _result(false, sha, dest, existing, "cannot connect to %s (error %d)" % [url["host"], err], true)
	var deadline := Time.get_ticks_msec() + CONNECT_TIMEOUT_MS
	while http.get_status() in [HTTPClient.STATUS_RESOLVING, HTTPClient.STATUS_CONNECTING]:
		http.poll()
		if Time.get_ticks_msec() > deadline or should_cancel.call():
			http.close()
			return _result(false, sha, dest, existing, "connection timeout", true)
		OS.delay_msec(5)
	if http.get_status() != HTTPClient.STATUS_CONNECTED:
		http.close()
		return _result(false, sha, dest, existing, "connection failed (status %d)" % http.get_status(), true)

	var headers := PackedStringArray(["Authorization: Bearer %s" % str(j["token"]), "Accept: */*"])
	if existing > 0:
		headers.append("Range: bytes=%d-" % existing)
	err = http.request(HTTPClient.METHOD_GET, str(j["url"]), headers)
	if err != OK:
		http.close()
		return _result(false, sha, dest, existing, "request failed (error %d)" % err, true)
	deadline = Time.get_ticks_msec() + CONNECT_TIMEOUT_MS
	while http.get_status() == HTTPClient.STATUS_REQUESTING:
		http.poll()
		if Time.get_ticks_msec() > deadline or should_cancel.call():
			http.close()
			return _result(false, sha, dest, existing, "no response from server", true)
		OS.delay_msec(2)
	if not http.has_response():
		http.close()
		return _result(false, sha, dest, existing, "connection closed without response", true)

	var code := http.get_response_code()
	var response_headers := http.get_response_headers_as_dictionary()
	var content_range := ""
	for key in response_headers.keys():
		if str(key).to_lower() == "content-range":
			content_range = str(response_headers[key])
	var plan := plan_response(code, content_range, existing, size)
	if plan == "error":
		http.close()
		var retry := code >= 500 or code == 401 or code == 403 or code == 408 or code == 429
		return _result(false, sha, dest, existing, "HTTP %d from server" % code, retry)
	if plan == "complete":
		http.close()
		return _finish(ctx, sha, size, part, dest)
	if plan == "restart":
		existing = 0
		ctx = HashingContext.new()
		ctx.start(HashingContext.HASH_SHA256)

	var out: FileAccess = null
	if existing > 0:
		out = FileAccess.open(part, FileAccess.READ_WRITE)
		if out != null:
			out.seek_end()
	else:
		out = FileAccess.open(part, FileAccess.WRITE)
	if out == null:
		http.close()
		return _result(false, sha, dest, existing, "cannot write %s (error %d)" % [part, FileAccess.get_open_error()], false)

	var done := existing
	var last_progress := Time.get_ticks_msec()
	while http.get_status() == HTTPClient.STATUS_BODY:
		if should_cancel.call():
			out.close()
			http.close()
			return _result(false, sha, dest, done, "cancelled", true)
		http.poll()
		var chunk := http.read_response_body_chunk()
		if chunk.is_empty():
			if Time.get_ticks_msec() - last_progress > STALL_TIMEOUT_MS:
				out.close()
				http.close()
				return _result(false, sha, dest, done, "download stalled", true)
			OS.delay_usec(500)
			continue
		if done + chunk.size() > size:
			out.close()
			http.close()
			DirAccess.remove_absolute(part)
			return _result(false, sha, dest, 0, "server sent more data than the manifest size", true)
		out.store_buffer(chunk)
		ctx.update(chunk)
		done += chunk.size()
		last_progress = Time.get_ticks_msec()
		report.call(done, size)
	out.close()
	http.close()
	if done != size:
		return _result(false, sha, dest, done, "incomplete download (%d of %d bytes)" % [done, size], true)
	return _finish(ctx, sha, size, part, dest)


static func _finish(ctx: HashingContext, sha: String, size: int, part: String, dest: String) -> Dictionary:
	var digest := ctx.finish().hex_encode()
	if digest != sha:
		DirAccess.remove_absolute(part)
		return _result(false, sha, dest, 0, "checksum mismatch: got %s" % digest.left(12), true)
	if FileAccess.file_exists(dest):
		DirAccess.remove_absolute(dest)
	var err := DirAccess.rename_absolute(part, dest)
	if err != OK:
		return _result(false, sha, dest, size, "cannot move %s into place (error %d)" % [part, err], true)
	var res := _result(true, sha, dest, size, "downloaded", false)
	res["fingerprint"] = fingerprint(dest)
	return res


static func _result(ok: bool, sha: String, path: String, bytes: int, message: String, retry: bool) -> Dictionary:
	return {"ok": ok, "sha256": sha, "path": path, "bytes": bytes, "message": message, "retry": retry, "fingerprint": ""}
