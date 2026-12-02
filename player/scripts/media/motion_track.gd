class_name MotionTrack
extends RefCounted
## Reader for the .motion file format 1.0 (docs/MOTION_FORMAT.md of 5Dx Editor) and pose sampling
## for optional motion compensation of the video.
##
## Layout (little-endian): magic "5DMOTION" | u16 major=1 | u16 minor | u32 H | H bytes JSON header
## | N x 6 float32 samples (surge, sway, heave, roll, pitch, yaw), optionally zlib-compressed.
## Platform frame: X forward, Y left, Z up; R = Rz(yaw) * Ry(pitch) * Rx(roll); metres / radians.

const MAGIC := "5DMOTION"
const FORMAT_NAME := "5dx-motion"
const MAJOR := 1
const CHANNELS := ["surge", "sway", "heave", "roll", "pitch", "yaw"]

var header: Dictionary = {}
var programme_id := -1
var sample_rate_hz := 0.0
var duration_s := 0.0
var sample_count := 0
var video_sha256 := ""
var samples := PackedFloat32Array()


## Loads and fully validates a .motion file. Returns "" on success or an error message.
func load_file(path: String) -> String:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return "cannot open %s (error %d)" % [path, FileAccess.get_open_error()]
	var data := f.get_buffer(f.get_length())
	f.close()
	return parse(data)


func parse(data: PackedByteArray) -> String:
	if data.size() < 16:
		return "file too short for a .motion header"
	if data.slice(0, 8).get_string_from_ascii() != MAGIC:
		return "bad magic: not a .motion file"
	var major := data.decode_u16(8)
	if major != MAJOR:
		return "unsupported .motion major version %d" % major
	var header_len := data.decode_u32(12)
	if header_len <= 0 or 16 + header_len > data.size():
		return "truncated or implausible header"
	var parsed: Variant = JSON.parse_string(data.slice(16, 16 + header_len).get_string_from_utf8())
	if typeof(parsed) != TYPE_DICTIONARY:
		return "header is not a JSON object"
	header = parsed
	for key in ["format", "programme_id", "duration_s", "sample_rate_hz", "sample_count", "channels",
			"sample_encoding", "compression", "data_sha256"]:
		if not header.has(key):
			return "header missing '%s'" % key
	if str(header["format"]) != FORMAT_NAME:
		return "unexpected format %s" % str(header["format"])
	if header["channels"] != CHANNELS:
		return "unexpected channel list"
	if str(header["sample_encoding"]) != "float32-le":
		return "unsupported sample encoding %s" % str(header["sample_encoding"])
	programme_id = int(header["programme_id"])
	sample_rate_hz = float(header["sample_rate_hz"])
	duration_s = float(header["duration_s"])
	sample_count = int(header["sample_count"])
	var video: Variant = header.get("video", {})
	video_sha256 = str(video.get("sha256", "")) if typeof(video) == TYPE_DICTIONARY else ""
	if sample_rate_hz < 50.0 or sample_rate_hz > 200.0 or sample_count < 2 or duration_s <= 0.0:
		return "invalid rate/count/duration in header"
	var body := data.slice(16 + header_len)
	var expected_bytes := sample_count * 24
	match str(header["compression"]):
		"none":
			pass
		"zlib":
			body = body.decompress(expected_bytes, FileAccess.COMPRESSION_DEFLATE)
		_:
			return "unsupported compression %s" % str(header["compression"])
	if body.size() != expected_bytes:
		return "sample block is %d bytes, expected %d" % [body.size(), expected_bytes]
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	ctx.update(body)
	if ctx.finish().hex_encode() != str(header["data_sha256"]):
		return "sample data checksum mismatch (file corrupted)"
	samples = body.to_float32_array()
	for v in samples:
		if is_nan(v) or is_inf(v):
			return "samples contain NaN or infinite values"
	return ""


## Pose (6 values) at programme time t, linearly interpolated and clamped to the programme.
func pose_at(t: float) -> PackedFloat32Array:
	var out := PackedFloat32Array([0, 0, 0, 0, 0, 0])
	if sample_count < 2:
		return out
	var x := clampf(t, 0.0, (sample_count - 1) / sample_rate_hz) * sample_rate_hz
	var i := mini(int(floorf(x)), sample_count - 2)
	var f := x - i
	for c in 6:
		var a := samples[i * 6 + c]
		var b := samples[(i + 1) * 6 + c]
		out[c] = a + (b - a) * f
	return out


## Converts a platform pose into a transform in a Godot frame aligned with the platform
## (-Z = platform forward, +X = right, +Y = up). pivot is the platform rotation centre relative to
## the transform origin. A point p of the seat moves to R (p - pivot) + pivot + offset.
static func pose_to_transform(pose: PackedFloat32Array, pivot: Vector3) -> Transform3D:
	# platform -> Godot axes: x_g = -y_p, y_g = z_p, z_g = -x_p (a proper rotation, det = +1), so
	# roll (about platform +X) is about Godot -Z, pitch (+Y) about -X and yaw (+Z) about +Y.
	var rot := Basis(Vector3.UP, pose[5]) * Basis(Vector3.LEFT, pose[4]) * Basis(Vector3.FORWARD, pose[3])
	var offset := Vector3(-pose[1], pose[2], -pose[0])
	return Transform3D(rot, offset + pivot - rot * pivot)


## C2-continuous 0..1 ramp (same smootherstep as the Motion Controller blends).
static func smootherstep(x: float) -> float:
	var t := clampf(x, 0.0, 1.0)
	return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)
