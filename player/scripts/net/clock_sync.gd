class_name ClockSync
extends RefCounted
## Estimate of the Control Server master clock: offset, round-trip time and drift.
## Same algorithm as the Motion Controller (fivedx_motion/clocksync.py), see PROTOCOL.md "Clock":
##   offset = ((t1 - t0) + (t2 - t3)) / 2      rtt = (t3 - t0) - (t2 - t1)
## t0/t3 = local send/receive time, t1/t2 = server receive/send time. The estimate is the median of
## the 30 % lowest-RTT samples of the last 64; drift is the least-squares slope of offset vs. time.

const WINDOW := 64
const BEST_FRACTION := 0.3
const MAX_DRIFT := 500e-6
const MIN_DRIFT_SPAN_S := 5.0

var offset := 0.0
var rtt := 0.0
var drift := 0.0
var samples_total := 0
var _ref_local := 0.0
## (local mid time, offset, rtt) in 64-bit floats: a Vector3 holds 32-bit ones, which round an offset
## to Unix time (about 1.8e9 s) to whole minutes
var _samples: Array[PackedFloat64Array] = []


## Local monotonic clock in seconds (the "t0/t3" clock of TIME_SYNC).
static func local_now() -> float:
	return Time.get_ticks_usec() / 1e6


func is_synced() -> bool:
	return _samples.size() >= 3


func sample_count() -> int:
	return _samples.size()


func add_sample(t0: float, t1: float, t2: float, t3: float) -> void:
	var round_trip := maxf(0.0, (t3 - t0) - (t2 - t1))
	_samples.append(PackedFloat64Array([(t0 + t3) / 2.0, ((t1 - t0) + (t2 - t3)) / 2.0, round_trip]))
	if _samples.size() > WINDOW:
		_samples.pop_front()
	samples_total += 1
	_recompute()


func reset() -> void:
	_samples.clear()
	offset = 0.0
	rtt = 0.0
	drift = 0.0
	_ref_local = 0.0


func _recompute() -> void:
	var ordered: Array[PackedFloat64Array] = _samples.duplicate()
	ordered.sort_custom(func(a: PackedFloat64Array, b: PackedFloat64Array) -> bool: return a[2] < b[2])
	var count := mini(ordered.size(), maxi(3, int(ordered.size() * BEST_FRACTION)))
	var offsets: Array[float] = []
	var rtts: Array[float] = []
	var locals: Array[float] = []
	for i in count:
		offsets.append(ordered[i][1])
		rtts.append(ordered[i][2])
		locals.append(ordered[i][0])
	offset = median(offsets)
	rtt = median(rtts)
	_ref_local = median(locals)
	drift = 0.0
	if count < 5:
		return
	var lo := locals[0]
	var hi := locals[0]
	var mean_x := 0.0
	var mean_y := 0.0
	for i in count:
		lo = minf(lo, locals[i])
		hi = maxf(hi, locals[i])
		mean_x += locals[i]
		mean_y += offsets[i]
	if hi - lo < MIN_DRIFT_SPAN_S:
		return
	mean_x /= count
	mean_y /= count
	var sxx := 0.0
	var sxy := 0.0
	for i in count:
		sxx += (locals[i] - mean_x) * (locals[i] - mean_x)
		sxy += (locals[i] - mean_x) * (offsets[i] - mean_y)
	if sxx > 0.0:
		drift = clampf(sxy / sxx, -MAX_DRIFT, MAX_DRIFT)
		offset = mean_y
		_ref_local = mean_x


## Master-clock time corresponding to a local monotonic time (default: now).
func master_time(local: float = -1.0) -> float:
	var loc := local if local >= 0.0 else local_now()
	return loc + offset + drift * (loc - _ref_local)


static func median(values: Array[float]) -> float:
	if values.is_empty():
		return 0.0
	var v: Array[float] = values.duplicate()
	v.sort()
	var half := v.size() >> 1
	if v.size() % 2 == 1:
		return v[half]
	return (v[half - 1] + v[half]) / 2.0
