class_name SeatInput
extends RefCounted
## What the viewer's keys and buttons mean to the interactive hub (the 5Dx plug-in, FiveDx).
##
## The hub gives every seat buttons - by default "a", "b", "c" and "d" - and its logic blocks react to
## them; while a question is open the same buttons answer it. This player offers them as
##   the keyboard's A B C D, a game controller's A B X Y, and the headset controllers' A B (right
##   hand) and X Y (left hand),
## and the keys 1-4 as the answers 1-4. No nodes are involved, so this is tested without a headset.

const DEFAULT_NAMES := ["a", "b", "c", "d"]
const MAX_BUTTONS := 4

## The hub's names of the seat buttons 1..4 (its welcome message says them).
var names := PackedStringArray(DEFAULT_NAMES)
var _held := {}


## The hub's button names, from its welcome message ("buttons"); anything else: the default names.
func set_names(list: Variant) -> void:
	names = PackedStringArray(DEFAULT_NAMES)
	if typeof(list) != TYPE_ARRAY:
		return
	var given := PackedStringArray()
	for entry: Variant in list:
		if typeof(entry) == TYPE_STRING and given.size() < MAX_BUTTONS:
			given.append(str(entry))
	if not given.is_empty():
		names = given


## The hub's name of button 0..3 ("" if the show has fewer buttons).
func name_of(index: int) -> String:
	return names[index] if index >= 0 and index < names.size() else ""


## Notes a press or a release of button `index` that is about to be sent to the hub. Returns false
## for what must not be sent: a button the show does not have, a second press of a held button, the
## release of a button whose press was not sent (it answered a question, or the hub was away).
func change(index: int, pressed: bool) -> bool:
	if name_of(index).is_empty():
		return false
	if pressed == _held.has(index):
		return false
	if pressed:
		_held[index] = true
	else:
		_held.erase(index)
	return true


## Forgets what is held (the hub went away: it has let go of this seat's buttons itself).
func clear() -> void:
	_held.clear()


## The answer a key gives outright: 1-4 on the main block or the number pad -> 0..3, else -1.
static func answer_of_key(keycode: Key) -> int:
	match keycode:
		KEY_1, KEY_KP_1:
			return 0
		KEY_2, KEY_KP_2:
			return 1
		KEY_3, KEY_KP_3:
			return 2
		KEY_4, KEY_KP_4:
			return 3
	return -1


## The seat button of a key: A B C D -> 0..3, else -1.
static func button_of_key(keycode: Key) -> int:
	match keycode:
		KEY_A:
			return 0
		KEY_B:
			return 1
		KEY_C:
			return 2
		KEY_D:
			return 3
	return -1


## The seat button of a game controller's button: A B X Y -> 0..3, else -1.
static func button_of_joypad(button: JoyButton) -> int:
	match button:
		JOY_BUTTON_A:
			return 0
		JOY_BUTTON_B:
			return 1
		JOY_BUTTON_X:
			return 2
		JOY_BUTTON_Y:
			return 3
	return -1


## The seat button of a headset controller's button (the action names of Godot's default OpenXR
## action map): right hand A, B -> 0, 1; left hand X, Y -> 2, 3; else -1.
static func button_of_controller(hand: String, action: String) -> int:
	var first := 0 if hand == "right" else 2
	match action:
		"ax_button":
			return first
		"by_button":
			return first + 1
	return -1
