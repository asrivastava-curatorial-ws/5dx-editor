extends "res://tests/test_suite.gd"
## Films of this device: how one is probably meant to be shown, what its file says about it (small files
## made here, box by box), FFmpeg's description, the list and its file.

const AT_ONCE := 5000  # milliseconds the background thread may take


# ------------------------------------------------------------------ guessing
func _guess(file_name: String, width: int = 0, height: int = 0, info: Dictionary = {}) -> String:
	var all := {"width": width, "height": height}
	all.merge(info)
	var out := FilmLayout.guess(all, file_name)
	return "%s/%s" % [out["projection"], out["stereo"]]


func test_what_names_say() -> void:
	for pair: Array in [
		["Reef_360_TB.mp4", "360/ou"], ["Coaster 180 SBS.mp4", "180/sbs"], ["VR180-dive-LR.mkv", "180/sbs"],
		["Mars 360 side by side.mp4", "360/sbs"], ["temple.360.top-bottom.webm", "360/ou"],
		["Jungle 3D HSBS.mkv", "flat/sbs"], ["Jungle.3D.Half-OU.mkv", "flat/ou"], ["Moon 360 mono.mp4", "360/mono"],
	]:
		check_eq(_guess(pair[0], 3840, 1920 if "360" in pair[0] else 1080), pair[1], pair[0])
	check_eq(_guess("The Lord of the lr Rings.mp4", 1920, 1080), "flat/mono", "ordinary words are no signs")
	check_eq(_guess("Room 1808.mp4", 1920, 1080), "flat/mono", "180 inside a number neither")


func test_what_shapes_say() -> void:
	for row: Array in [
		[1920, 1080, "flat/mono"], [3840, 1920, "360/mono"], [3840, 3840, "360/ou"], [1440, 1440, "180/mono"],
		[7680, 1920, "360/sbs"], [3840, 1080, "flat/sbs"], [1920, 800, "flat/mono"], [1080, 1920, "flat/mono"],
	]:
		check_eq(_guess("film.mp4", row[0], row[1]), row[2], "%d x %d" % [row[0], row[1]])
	check_eq(_guess("dive 180.mp4", 5760, 2880), "180/sbs", "a name and a shape together")
	check_eq(_guess("dive 360 mono.mp4", 5760, 2880, {"projection": "180", "stereo": "sbs"}), "180/sbs",
		"what the file itself says comes first")


func test_a_choice_stays() -> void:
	var film := Film.new("/films/Reef_360_TB.mp4")
	check_eq(film.title, "Reef 360 TB", "its title")
	film.learn({"width": 3840, "height": 3840, "duration_s": 3725.0})
	check_eq([film.projection, film.stereo], ["360", "ou"], "guessed")
	check_eq(film.facts(), "1:02:05 · 3840 × 3840", "its facts")
	film.choose("180", "sbs", true)
	film.learn({"width": 3840, "height": 3840, "duration_s": 3725.0, "rate": [30000, 1001]})
	var kept := Film.from_dict(JSON.parse_string(JSON.stringify(film.to_dict())))
	check_eq([kept.projection, kept.stereo, kept.swap_eyes, kept.chosen], ["180", "sbs", true, true],
		"what the viewer chose survives a new look and the list's file")
	check_eq(kept.info["rate"], [30000, 1001], "whole numbers stay whole")
	check(Film.is_film("a.MKV") and not Film.is_film("a.txt") and not Film.is_film("._a.mp4"), "what counts as a film")


# ------------------------------------------------------------------ what the file itself says: MP4
func _be(value: int, size: int) -> PackedByteArray:
	var out := PackedByteArray()
	for i in size:
		out.append((value >> (8 * (size - 1 - i))) & 0xFF)
	return out


func _box(name: String, parts: Array) -> PackedByteArray:
	var body := PackedByteArray()
	for part: PackedByteArray in parts:
		body.append_array(part)
	return _be(body.size() + 8, 4) + name.to_ascii_buffer() + body


func _zeros(size: int) -> PackedByteArray:
	var out := PackedByteArray()
	out.resize(size)
	return out


## An MP4 file of one track with nothing in it but its description. layout: boxes for the sample entry.
func _mp4(width: int, height: int, layout: Array, in_track: Array = [], turn: Array = [0x00010000, 0]) -> String:
	var entry: Array = [_zeros(24), _be(width, 2), _be(height, 2), _zeros(50)]
	entry.append_array(layout)
	var stsd := _box("stsd", [_zeros(4), _be(1, 4), _box("hvc1", entry)])
	var stts := _box("stts", [_zeros(4), _be(1, 4), _be(300, 4), _be(1001, 4)])
	var media := _box("mdia", [
		_box("mdhd", [_zeros(12), _be(30000, 4), _be(300300, 4), _zeros(4)]),
		_box("hdlr", [_zeros(8), "vide".to_ascii_buffer(), _zeros(13)]),
		_box("minf", [_box("stbl", [stsd, stts])]),
	])
	var tkhd := _box("tkhd", [_zeros(40), _be(turn[0], 4), _be(turn[1], 4), _zeros(36)])
	var track: Array = [tkhd, media]
	track.append_array(in_track)
	var movie := _box("moov", [_box("mvhd", [_zeros(12), _be(1000, 4), _be(10010, 4), _zeros(80)]), _box("trak", track)])
	var path := temp_dir("probe").path_join("film.mp4")
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_buffer(_box("ftyp", ["isom".to_ascii_buffer(), _zeros(4)]))
	file.store_buffer(_box("mdat", [_zeros(1000)]))
	file.store_buffer(movie)
	file.close()
	return path


func test_mp4_facts_and_spherical_boxes() -> void:
	var plain := FilmProbe.look_at_film(_mp4(3840, 1920, []))
	check(bool(plain["ok"]), "read: %s" % plain["error"])
	check_eq([plain["width"], plain["height"], plain["codec"]], [3840, 1920, "hevc"], "size and coding")
	check_near(plain["duration_s"], 10.01, 1e-6, "length")
	check_eq(plain["rate"], [30000, 1001], "29.97 pictures a second")
	check_eq([plain["projection"], plain["stereo"]], ["", ""], "it does not say how it is shown")
	var equi := _box("equi", [_zeros(20)])
	var whole := FilmProbe.look_at_film(_mp4(3840, 3840, [
		_box("st3d", [_zeros(4), _be(1, 1)]), _box("sv3d", [_box("proj", [_box("prhd", [_zeros(16)]), equi])])]))
	check_eq([whole["projection"], whole["stereo"]], ["360", "ou"], "st3d and sv3d: a 360 film, one eye above the other")
	var half_equi := _box("equi", [_zeros(12), _be(0x40000000, 4), _be(0x40000000, 4)])
	var half := FilmProbe.look_at_film(_mp4(5760, 2880, [
		_box("st3d", [_zeros(4), _be(2, 1)]), _box("sv3d", [_box("proj", [half_equi])])]))
	check_eq([half["projection"], half["stereo"]], ["180", "sbs"], "a quarter missing on each side: 180")
	var mesh := FilmProbe.look_at_film(_mp4(5760, 2880, [_box("sv3d", [_box("proj", [_box("mshp", [_zeros(40)])])])]))
	check_eq(mesh["projection"], "180", "a mesh: what VR180 cameras write")


func test_mp4_older_marks_and_a_turned_phone() -> void:
	var xml := (
		"<rdf:SphericalVideo><GSpherical:ProjectionType>equirectangular</GSpherical:ProjectionType>"
		+ "<GSpherical:StereoMode>top-bottom</GSpherical:StereoMode></rdf:SphericalVideo>")
	var mark := _box("uuid", [FilmProbe.SPHERICAL_V1.hex_decode(), xml.to_utf8_buffer()])
	var old := FilmProbe.look_at_film(_mp4(3840, 3840, [], [mark]))
	check_eq([old["projection"], old["stereo"]], ["360", "ou"], "spherical video version 1")
	var phone := FilmProbe.look_at_film(_mp4(1920, 1080, [], [], [0, 0x00010000]))
	check_eq([phone["width"], phone["height"]], [1080, 1920], "held upright: width and height as it is seen")


func test_files_that_are_no_films() -> void:
	var folder := temp_dir("nofilm")
	for pair: Array in [["empty.mp4", ""], ["text.mp4", "this is not a film at all, only words"]]:
		var path := folder.path_join(pair[0])
		var file := FileAccess.open(path, FileAccess.WRITE)
		file.store_string(pair[1])
		file.close()
		var info := FilmProbe.look_at_film(path)
		check(not bool(info["ok"]) and not str(info["error"]).is_empty(), "%s: %s" % [pair[0], info["error"]])
	check(not bool(FilmProbe.look_at_film(folder.path_join("none.mp4"))["ok"]), "a file that is not there")
	# a box that says it is longer than the file: the reading ends, it does not run on
	var broken := folder.path_join("broken.mp4")
	var file := FileAccess.open(broken, FileAccess.WRITE)
	file.store_buffer(_box("ftyp", [_zeros(8)]) + _be(0x7FFFFFFF, 4) + "moov".to_ascii_buffer() + _zeros(64))
	file.close()
	check(not bool(FilmProbe.look_at_film(broken)["ok"]), "a file that was cut off")


# ------------------------------------------------------------------ Matroska, WebM
func _ebml(id: int, body: PackedByteArray) -> PackedByteArray:
	var bytes := 1
	while id >> (8 * bytes) > 0:
		bytes += 1
	return _be(id, bytes) + _be(0x10000000 | body.size(), 4) + body


func _doubled(value: float) -> PackedByteArray:
	var bytes := PackedByteArray()
	bytes.resize(8)
	bytes.encode_double(0, value)
	bytes.reverse()
	return bytes


func test_matroska() -> void:
	var quarters := _zeros(12) + _be(0x40000000, 4) + _be(0x40000000, 4)
	var projection := _ebml(0x7670, _ebml(0x7671, _be(1, 1)) + _ebml(0x7672, quarters))
	var video := _ebml(0xE0, _ebml(0xB0, _be(5760, 2)) + _ebml(0xBA, _be(2880, 2)) + _ebml(0x53B8, _be(1, 1)) + projection)
	var track := _ebml(0xAE, (
		_ebml(0x83, _be(1, 1)) + _ebml(0x86, "V_VP9".to_ascii_buffer()) + _ebml(0x23E383, _be(16683333, 4)) + video))
	var sound := _ebml(0xAE, _ebml(0x83, _be(2, 1)) + _ebml(0x86, "A_OPUS".to_ascii_buffer()))
	var facts := _ebml(0x1549A966, _ebml(0x2AD7B1, _be(1000000, 3)) + _ebml(0x4489, _doubled(61500.0)))
	var segment := _ebml(0x18538067, facts + _ebml(0x1654AE6B, track + sound))
	var path := temp_dir("mkv").path_join("film.webm")
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_buffer(_ebml(0x1A45DFA3, _zeros(8)) + segment)
	file.close()
	var info := FilmProbe.look_at_film(path)
	check(bool(info["ok"]), "read: %s" % info["error"])
	check_eq([info["width"], info["height"], info["codec"], info["sound"]], [5760, 2880, "vp9", true], "what is in it")
	check_eq([info["projection"], info["stereo"]], ["180", "sbs"], "how it is shown")
	check_near(info["duration_s"], 61.5, 1e-6, "length")
	check_eq(info["rate"], [60000, 1001], "59.94 pictures a second")


# ------------------------------------------------------------------ FFmpeg's description
# gdlint: disable=max-line-length
func test_ffmpeg_descriptions() -> void:
	var info := FfmpegTool.parse_info("""
Input #0, mov,mp4,m4a,3gp,3g2,mj2, from 'reef.mp4':
  Duration: 00:01:12.01, start: 0.000000, bitrate: 51 kb/s
  Stream #0:0[0x1](und): Video: hevc (Main 10) (hvc1 / 0x31637668), yuv420p10le(tv, bt2020nc/bt2020/smpte2084, progressive), 7680x3840 [SAR 1:1 DAR 2:1], 23 kb/s, 59.94 fps, 59.94 tbr, 30k tbn (default)
    Metadata:
      handler_name    : VideoHandler
    Side data:
      stereo3d: top and bottom, view: packed, primary eye: none
      spherical: equirectangular (0.000000/0.000000/0.000000)
  Stream #0:1[0x2](und): Audio: aac (LC) (mp4a / 0x6134706D), 48000 Hz, stereo, fltp, 18 kb/s (default)
At least one output file must be specified
""")
	check(bool(info["ok"]), "understood")
	check_eq([info["width"], info["height"], info["codec"], info["rate"]], [7680, 3840, "hevc", [60000, 1001]], "picture")
	check_eq([info["projection"], info["stereo"], info["sound"], info["hdr"]], ["360", "ou", true, true], "360, 3D, HDR")
	check_near(info["duration_s"], 72.01, 1e-6, "length")
	var phone := FfmpegTool.parse_info("""
  Duration: 00:00:05.00, start: 0.000000, bitrate: 51 kb/s
  Stream #0:0: Video: h264 (High), yuvj420p(pc, bt470bg/bt470bg/smpte170m, progressive), 1920x1080, 25 fps, 25 tbr, 12800 tbn
    Side data:
      displaymatrix: rotation of -90.00 degrees
""")
	check_eq([phone["width"], phone["height"], phone["full_range"], phone["sound"]], [1080, 1920, true, false],
		"a phone held upright, full range, without sound")
	var cover := FfmpegTool.parse_info("""
  Stream #0:0: Audio: mp3, 44100 Hz, stereo, fltp, 128 kb/s
  Stream #0:1: Video: mjpeg (Baseline), yuvj420p(pc, bt470bg/unknown/unknown), 600x600, 90k tbr, 90k tbn (attached pic)
""")
	check(not bool(cover["ok"]), "the picture on a piece of music is no film")
	var bad := FfmpegTool.parse_info("broken.mp4: Invalid data found when processing input")
	check(not bool(bad["ok"]) and str(bad["error"]).contains("Invalid data"), "an error: %s" % bad["error"])


# gdlint: enable=max-line-length
func test_frame_rates_and_colours() -> void:
	check_eq(FfmpegTool.frame_rate(23.98), [24000, 1001], "23.976")
	check_eq(FfmpegTool.frame_rate(25.0), [25, 1], "25")
	check_eq(FfmpegTool.frame_rate(59.94), [60000, 1001], "59.94")
	check_eq(FfmpegTool.matrix_of("", 1080), "bt709", "nothing said, a large picture")
	check_eq(FfmpegTool.matrix_of("", 480), "bt601", "nothing said, a small one")


# ------------------------------------------------------------------ the list
func _wait(library: FilmLibrary, films: int) -> void:
	var until := Time.get_ticks_msec() + AT_ONCE
	while Time.get_ticks_msec() < until:
		library.process()
		var known := 0
		for film in library.films:
			known += 1 if film.looked_at else 0
		if known == films:
			return
		OS.delay_msec(5)


func test_the_list_of_films() -> void:
	var folder := temp_dir("library")
	var own := folder.path_join("own")
	var shelf := folder.path_join("shelf")
	DirAccess.make_dir_recursive_absolute(shelf.path_join("more"))
	DirAccess.make_dir_recursive_absolute(own)
	var film := _mp4(3840, 3840, [_box("st3d", [_zeros(4), _be(1, 1)])])
	for place in ["shelf/B 360.mp4", "shelf/more/a.mp4", "shelf/notes.txt", "own/c 180 SBS.mp4"]:
		DirAccess.copy_absolute(film, folder.path_join(place))
	var file := folder.path_join("films.json")
	var library := FilmLibrary.new()
	library.open(own, PackedStringArray([shelf]), "", file, folder.path_join("stills"))
	_wait(library, 3)
	var titles: Array = library.shown().map(func(f: Film) -> String: return f.title)
	check_eq(titles, ["a", "B 360", "c 180 SBS"], "found, also in folders inside, in order")
	var first := library.find(shelf.path_join("B 360.mp4"))
	check_eq([first.projection, first.stereo, first.guessed_by], ["360", "ou", "the file says so"], "looked at")
	first.choose("180", "mono", false)
	library.remove(library.find(shelf.path_join("more/a.mp4")))
	check_eq([library.shown().size(), library.hidden_count()], [2, 1], "out of the list, but the file stays")
	check(FileAccess.file_exists(shelf.path_join("more/a.mp4")), "of course")
	var other := folder.path_join("elsewhere.mp4")
	DirAccess.copy_absolute(film, other)
	library.add(other)
	check_eq(library.shown().size(), 3, "one from elsewhere")
	library.shutdown()

	var again := FilmLibrary.new()
	again.open(own, PackedStringArray([shelf]), "", file, folder.path_join("stills"))
	check_eq([again.shown().size(), again.hidden_count()], [3, 1], "the same after a new start")
	check_eq(again.find(first.path).projection, "180", "with what the viewer chose")
	again.show_hidden()
	check_eq(again.shown().size(), 4, "all of them again")
	var mine := again.find(own.path_join("c 180 SBS.mp4"))
	check(again.is_own(mine), "the player's own copy")
	again.remove(mine)
	check(not FileAccess.file_exists(mine.path), "is deleted with its place in the list")
	again.shutdown()
