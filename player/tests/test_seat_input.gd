extends "res://tests/test_suite.gd"
## The seat buttons of a player: which key, game controller button or headset controller button is
## which of the hub's buttons, and that the hub hears each press and release once.


func test_keys_and_controllers() -> void:
	check_eq(SeatInput.button_of_key(KEY_A), 0, "A")
	check_eq(SeatInput.button_of_key(KEY_D), 3, "D")
	check_eq(SeatInput.button_of_key(KEY_E), -1, "E is not a seat button")
	check_eq(SeatInput.answer_of_key(KEY_1), 0, "1 = the first answer")
	check_eq(SeatInput.answer_of_key(KEY_KP_4), 3, "number pad 4 = the fourth")
	check_eq(SeatInput.answer_of_key(KEY_5), -1, "there are four answers at most")
	check_eq(SeatInput.button_of_joypad(JOY_BUTTON_A), 0, "game controller A")
	check_eq(SeatInput.button_of_joypad(JOY_BUTTON_Y), 3, "game controller Y")
	check_eq(SeatInput.button_of_joypad(JOY_BUTTON_START), -1, "Start is not a seat button")
	check_eq(SeatInput.button_of_controller("right", "ax_button"), 0, "right controller A")
	check_eq(SeatInput.button_of_controller("right", "by_button"), 1, "right controller B")
	check_eq(SeatInput.button_of_controller("left", "ax_button"), 2, "left controller X")
	check_eq(SeatInput.button_of_controller("left", "by_button"), 3, "left controller Y")
	check_eq(SeatInput.button_of_controller("right", "trigger_click"), -1, "the trigger confirms answers instead")


func test_the_hubs_names() -> void:
	var seat := SeatInput.new()
	check_eq(seat.name_of(0), "a", "default names a-d")
	seat.set_names(["fire", "boost"])
	check_eq(seat.name_of(1), "boost", "the show's own names")
	check_eq(seat.name_of(2), "", "a show with two buttons has no third")
	check(not seat.change(2, true), "so it is not sent")
	seat.set_names(["1", "2", "3", "4", "5", "6"])
	check_eq(seat.names.size(), 4, "four buttons at most here")
	seat.set_names(null)
	check_eq(seat.name_of(3), "d", "no list: the default names")


func test_each_press_and_release_once() -> void:
	var seat := SeatInput.new()
	check(seat.change(1, true), "a press is sent")
	check(not seat.change(1, true), "a second press of a held button is not (key repeat, two controllers)")
	check(seat.change(1, false), "the release is sent")
	check(not seat.change(1, false), "a second release is not")
	check(not seat.change(0, false), "nor the release of a press that was not sent (it answered a question)")
	check(seat.change(3, true), "held")
	seat.clear()
	check(seat.change(3, true), "after the hub went away the button starts again")
