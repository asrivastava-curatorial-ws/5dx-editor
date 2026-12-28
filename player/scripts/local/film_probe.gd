class_name FilmProbe
extends RefCounted
## Reads what a film's own file says about it, without decoding it: MP4/MOV, Matroska/WebM and Ogg
## Theora. Above all how it is meant to be shown - 180 or 360, 3D side by side or over-under - which
## cameras and stitching programs write into the file, and FFmpeg and Android do not always pass on.
## The answer has the keys of FfmpegTool.parse_info; what the file does not say stays empty.

const MP4_INSIDE := ["moov", "trak", "mdia", "minf", "stbl"]
const MP4_VIDEO_ENTRY := 78  # bytes of a video sample description before the boxes inside it
const SPHERICAL_V1 := "ffcc8263f8554a938814587a02521fdd"
const MP4_CODECS := {
	"avc1": "h264", "avc3": "h264", "hvc1": "hevc", "hev1": "hevc", "dvh1": "hevc", "dvhe": "hevc", "av01": "av1",
	"vp09": "vp9", "vp08": "vp8", "mp4v": "mpeg4", "apch": "prores", "apcn": "prores", "apcs": "prores", "ap4h": "prores",
}
const MKV_CODECS := {
	"V_MPEG4/ISO/AVC": "h264", "V_MPEGH/ISO/HEVC": "hevc", "V_AV1": "av1", "V_VP9": "vp9", "V_VP8": "vp8",
	"V_THEORA": "theora",
}
const MKV_SEGMENT := 0x18538067
const MKV_INFO := 0x1549A966
const MKV_TRACKS := 0x1654AE6B
const MKV_CLUSTER := 0x1F43B675
const MKV_CUES := 0x1C53BB6B
const SMALL_BOX := 1 << 20


static func look_at_film(path: String) -> Dictionary:
	var info := FfmpegTool.parse_info("")
	info["error"] = ""
	info["rate"] = [0, 1]
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		info["error"] = "cannot open the file"
		return info
	file.big_endian = true
	var head := file.get_buffer(12)
	if head.size() < 12:
		info["error"] = "the file is empty"
	elif head.slice(4, 8).get_string_from_ascii() in ["ftyp", "moov", "mdat", "free", "skip", "wide"]:
		_mp4(file, 0, file.get_length(), info, {})
	elif head.decode_u32(0) == 0xA3DF451A:  # 1A 45 DF A3
		_mkv(file, info)
	elif head.slice(0, 4).get_string_from_ascii() == "OggS":
		_ogg(file, info)
	else:
		info["error"] = "not a kind of file the player reads by itself"
	info["ok"] = int(info["width"]) > 0 and int(info["height"]) > 0
	if bool(info["ok"]) and int(info["rotation"]) % 180 != 0:
		var width: int = info["width"]
		info["width"] = info["height"]
		info["height"] = width
	return info


# ------------------------------------------------------------------ MP4, MOV
static func _mp4(file: FileAccess, start: int, end: int, info: Dictionary, track: Dictionary) -> void:
	var at := start
	while at + 8 <= end:
		file.seek(at)
		var size := file.get_32()
		var name := file.get_buffer(4).get_string_from_ascii()
		var body := at + 8
		if size == 1:
			size = file.get_64()
			body += 8
		elif size == 0:
			size = end - at
		if size < body - at or at + size > end:
			return
		_mp4_box(file, name, body, at + size, info, track)
		at += size


static func _mp4_box(
	file: FileAccess, name: String, body: int, end: int, info: Dictionary, track: Dictionary
) -> void:
	if name == "trak":
		var own := {}
		_mp4(file, body, end, info, own)
		_mp4_track(own, info)
	elif name in MP4_INSIDE:
		_mp4(file, body, end, info, track)
	elif name == "mvhd":
		file.seek(body)
		var long := file.get_8() == 1
		file.seek(body + (20 if long else 12))
		var scale := file.get_32()
		var length := file.get_64() if long else file.get_32()
		if scale > 0:
			info["duration_s"] = float(length) / scale
	elif name == "hdlr":
		file.seek(body + 8)
		track["kind"] = file.get_buffer(4).get_string_from_ascii()
	elif name == "tkhd":
		file.seek(body)
		var matrix := body + (52 if file.get_8() == 1 else 40)
		file.seek(matrix)
		track["rotation"] = _mp4_rotation(file.get_32(), file.get_32())
	elif name == "mdhd":
		file.seek(body)
		var long := file.get_8() == 1
		file.seek(body + (20 if long else 12))
		var scale := file.get_32()
		var length := file.get_64() if long else file.get_32()
		if scale > 0:
			track["duration_s"] = float(length) / scale
	elif name == "stts":
		file.seek(body + 4)
		var samples := 0
		for i in mini(file.get_32(), 100000):
			samples += file.get_32()
			file.get_32()
		track["samples"] = samples
	elif name == "stsd":
		_mp4(file, body + 8, end, info, track)
	elif name in MP4_CODECS:
		file.seek(body + 24)
		track["width"] = file.get_16()
		track["height"] = file.get_16()
		track["codec"] = MP4_CODECS[name]
		_mp4(file, body + MP4_VIDEO_ENTRY, end, info, track)
	elif end - body < SMALL_BOX:
		_mp4_layout(file, name, body, end, info, track)


## The boxes that say how a picture is meant to be shown: st3d and sv3d (Google's spherical video
## version 2, also what FFmpeg writes), and version 1, a piece of XML in a box of its own.
static func _mp4_layout(
	file: FileAccess, name: String, body: int, end: int, info: Dictionary, track: Dictionary
) -> void:
	match name:
		"st3d":
			file.seek(body + 4)
			match file.get_8():
				0:
					track["stereo"] = "mono"
				1:
					track["stereo"] = "ou"
				2:
					track["stereo"] = "sbs"
				4:
					track["stereo"] = "sbs"
					track["swap_eyes"] = true
		"sv3d", "proj":
			_mp4(file, body, end, info, track)
		"equi":
			file.seek(body + 12)  # after the version and the parts left out at the top and the bottom
			var left := file.get_32() / 4294967296.0
			var right := file.get_32() / 4294967296.0
			track["projection"] = "180" if left + right > 0.4 else "360"
		"mshp":
			track["projection"] = "180"  # a mesh: how VR180 cameras store their half sphere
		"uuid":
			file.seek(body)
			if file.get_buffer(16).hex_encode() == SPHERICAL_V1:
				_xml_layout(file.get_buffer(end - body - 16).get_string_from_utf8(), track)


static func _xml_layout(xml: String, track: Dictionary) -> void:
	if not xml.contains("equirectangular"):
		return
	track["projection"] = "360"
	var full := _xml_number(xml, "FullPanoWidthPixels")
	var used := _xml_number(xml, "CroppedAreaImageWidthPixels")
	if full > 0.0 and used > 0.0 and used / full < 0.6:
		track["projection"] = "180"
	if xml.contains("top-bottom"):
		track["stereo"] = "ou"
	elif xml.contains("left-right"):
		track["stereo"] = "sbs"


static func _xml_number(xml: String, tag: String) -> float:
	var at := xml.find(tag + ">")
	return xml.substr(at + tag.length() + 1, 12).to_float() if at >= 0 else 0.0


## The turn a phone writes into the track's matrix, in degrees as FFmpeg counts them.
static func _mp4_rotation(a: int, b: int) -> int:
	if a == 0x00010000:
		return 0
	if a == 0xFFFF0000:
		return 180
	return -90 if b == 0x00010000 else (90 if b == 0xFFFF0000 else 0)


static func _mp4_track(track: Dictionary, info: Dictionary) -> void:
	if str(track.get("kind", "")) == "soun":
		info["sound"] = true
	if str(track.get("kind", "")) != "vide" or int(info["width"]) > 0:
		return
	for key: String in ["width", "height", "codec", "rotation", "projection", "stereo", "swap_eyes"]:
		if track.has(key):
			info[key] = track[key]
	var length := float(track.get("duration_s", 0.0))
	if length > 0.0:
		info["duration_s"] = length
		_rate(info, float(track.get("samples", 0)) / length)


static func _rate(info: Dictionary, fps: float) -> void:
	if fps > 0.5 and fps < 300.0:
		info["rate"] = FfmpegTool.frame_rate(fps)
		info["fps"] = float(info["rate"][0]) / float(info["rate"][1])


# ------------------------------------------------------------------ Matroska, WebM
static func _mkv(file: FileAccess, info: Dictionary) -> void:
	file.seek(0)
	var length := file.get_length()
	var scale := 1000000.0
	while file.get_position() + 2 < length:
		var id := _mkv_id(file)
		var size := _mkv_size(file)
		var body := file.get_position()
		match id:
			MKV_SEGMENT:
				continue  # what is inside comes next
			MKV_CLUSTER, MKV_CUES, 0:
				return
			MKV_INFO:
				var found := _mkv_numbers(file, body + size)
				scale = float(found.get(0x2AD7B1, scale))
				info["duration_s"] = float(found.get(0x4489, 0.0)) * scale / 1e9
			MKV_TRACKS:
				while file.get_position() < body + size:
					var inner := _mkv_id(file)
					var inner_size := _mkv_size(file)
					var inner_body := file.get_position()
					if inner == 0xAE:
						_mkv_track(file, inner_body + inner_size, info)
					file.seek(inner_body + inner_size)
		if size < 0:
			return
		file.seek(body + size)


static func _mkv_track(file: FileAccess, end: int, info: Dictionary) -> void:
	var track := _mkv_numbers(file, end)
	if int(track.get(0x83, 0)) == 2:
		info["sound"] = true
	if int(track.get(0x83, 0)) != 1 or int(info["width"]) > 0:
		return
	info["codec"] = str(MKV_CODECS.get(str(track.get(0x86, "")), str(track.get(0x86, "")).to_lower()))
	info["width"] = int(track.get(0xB0, 0))
	info["height"] = int(track.get(0xBA, 0))
	if float(track.get(0x23E383, 0)) > 0.0:
		_rate(info, 1e9 / float(track[0x23E383]))
	match int(track.get(0x53B8, -1)):  # StereoMode
		0:
			info["stereo"] = "mono"
		1:
			info["stereo"] = "sbs"
		11:
			info["stereo"] = "sbs"
			info["swap_eyes"] = true
		3:
			info["stereo"] = "ou"
		2:
			info["stereo"] = "ou"
			info["swap_eyes"] = true
	match int(track.get(0x7671, 0)):  # ProjectionType
		1:
			info["projection"] = "360"
			var private: PackedByteArray = track.get(0x7672, PackedByteArray())
			if private.size() >= 20:
				var bounds := _big_endian(private, 12) + _big_endian(private, 16)
				if bounds / 4294967296.0 > 0.4:
					info["projection"] = "180"
		3:
			info["projection"] = "180"


## The values up to a place in the file, by their number; what holds others (video, projection) is opened.
static func _mkv_numbers(file: FileAccess, end: int) -> Dictionary:
	var out := {}
	while file.get_position() < end:
		var id := _mkv_id(file)
		var size := _mkv_size(file)
		if id == 0 or size < 0 or size > SMALL_BOX:
			break
		match id:
			0xE0, 0x7670:  # Video, Projection: go on inside
				continue
			0x86:  # CodecID
				out[id] = file.get_buffer(size).get_string_from_ascii()
			0x7672:  # ProjectionPrivate
				out[id] = file.get_buffer(size)
			0x4489:  # Duration
				out[id] = file.get_float() if size == 4 else file.get_double()
			0x83, 0xB0, 0xBA, 0x23E383, 0x53B8, 0x7671, 0x2AD7B1:
				var number := 0
				for byte in file.get_buffer(size):
					number = (number << 8) | byte
				out[id] = number
			_:
				file.seek(file.get_position() + size)
	file.seek(end)
	return out


static func _mkv_id(file: FileAccess) -> int:
	var first := file.get_8()
	var out := first
	var mask := 0x80
	while mask > 0x08 and first & mask == 0:
		mask >>= 1
		out = (out << 8) | file.get_8()
	return out if first & mask != 0 else 0


## A length; -1: unknown (a file that was never finished).
static func _mkv_size(file: FileAccess) -> int:
	var first := file.get_8()
	var mask := 0x80
	var more := 0
	while mask > 0 and first & mask == 0:
		mask >>= 1
		more += 1
	if mask == 0:
		return -1
	var out := first & (mask - 1)
	var unknown := out == mask - 1
	for i in more:
		var byte := file.get_8()
		unknown = unknown and byte == 0xFF
		out = (out << 8) | byte
	return -1 if unknown else out


static func _big_endian(bytes: PackedByteArray, at: int) -> int:
	return (bytes[at] << 24) | (bytes[at + 1] << 16) | (bytes[at + 2] << 8) | bytes[at + 3]


# ------------------------------------------------------------------ Ogg Theora
static func _ogg(file: FileAccess, info: Dictionary) -> void:
	var at := 0
	var serial := -1
	var header := PackedByteArray()
	for i in 32:
		file.seek(at)
		var page := file.get_buffer(27)
		if page.size() < 27 or page.slice(0, 4).get_string_from_ascii() != "OggS":
			break
		var lacing := file.get_buffer(page[26])
		var size := 0
		for part in lacing:
			size += part
		var data := file.get_buffer(size)
		if data.size() > 42 and data[0] == 0x80 and data.slice(1, 7).get_string_from_ascii() == "theora":
			header = data
			serial = page.decode_u32(14)
		elif data.size() > 7 and data[0] == 1 and data.slice(1, 7).get_string_from_ascii() == "vorbis":
			info["sound"] = true
		at += 27 + page[26] + size
	if header.is_empty():
		info["error"] = "no Theora video in this Ogg file"
		return
	info["codec"] = "theora"
	info["width"] = (header[14] << 16) | (header[15] << 8) | header[16]
	info["height"] = (header[17] << 16) | (header[18] << 8) | header[19]
	var numerator := _big_endian(header, 22)
	var denominator := maxi(_big_endian(header, 26), 1)
	_rate(info, float(numerator) / denominator)
	var shift := ((header[40] & 3) << 3) | (header[41] >> 5)
	var last := _ogg_last(file, serial)
	if last >= 0 and numerator > 0:
		var frames := (last >> shift) + (last & ((1 << shift) - 1))
		info["duration_s"] = float(frames) * denominator / numerator


## The position (granule) of the video's last page.
static func _ogg_last(file: FileAccess, serial: int) -> int:
	var length := file.get_length()
	var window := mini(length, 1 << 20)
	file.seek(length - window)
	var tail := file.get_buffer(window)
	var at := tail.size() - 27
	while at >= 0:
		if tail[at] == 0x4F and tail[at + 1] == 0x67 and tail[at + 2] == 0x67 and tail[at + 3] == 0x53:
			if tail.decode_u32(at + 14) == serial and tail.decode_s64(at + 6) >= 0:
				return tail.decode_s64(at + 6)
		at -= 1
	return -1
