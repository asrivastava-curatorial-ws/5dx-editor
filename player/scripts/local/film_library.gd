class_name FilmLibrary
extends RefCounted
## The films of this device: those in its film folders, and those opened from elsewhere. The list is
## kept in films.json with what the viewer chose for each film, so a film is added (or removed) once.
## What a film is and a small still of it are found out in the background, one film after the other.

signal changed
signal film_known(film: Film)

const FILE := "user://films.json"
const STILLS := "user://stills"
const DEEPEST := 3
const MOST := 500

var films: Array[Film] = []
var folders: PackedStringArray = []  # looked through at every start
var added_folders: PackedStringArray = []  # ... of which the viewer added these
var own_folder := ""  # where films copied to this device go
var ffmpeg := ""
var _file := FILE
var _stills := STILLS
var _thread: Thread = null
var _mutex := Mutex.new()
var _wake := Semaphore.new()
var _jobs: Array[Dictionary] = []
var _results: Array[Dictionary] = []
var _quit := false
var _unsaved := false


## Reads the list and looks through the folders. program: FFmpeg ("" on a headset).
func open(
	own: String, places: PackedStringArray, program: String, file: String = FILE, stills: String = STILLS
) -> void:
	own_folder = own
	ffmpeg = program
	_file = file
	_stills = stills
	DirAccess.make_dir_recursive_absolute(own_folder)
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(_stills))
	_load()
	folders = PackedStringArray([own_folder])
	for place in places + added_folders:
		if not place in folders:
			folders.append(place)
	scan()


## Looks through the folders again. Films that are gone are dropped; the viewer's choices are kept for
## the ones that are only out of reach (a stick that was pulled out) until the list is saved without them.
func scan() -> void:
	var there := {}
	for folder in folders:
		_look_into(folder, 0, there)
	var kept: Array[Film] = []
	for film in films:
		if there.has(film.path):
			there.erase(film.path)
			kept.append(film)
		elif FileAccess.file_exists(film.path):
			kept.append(film)  # opened from elsewhere
	films = kept
	for path: String in there:
		if films.size() < MOST:
			films.append(Film.new(path))
	for film in films:
		_check(film)
	_sort()
	changed.emit()


func _look_into(folder: String, depth: int, there: Dictionary) -> void:
	var dir := DirAccess.open(folder)
	if dir == null:
		return
	for name in dir.get_files():
		if Film.is_film(name) and there.size() < MOST:
			there[folder.path_join(name)] = true
	if depth >= DEEPEST:
		return
	for name in dir.get_directories():
		if not name.begins_with("."):
			_look_into(folder.path_join(name), depth + 1, there)


## Films the list shows.
func shown() -> Array[Film]:
	var out: Array[Film] = []
	for film in films:
		if not film.hidden:
			out.append(film)
	return out


func find(path: String) -> Film:
	for film in films:
		if film.path == path:
			return film
	return null


## A film from anywhere, for good (it stays in the list until it is removed).
func add(path: String) -> Film:
	var film := find(path)
	if film == null:
		film = Film.new(path)
		films.append(film)
		_sort()
	film.hidden = false
	_check(film)
	save_soon()
	changed.emit()
	return film


func add_folder(folder: String) -> void:
	if not folder in folders:
		folders.append(folder)
	if not folder in added_folders:
		added_folders.append(folder)
	save_soon()
	scan()


func drop_folder(folder: String) -> void:
	for list: PackedStringArray in [folders, added_folders]:
		if folder in list:
			list.remove_at(list.find(folder))
	var kept: Array[Film] = []
	for film in films:
		if not film.path.begins_with(folder.path_join("")):
			kept.append(film)
	films = kept
	save_soon()
	scan()


## Takes a film out of the list; one that lies in this player's own folder is deleted with it.
func remove(film: Film) -> void:
	if is_own(film):
		DirAccess.remove_absolute(film.path)
		films.erase(film)
	elif _in_a_folder(film):
		film.hidden = true  # it would come back with the next look into the folder
	else:
		films.erase(film)
	save_soon()
	changed.emit()


## True for a film this player keeps itself: removing it deletes the file.
func is_own(film: Film) -> bool:
	return film.path.begins_with(own_folder.path_join(""))


## Shows the films again that were taken out of the list.
func show_hidden() -> void:
	for film in films:
		film.hidden = false
	save_soon()
	changed.emit()


func hidden_count() -> int:
	return films.size() - shown().size()


func _in_a_folder(film: Film) -> bool:
	for folder in folders:
		if film.path.begins_with(folder.path_join("")):
			return true
	return false


func _sort() -> void:
	films.sort_custom(func(a: Film, b: Film) -> bool: return a.title.naturalnocasecmp_to(b.title) < 0)


# ------------------------------------------------------------------ finding out what a film is
## Has a film looked at if it is new, or another file than last time.
func _check(film: Film) -> void:
	var file := FileAccess.open(film.path, FileAccess.READ)
	var size := file.get_length() if file != null else 0
	var time := int(FileAccess.get_modified_time(film.path))
	if film.looked_at and film.bytes == size and film.changed == time:
		return
	film.bytes = size
	film.changed = time
	ask(film)


## Asks for what a film is, and its still. Before others if first is true.
func ask(film: Film, first: bool = false) -> void:
	var job := {"path": film.path, "chosen": [film.projection, film.stereo] if film.chosen else []}
	_mutex.lock()
	if first:
		_jobs.push_front(job)
	else:
		_jobs.append(job)
	_mutex.unlock()
	if _thread == null:
		_thread = Thread.new()
		_thread.start(_work)
	_wake.post()


## Films that still wait to be looked at.
func waiting() -> int:
	_mutex.lock()
	var n := _jobs.size()
	_mutex.unlock()
	return n


## Call every frame: takes over what the background thread found out, and saves the list when needed.
func process() -> void:
	_mutex.lock()
	var results := _results
	_results = []
	_mutex.unlock()
	for result in results:
		var film := find(result["path"])
		if film == null:
			continue
		film.learn(result["info"])
		film.still = result["still"]
		film_known.emit(film)
	if not results.is_empty():
		_unsaved = true
		changed.emit()
	if _unsaved:
		_unsaved = false
		_save()


func shutdown() -> void:
	_quit = true
	_wake.post()
	if _thread != null and _thread.is_started():
		_thread.wait_to_finish()
	_thread = null
	_save()


func _work() -> void:
	while not _quit:
		_mutex.lock()
		var job: Dictionary = _jobs.pop_front() if not _jobs.is_empty() else {}
		_mutex.unlock()
		if job.is_empty():
			_wake.wait()
			continue
		var path: String = job["path"]
		var info := look_at_film(path, ffmpeg)
		var still := _make_still(path, info, job["chosen"]) if bool(info["ok"]) else ""
		_mutex.lock()
		_results.append({"path": path, "info": info, "still": still})
		_mutex.unlock()


## Everything there is to know about a film: from FFmpeg or Android, and from the file itself.
static func look_at_film(path: String, program: String) -> Dictionary:
	var own := FilmProbe.look_at_film(path)
	var info := own
	if not program.is_empty():
		info = FfmpegTool.look_at_film(program, path)
	elif OS.get_name() == "Android" and path.get_extension().to_lower() != "ogv":
		info = AndroidPlayer.look_at_film(path)
		for key: String in ["codec", "fps", "rate"]:
			info[key] = own[key]
	if not bool(info["ok"]) and bool(own["ok"]):
		info = own
	for key: String in ["projection", "stereo"]:
		if str(info[key]).is_empty():
			info[key] = own[key]
	if own.has("swap_eyes"):
		info["swap_eyes"] = own["swap_eyes"]
	if float(info["duration_s"]) <= 0.0:
		info["duration_s"] = own["duration_s"]
	return info


func _make_still(path: String, info: Dictionary, chosen: Array) -> String:
	var to := ProjectSettings.globalize_path(_stills).path_join((path + str(info["duration_s"])).md5_text() + ".jpg")
	if FileAccess.file_exists(to):
		return to
	var film := info.duplicate()
	var layout := FilmLayout.guess(info, path)
	film["projection"] = layout["projection"] if chosen.is_empty() else chosen[0]
	film["stereo"] = layout["stereo"] if chosen.is_empty() else chosen[1]
	var done := false
	if not ffmpeg.is_empty():
		done = FfmpegTool.still(ffmpeg, film, path, to)
	elif OS.get_name() == "Android" and path.get_extension().to_lower() != "ogv":
		done = AndroidPlayer.still(film, path, to)
	return to if done else ""


# ------------------------------------------------------------------ the list's file
func save_soon() -> void:
	_unsaved = true


func _save() -> void:
	var list: Array = []
	for film in films:
		list.append(film.to_dict())
	var file := FileAccess.open(_file, FileAccess.WRITE)
	if file == null:
		push_warning("cannot write %s (error %d)" % [_file, FileAccess.get_open_error()])
		return
	file.store_string(JSON.stringify({"format": 1, "folders": Array(added_folders), "films": list}, "  "))


func _load() -> void:
	films = []
	added_folders = PackedStringArray()
	if not FileAccess.file_exists(_file):
		return
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(_file))
	if typeof(parsed) != TYPE_DICTIONARY:
		push_warning("%s cannot be read: the list of films starts afresh" % _file)
		return
	var data: Dictionary = parsed
	for folder: Variant in data.get("folders", []):
		added_folders.append(str(folder))
	for entry: Variant in data.get("films", []):
		if typeof(entry) == TYPE_DICTIONARY and not str(entry.get("path", "")).is_empty():
			films.append(Film.from_dict(entry))
