class_name Timeline
extends RefCounted
## The shared programme timeline (PROTOCOL.md "Timeline"). Identical semantics to the server
## (fivedx_server/protocol.py timeline_position) and the Motion Controller.
##
## While PLAYING, programme position at master time T is (T - epoch) mod duration (looping) or
## min(T - epoch, duration). Before start_at the programme is "scheduled": it is cued at
## start_at - epoch and starts exactly at start_at.

var timeline_id := 0
var state := "IDLE"
var programme_id := -1
var has_epoch := false
var epoch := 0.0
var position_s := 0.0
var duration_s := 0.0
var loop := true
var has_start := false
var start_at := 0.0


static func from_dict(d: Dictionary) -> Timeline:
	var tl := Timeline.new()
	tl.timeline_id = int(d.get("timeline_id", 0))
	tl.state = str(d.get("state", "IDLE"))
	var pid: Variant = d.get("programme_id")
	tl.programme_id = int(pid) if pid != null else -1
	var ep: Variant = d.get("epoch")
	tl.has_epoch = ep != null
	tl.epoch = float(ep) if ep != null else 0.0
	tl.position_s = float(d.get("position_s", 0.0))
	tl.duration_s = float(d.get("duration_s", 0.0))
	tl.loop = bool(d.get("loop", true))
	var st: Variant = d.get("start_at")
	tl.has_start = st != null
	tl.start_at = float(st) if st != null else 0.0
	return tl


static func playing(tid: int, pid: int, epoch_s: float, start_s: float, length_s: float, looping: bool) -> Timeline:
	var tl := Timeline.new()
	tl.timeline_id = tid
	tl.state = "PLAYING"
	tl.programme_id = pid
	tl.has_epoch = true
	tl.epoch = epoch_s
	tl.has_start = true
	tl.start_at = start_s
	tl.position_s = start_s - epoch_s
	tl.duration_s = length_s
	tl.loop = looping
	return tl


static func frozen(tid: int, new_state: String, pid: int, position: float, length_s: float, looping: bool) -> Timeline:
	var tl := Timeline.new()
	tl.timeline_id = tid
	tl.state = new_state
	tl.programme_id = pid
	tl.position_s = position
	tl.duration_s = length_s
	tl.loop = looping
	return tl


func to_dict() -> Dictionary:
	return {
		"timeline_id": timeline_id,
		"state": state,
		"programme_id": programme_id if programme_id >= 0 else null,
		"epoch": epoch if has_epoch else null,
		"position_s": position_s,
		"duration_s": duration_s,
		"loop": loop,
		"start_at": start_at if has_start else null,
	}


## Master time at which playback (re)starts.
func start_time() -> float:
	if has_start:
		return start_at
	return epoch


## Programme position at which the player waits before start_time() (normally 0).
func cue_position() -> float:
	if has_start and has_epoch:
		return clampf(start_at - epoch, 0.0, maxf(duration_s, 0.0))
	return 0.0


func is_started(master_time: float) -> bool:
	return state == "PLAYING" and has_epoch and master_time >= start_time()


## Raw position (identical to the server's timeline_position): negative before epoch while PLAYING.
func position_at(master_time: float) -> float:
	if state == "PLAYING" and has_epoch:
		var p := master_time - epoch
		if p < 0.0:
			return p
		if duration_s > 0.0:
			if loop:
				return fmod(p, duration_s)
			return minf(p, duration_s)
		return p
	return position_s


## Position the player should show: honours start_at (cued position before the start).
func play_position_at(master_time: float) -> float:
	if state == "PLAYING" and has_epoch and not is_started(master_time):
		return cue_position()
	return position_at(master_time)


func loop_count(master_time: float) -> int:
	if state != "PLAYING" or not has_epoch or duration_s <= 0.0 or master_time < epoch:
		return 0
	return int(floorf((master_time - epoch) / duration_s))


func has_ended(master_time: float) -> bool:
	return state == "PLAYING" and has_epoch and not loop and duration_s > 0.0 and master_time - epoch >= duration_s


## a - b wrapped into [-period/2, period/2): the shortest signed distance on a looping timeline.
static func circular_difference(a: float, b: float, period: float) -> float:
	if period <= 0.0:
		return a - b
	var d := fmod(a - b, period)
	if d >= period / 2.0:
		d -= period
	elif d < -period / 2.0:
		d += period
	return d


static func wrap_position(p: float, period: float) -> float:
	if period <= 0.0:
		return p
	return fposmod(p, period)
