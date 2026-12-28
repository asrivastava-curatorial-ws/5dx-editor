class_name FfmpegFeed
extends RefCounted
## One run of the FFmpeg program through a film, from a position to the film's end: its pictures as
## NV12 (brightness, then the two colour differences) and its sound as 48 kHz stereo, each from a
## process of its own. They hand their data over a connection inside this computer (127.0.0.1), which
## Godot reads faster than a pipe. Two threads read ahead by a few pictures and a second and a half of
## sound, and then hold FFmpeg back; the main thread takes what is due and never waits.
##
## start(), take ... , stop(). A run cannot be turned back: FfmpegBackend starts another one to jump.

const SOUND_RATE := 48000
const SOUND_BLOCK := 1024  # stereo samples of 32-bit float: 8 bytes each
const SOUND_BLOCKS := 70  # about 1.5 s
const PICTURE_BYTES := 200_000_000  # what the pictures that wait may take ...
const PICTURES_MIN := 3
const PICTURES_MAX := 14
const CONNECT_MS := 15000

var program := ""
var path := ""
var film: Dictionary = {}  # FfmpegTool.parse_info
var start_s := 0.0
var size := Vector2i.ZERO  # of the pictures that come (the film's, or smaller)
var frame_s := 1.0 / 30.0
var with_sound := false
var hardware := false
var pictures_taken := 0
var pictures_skipped := 0
var _threads: Array[Thread] = []
var _mutex := Mutex.new()
var _picture_room := Semaphore.new()
var _sound_room := Semaphore.new()
var _pictures: Array[Dictionary] = []  # {"time", "y": Image, "uv": Image}
var _sound: Array[PackedVector2Array] = []
var _sound_taken := 0  # samples handed out or dropped so far
var _processes: Array[int] = []
var _quit := false
var _pictures_end := false
var _sound_end := false
var _wanted_s := 0.0  # pictures before this are late: they are not kept


func _init(ffmpeg: String, film_path: String, info: Dictionary, from_s: float, picture: Vector2i) -> void:
	program = ffmpeg
	path = film_path
	film = info
	start_s = maxf(from_s, 0.0)
	size = Vector2i(maxi(picture.x & ~1, 2), maxi(picture.y & ~1, 2))
	var rate: Array = info.get("rate", [30, 1])
	frame_s = float(rate[1]) / maxf(float(rate[0]), 1.0)
	with_sound = bool(info.get("sound", false))
	_wanted_s = start_s


func start() -> void:
	var bytes := size.x * size.y * 3 / 2
	for i in clampi(PICTURE_BYTES / bytes, PICTURES_MIN, PICTURES_MAX):
		_picture_room.post()
	for i in SOUND_BLOCKS:
		_sound_room.post()
	_threads.append(Thread.new())
	_threads[0].start(_read_pictures)
	if with_sound:
		_threads.append(Thread.new())
		_threads[1].start(_read_sound)
	else:
		_sound_end = true


## Ends both processes. The threads end a moment later: is_over() says when.
func stop() -> void:
	_mutex.lock()
	_quit = true
	var running := _processes.duplicate()
	_processes.clear()
	_pictures.clear()
	_sound.clear()
	_mutex.unlock()
	for pid: int in running:
		OS.kill(pid)
	_picture_room.post()
	_sound_room.post()


## True when the threads have ended; they are tidied away then, and the run can be dropped.
func is_over() -> bool:
	for thread in _threads:
		if thread.is_started():
			if thread.is_alive():
				return false
			thread.wait_to_finish()
	return true


## Waits for the threads (the player ends).
func finish() -> void:
	stop()
	for thread in _threads:
		if thread.is_started():
			thread.wait_to_finish()


## The picture due at a time of the film, or {} (none is due, or it is not there yet). Earlier ones are dropped.
func take_picture(time_s: float) -> Dictionary:
	var out := {}
	_mutex.lock()
	_wanted_s = time_s
	while not _pictures.is_empty() and float(_pictures[0]["time"]) <= time_s + 0.001:
		if not out.is_empty():
			pictures_skipped += 1
		out = _pictures.pop_front()
		_picture_room.post()
	if not out.is_empty():
		pictures_taken += 1
	_mutex.unlock()
	return out


## The first picture that waits, whatever its time: what is shown while the film stands still.
func first_picture() -> Dictionary:
	_mutex.lock()
	var out: Dictionary = {}
	if not _pictures.is_empty():
		out = _pictures.pop_front()
		_picture_room.post()
		pictures_taken += 1
	_mutex.unlock()
	return out


func pictures_waiting() -> int:
	_mutex.lock()
	var n := _pictures.size()
	_mutex.unlock()
	return n


## All pictures of the film have been read (or FFmpeg stopped).
func pictures_ended() -> bool:
	return _pictures_end


## Seconds of sound that wait.
func sound_waiting() -> float:
	_mutex.lock()
	var n := _sound.size()
	_mutex.unlock()
	return float(n * SOUND_BLOCK) / SOUND_RATE


func sound_ended() -> bool:
	return _sound_end


## The time in the film of the next sound sample.
func sound_time() -> float:
	return start_s + float(_sound_taken) / SOUND_RATE


## The next block of sound (empty: nothing there yet, or no more: sound_ended()).
func take_sound() -> PackedVector2Array:
	var out := PackedVector2Array()
	_mutex.lock()
	if not _sound.is_empty():
		out = _sound.pop_front()
		_sound_taken += out.size()
		_sound_room.post()
	_mutex.unlock()
	return out


# ------------------------------------------------------------------ the two threads
func _read_pictures() -> void:
	var peer := _run(_picture_arguments())
	var y_bytes := size.x * size.y
	var number := 0
	while peer != null and not _quit:
		var y: Array = peer.get_data(y_bytes)
		if y[0] != OK:
			break
		var uv: Array = peer.get_data(y_bytes / 2)
		if uv[0] != OK:
			break
		var time := start_s + number * frame_s
		number += 1
		if time + frame_s < _wanted_s:
			pictures_skipped += 1
			continue  # it would be late: on to the next
		var picture := {
			"time": time,
			"y": Image.create_from_data(size.x, size.y, false, Image.FORMAT_R8, y[1]),
			"uv": Image.create_from_data(size.x / 2, size.y / 2, false, Image.FORMAT_RG8, uv[1]),
		}
		_picture_room.wait()
		_mutex.lock()
		if not _quit:
			_pictures.append(picture)
		_mutex.unlock()
	_pictures_end = true


func _read_sound() -> void:
	var peer := _run(_sound_arguments())
	while peer != null and not _quit:
		var block: Array = peer.get_data(SOUND_BLOCK * 8)
		if block[0] != OK:
			break
		var samples: PackedVector2Array = (block[1] as PackedByteArray).to_vector2_array()
		_sound_room.wait()
		_mutex.lock()
		if not _quit:
			_sound.append(samples)
		_mutex.unlock()
	_sound_end = true


## Starts FFmpeg with its output sent to a connection of this thread's; null if it ends without one.
func _run(arguments: PackedStringArray) -> StreamPeerTCP:
	var server := TCPServer.new()
	if server.listen(0, "127.0.0.1") != OK:
		return null
	arguments.append("tcp://127.0.0.1:%d" % server.get_local_port())
	_mutex.lock()
	var pid := -1
	if not _quit:
		pid = OS.create_process(program, arguments)
		if pid > 0:
			_processes.append(pid)
	_mutex.unlock()
	var peer: StreamPeerTCP = null
	var deadline := Time.get_ticks_msec() + CONNECT_MS
	while pid > 0 and peer == null and not _quit and Time.get_ticks_msec() < deadline:
		if server.is_connection_available():
			peer = server.take_connection()
		elif not OS.is_process_running(pid):
			break
		else:
			OS.delay_msec(2)
	server.stop()
	return peer


func _picture_arguments() -> PackedStringArray:
	var out: PackedStringArray = ["-v", "quiet", "-nostdin"]
	if hardware:
		out.append_array(["-hwaccel", "auto"])
	var rate: Array = film.get("rate", [30, 1])
	out.append_array(_from_start())
	# a steady frame rate from the start on, the size asked for, and always the range 16-235
	out.append_array([
		"-map", "0:%d" % int(film.get("stream", 0)), "-an", "-sn", "-dn", "-vf",
		"fps=%d/%d:start_time=0,scale=%d:%d:out_range=tv:flags=bilinear,format=nv12" % [rate[0], rate[1], size.x, size.y],
		"-f", "rawvideo", "-pix_fmt", "nv12",
	])
	return out


func _sound_arguments() -> PackedStringArray:
	var out: PackedStringArray = ["-v", "quiet", "-nostdin"]
	out.append_array(_from_start())
	# silence where the film has none, so that the sound's samples count the film's time
	out.append_array([
		"-map", "0:a:0", "-vn", "-sn", "-dn", "-af", "aresample=%d:async=1:first_pts=0" % SOUND_RATE, "-ac", "2",
		"-f", "f32le",
	])
	return out


func _from_start() -> PackedStringArray:
	if start_s <= 0.0:
		return ["-i", path]
	return ["-ss", "%.4f" % start_s, "-i", path]
