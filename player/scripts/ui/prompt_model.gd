class_name PromptModel
extends RefCounted
## A question of the interactive hub, as the player sees it: what is asked, which answer the viewer
## is looking at and for how long, what was answered, and the result once the hub has counted.
## No nodes are involved (prompt_panel.gd draws it), so the whole behaviour is tested without a
## headset.
##
## Answering: look at an answer for `dwell_s` seconds, look at it and pull a controller's trigger, or
## choose it outright (the keys 1-4, a click, a seat button). Choosing another answer afterwards
## changes the answer until the time is up (the hub counts the last one).

const LETTERS := ["A", "B", "C", "D"]
const MAX_CHOICES := 4
## Layout of the panel in its own plane, metres (x to the viewer's right, y up).
const WIDTH := 1.3
const ROW_HEIGHT := 0.15
const ROW_GAP := 0.035
const FIRST_ROW_Y := 0.06

var id := ""
var text := ""
var choices: PackedStringArray = []
var mode := "each"
var seconds := 0.0
var ends_at := 0.0
var gazed := -1
var dwell := 0.0
var selected := -1
var counts: Array = []
var best := -1
var verdict := ""
var _state := "closed"  # closed, open, result
var _hide_at := 0.0


## A "prompt" message of the hub. Returns false if it cannot be shown.
func open(message: Dictionary, now: float) -> bool:
	var list: Variant = message.get("choices")
	if typeof(list) != TYPE_ARRAY or (list as Array).size() < 2:
		return false
	id = str(message.get("id", ""))
	text = str(message.get("text", ""))
	choices = PackedStringArray()
	for choice: Variant in list:
		if choices.size() < MAX_CHOICES:
			choices.append(str(choice))
	mode = str(message.get("mode", "each"))
	seconds = maxf(float(message.get("seconds", 10.0)), 0.1)
	ends_at = now + clampf(float(message.get("left", seconds)), 0.0, seconds)
	gazed = -1
	dwell = 0.0
	selected = -1
	counts = []
	best = -1
	verdict = "The majority decides." if mode == "vote" else ""
	_state = "open"
	return true


## A "prompt_end" message. The result stays for `show_s` seconds. Returns false if it is about
## another question.
func close(message: Dictionary, now: float, show_s: float) -> bool:
	if _state == "closed" or str(message.get("id", "")) != id:
		return false
	if bool(message.get("cancelled", false)) or show_s <= 0.0:
		_state = "closed"
		return true
	var list: Variant = message.get("counts")
	counts = list if typeof(list) == TYPE_ARRAY else []
	var yours: Variant = message.get("yours")
	if yours != null:
		selected = int(yours)
	var correct: Variant = message.get("correct")
	var winner: Variant = message.get("winner")
	best = int(correct) if correct != null else (int(winner) if winner != null else -1)
	var right: Variant = message.get("right")
	if typeof(right) == TYPE_BOOL:
		if bool(right):
			verdict = "Right!"
		else:
			verdict = "Time is up." if yours == null else "Not this time."
	elif winner == null:
		verdict = "Nobody answered."
	elif mode == "vote" and int(winner) < choices.size():
		verdict = "Decided: %s" % choices[int(winner)]
	else:
		verdict = ""
	gazed = -1
	dwell = 0.0
	_state = "result"
	_hide_at = now + show_s
	return true


## The hub's acknowledgement of an answer ("answered").
func acknowledge(message: Dictionary) -> void:
	if _state == "open" and str(message.get("prompt", "")) == id:
		selected = int(message.get("choice", selected))


func hide() -> void:
	_state = "closed"


func is_open() -> bool:
	return _state == "open"


func is_visible(now: float) -> bool:
	if _state == "result" and now >= _hide_at:
		_state = "closed"
	return _state != "closed"


## Part of the answering time that is left, 1..0.
func time_fraction(now: float) -> float:
	if _state != "open":
		return 0.0
	return clampf((ends_at - now) / seconds, 0.0, 1.0)


## How far the look at the gazed answer has got, 0..1.
func dwell_fraction(dwell_s: float) -> float:
	if gazed < 0 or gazed == selected:
		return 0.0
	return clampf(dwell / maxf(dwell_s, 0.05), 0.0, 1.0)


## One frame. `looked_at`: the answer under the viewer's gaze (-1: none); `confirm`: a trigger was
## pulled in this frame; `direct`: an answer chosen outright (desktop keys), -1: none.
## Returns the answer to send to the hub, or -1.
func update(now: float, delta: float, looked_at: int, confirm: bool, dwell_s: float, direct: int = -1) -> int:
	if _state != "open":
		return -1
	if now >= ends_at + 1.0:
		# the hub's "prompt_end" is overdue (connection lost?): do not keep a dead question up
		_state = "closed"
		return -1
	if direct >= 0 and direct < choices.size() and direct != selected:
		selected = direct
		return direct
	if looked_at < 0 or looked_at >= choices.size():
		gazed = -1
		dwell = 0.0
		return -1
	if looked_at != gazed:
		gazed = looked_at
		dwell = 0.0
	else:
		dwell += maxf(delta, 0.0)
	if gazed != selected and (confirm or dwell >= dwell_s):
		selected = gazed
		dwell = 0.0
		return selected
	return -1


## The text of one answer's row.
func row_text(index: int) -> String:
	var line := "%s   %s" % [LETTERS[index], choices[index]]
	if _state == "result" and index < counts.size():
		line += "   · %d" % int(counts[index])
	return line


## Vertical centre of a row in the panel's plane.
static func row_y(index: int) -> float:
	return FIRST_ROW_Y - float(index) * (ROW_HEIGHT + ROW_GAP)


## Which answer lies at this point of the panel's plane (-1: none). The gaps between the rows count
## half to each neighbour, so the gaze does not fall into a hole between two answers.
static func choice_at(x: float, y: float, count: int) -> int:
	if absf(x) > WIDTH * 0.5:
		return -1
	var pitch := ROW_HEIGHT + ROW_GAP
	var top := FIRST_ROW_Y + pitch * 0.5
	if y > top or count <= 0:
		return -1
	var index := int(floor((top - y) / pitch))
	return index if index < count else -1
