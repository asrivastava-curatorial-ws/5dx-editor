class_name MediaCache
extends RefCounted
## Local media cache of 5Dx Player (content-addressed by SHA-256).
##
## * The server MANIFEST lists every published programme; its video (and .motion when motion
##   compensation is enabled) is downloaded in the background so PLAY never waits for the network.
## * Files are stored as <dir>/<sha256>.<ext>; an interrupted download is resumed from <sha256>.part.
## * Every download is verified with the full SHA-256 before it is used; a 2 MiB fingerprint is
##   re-checked before each playback (corruption detection); optional full re-verification at start.
## * Free space is checked before a download (asset size + reserve).
## * A new programme revision has a new checksum, i.e. a new file: version management is automatic.
##   Files no longer listed in the manifest are deleted (unless keep_unlisted is set).
## The index is <dir>/media_index.json.

signal asset_ready(sha256: String)
signal asset_failed(sha256: String, message: String)

const INDEX_FILE := "media_index.json"
const RETRY_DELAYS := [5.0, 10.0, 30.0, 60.0]

var dir := ""
var base_url := ""
var token := ""
var reserve_bytes := 512 * 1024 * 1024
var keep_unlisted := false
var entries := {}  # sha -> {sha256, size, filename, kind, path, fingerprint, programme_ids, revision, downloaded_at}
var wanted := {}  # sha -> {url, sha256, size, filename, kind, programme_id, revision}
var queue: Array[String] = []
var failures := {}  # sha -> {message, attempts, retry_at, fatal}
var verify_queue: Array[String] = []
var in_use: PackedStringArray = []
var status := "idle"
var last_error := ""
var downloader := Downloader.new()
var _active := ""
var _active_mode := ""
var _manifest_received := false


func open(cache_dir: String, reserve_mb: int, keep_unlisted_media: bool) -> String:
	dir = cache_dir
	reserve_bytes = reserve_mb * 1024 * 1024
	keep_unlisted = keep_unlisted_media
	var err := DirAccess.make_dir_recursive_absolute(dir)
	if err != OK and not DirAccess.dir_exists_absolute(dir):
		last_error = "cannot create cache directory %s (error %d)" % [dir, err]
		status = "error"
		return last_error
	_load_index()
	return ""


func set_server(http_base_url: String, content_token: String) -> void:
	base_url = http_base_url
	token = content_token
	# authentication failures are retried immediately with the new token
	for sha in failures.keys():
		failures[sha]["retry_at"] = 0.0


## Schedules full SHA-256 verification of every cached file (background, before new downloads).
func verify_all() -> void:
	for sha in entries.keys():
		if not sha in verify_queue:
			verify_queue.append(sha)


## Applies the server manifest: programmes is the MANIFEST "programmes" array.
func set_manifest(programmes: Array, include_motion: bool, prefetch: bool) -> void:
	_manifest_received = true
	var new_wanted := {}
	for prog in programmes:
		var asset: Dictionary = prog
		var refs := asset_refs(asset, include_motion)
		for ref in refs:
			new_wanted[ref["sha256"]] = ref
	# keep explicitly requested assets of the programme being prepared
	for sha in wanted.keys():
		if sha in in_use or sha == _active:
			new_wanted[sha] = wanted[sha]
	wanted = new_wanted
	# a new manifest may fix content that failed before (e.g. HTTP 404): try again
	for sha in failures.keys():
		if wanted.has(sha):
			failures[sha]["fatal"] = false
			failures[sha]["retry_at"] = 0.0
	if prefetch:
		for sha in wanted.keys():
			_enqueue(sha, false)
	var kept: Array[String] = []
	for sha in queue:
		if wanted.has(sha):
			kept.append(sha)
	queue = kept
	cleanup()


## The cache references of one programme asset: video, plus motion when requested.
static func asset_refs(asset: Dictionary, include_motion: bool) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var pid := int(asset.get("programme_id", -1))
	var rev := int(asset.get("revision", 0))
	var video: Dictionary = asset["video"]
	out.append(_ref(video, "video", pid, rev))
	var motion: Variant = asset.get("motion")
	if include_motion and typeof(motion) == TYPE_DICTIONARY:
		out.append(_ref(motion, "motion", pid, rev))
	return out


static func _ref(d: Dictionary, kind: String, pid: int, rev: int) -> Dictionary:
	return {
		"url": str(d["url"]),
		"sha256": str(d["sha256"]),
		"size": int(d["size"]),
		"filename": str(d.get("filename", "")),
		"kind": kind,
		"programme_id": pid,
		"revision": rev,
	}


## Requests an asset; priority puts it at the front of the download queue.
func ensure(ref: Dictionary, priority: bool) -> void:
	var sha := str(ref["sha256"])
	wanted[sha] = ref
	if is_ready(sha):
		return
	if priority:
		failures.erase(sha)
	_enqueue(sha, priority)


func is_ready(sha: String) -> bool:
	return entries.has(sha) and FileAccess.file_exists(str(entries[sha]["path"]))


func path_for(sha: String) -> String:
	return str(entries[sha]["path"]) if entries.has(sha) else ""


func state_of(sha: String) -> String:
	if sha == _active:
		return "verifying" if _active_mode == "verify" else "downloading"
	if is_ready(sha):
		return "ready"
	if failures.has(sha):
		return "failed"
	if sha in queue:
		return "queued"
	return "missing"


func failure_of(sha: String) -> Dictionary:
	return failures.get(sha, {})


## Quick corruption check before playback: size + fingerprint of the first/last MiB.
## Returns "" when the file is intact.
func verify_quick(sha: String) -> String:
	if not entries.has(sha):
		return "not in cache"
	var e: Dictionary = entries[sha]
	var path := str(e["path"])
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return "file missing"
	var size := f.get_length()
	f.close()
	if size != int(e["size"]):
		return "size %d != %d" % [size, int(e["size"])]
	var fp := str(e.get("fingerprint", ""))
	if not fp.is_empty() and Downloader.fingerprint(path) != fp:
		return "fingerprint mismatch"
	return ""


## Drops a corrupted file and downloads it again (front of the queue).
func invalidate(sha: String, reason: String) -> void:
	if entries.has(sha):
		DirAccess.remove_absolute(str(entries[sha]["path"]))
		entries.erase(sha)
		_save_index()
	last_error = "%s: %s" % [sha.left(12), reason]
	failures.erase(sha)
	if wanted.has(sha):
		_enqueue(sha, true)


func set_in_use(shas: PackedStringArray) -> void:
	in_use = shas


## Removes cached files and partial downloads that the manifest no longer lists.
func cleanup() -> void:
	if keep_unlisted or not _manifest_received:
		return
	var changed := false
	for sha in entries.keys():
		if not wanted.has(sha) and not sha in in_use:
			DirAccess.remove_absolute(str(entries[sha]["path"]))
			entries.erase(sha)
			changed = true
	for file in DirAccess.get_files_at(dir):
		if file.ends_with(".part") and not wanted.has(file.get_basename()) and file.get_basename() != _active:
			DirAccess.remove_absolute(dir.path_join(file))
	if changed:
		_save_index()


func free_bytes() -> int:
	var d := DirAccess.open(dir)
	return d.get_space_left() if d != null else -1


func used_bytes() -> int:
	var total := 0
	for sha in entries.keys():
		total += int(entries[sha]["size"])
	return total


## Drives the background worker; call every frame.
func process(now: float) -> void:
	var result: Variant = downloader.poll()
	if result != null:
		_on_result(result, now)
	if downloader.is_busy():
		return
	if not verify_queue.is_empty():
		var vsha: String = verify_queue.pop_front()
		if entries.has(vsha):
			_active = vsha
			_active_mode = "verify"
			status = "verifying"
			var e: Dictionary = entries[vsha]
			downloader.start({"mode": "verify", "sha256": vsha, "size": int(e["size"]), "dest": str(e["path"])})
		return
	if base_url.is_empty() or token.is_empty():
		status = "waiting for server" if not queue.is_empty() else "idle"
		return
	for i in queue.size():
		var sha: String = queue[i]
		if is_ready(sha) or not wanted.has(sha):
			queue.remove_at(i)
			return
		var failure: Dictionary = failures.get(sha, {})
		if not failure.is_empty() and (bool(failure.get("fatal", false)) or now < float(failure["retry_at"])):
			continue
		var ref: Dictionary = wanted[sha]
		var size := int(ref["size"])
		var part := dir.path_join(sha + ".part")
		var have := 0
		if FileAccess.file_exists(part):
			var pf := FileAccess.open(part, FileAccess.READ)
			if pf != null:
				have = pf.get_length()
				pf.close()
		var free := free_bytes()
		if free >= 0 and free < size - have + reserve_bytes:
			_fail(sha, "not enough storage: %d MB free, %d MB needed (+%d MB reserve)" % [
				free >> 20, (size - have) >> 20, reserve_bytes >> 20], now, false)
			continue
		queue.remove_at(i)
		_active = sha
		_active_mode = "download"
		status = "downloading"
		downloader.start({
			"mode": "download", "base_url": base_url, "url": str(ref["url"]), "token": token,
			"sha256": sha, "size": size, "part": part, "dest": dir.path_join(sha + "." + _extension(ref)),
		})
		return
	status = "idle" if queue.is_empty() else "waiting to retry"


func summary() -> Dictionary:
	var prog := downloader.progress()
	var out := {
		"status": status,
		"entries": entries.size(),
		"bytes_used": used_bytes(),
		"queued": queue.size(),
		"failed": failures.size(),
		"last_error": last_error,
	}
	if not _active.is_empty():
		out["active"] = {"sha256": _active, "mode": _active_mode, "bytes": prog["bytes"], "total": prog["total"]}
	return out


func shutdown() -> void:
	downloader.shutdown()


func _on_result(result: Dictionary, now: float) -> void:
	var sha := str(result["sha256"])
	var mode := _active_mode
	_active = ""
	_active_mode = ""
	if bool(result["ok"]):
		var ref: Dictionary = wanted.get(sha, entries.get(sha, {}))
		entries[sha] = {
			"sha256": sha,
			"size": int(result["bytes"]),
			"path": str(result["path"]),
			"fingerprint": str(result["fingerprint"]),
			"filename": str(ref.get("filename", "")),
			"kind": str(ref.get("kind", "video")),
			"programme_id": int(ref.get("programme_id", -1)),
			"revision": int(ref.get("revision", 0)),
			"downloaded_at": Time.get_datetime_string_from_system(true),
		}
		failures.erase(sha)
		_save_index()
		asset_ready.emit(sha)
		return
	if mode == "verify":
		if bool(result["retry"]):
			return
		invalidate(sha, str(result["message"]))
		return
	_fail(sha, str(result["message"]), now, not bool(result["retry"]))
	if bool(result["retry"]) and wanted.has(sha):
		_enqueue(sha, false)


func _fail(sha: String, message: String, now: float, fatal: bool) -> void:
	var f: Dictionary = failures.get(sha, {"attempts": 0})
	var attempts := int(f["attempts"]) + 1
	var delay: float = RETRY_DELAYS[mini(attempts - 1, RETRY_DELAYS.size() - 1)]
	failures[sha] = {"message": message, "attempts": attempts, "retry_at": now + delay, "fatal": fatal}
	last_error = "%s: %s" % [sha.left(12), message]
	asset_failed.emit(sha, message)


func _enqueue(sha: String, priority: bool) -> void:
	if is_ready(sha) or sha == _active:
		return
	if sha in queue:
		if not priority:
			return
		queue.erase(sha)
	if priority:
		queue.push_front(sha)
	else:
		queue.append(sha)


static func _extension(ref: Dictionary) -> String:
	if str(ref.get("kind", "")) == "motion":
		return "motion"
	var ext := str(ref.get("filename", "")).get_extension().to_lower()
	return ext if not ext.is_empty() else "bin"


func _load_index() -> void:
	entries = {}
	var path := dir.path_join(INDEX_FILE)
	if not FileAccess.file_exists(path):
		return
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if typeof(parsed) != TYPE_DICTIONARY or typeof(parsed.get("entries")) != TYPE_DICTIONARY:
		last_error = "cache index unreadable; rebuilding"
		return
	var stored: Dictionary = parsed["entries"]
	for sha in stored.keys():
		var e: Dictionary = stored[sha]
		var p := str(e.get("path", ""))
		var f := FileAccess.open(p, FileAccess.READ)
		if f == null:
			continue
		var size := f.get_length()
		f.close()
		if size != int(e.get("size", -1)):
			DirAccess.remove_absolute(p)
			last_error = "%s: removed truncated cache file" % str(sha).left(12)
			continue
		entries[str(sha)] = e
	_save_index()


func _save_index() -> void:
	var path := dir.path_join(INDEX_FILE)
	var tmp := path + ".tmp"
	var f := FileAccess.open(tmp, FileAccess.WRITE)
	if f == null:
		last_error = "cannot write cache index (error %d)" % FileAccess.get_open_error()
		return
	f.store_string(JSON.stringify({"format": 1, "entries": entries}, "  "))
	f.close()
	DirAccess.rename_absolute(tmp, path)
