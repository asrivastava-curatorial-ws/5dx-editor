extends "res://tests/test_suite.gd"
## A question of the interactive hub as the headset handles it: looking at an answer chooses it, the
## trigger chooses at once, the result is shown for a while. No nodes are involved.

const ASK := {"type": "prompt", "id": "q7", "text": "Which way?", "choices": ["Left", "Right", "Up"],
	"seconds": 8.0, "left": 8.0, "mode": "vote"}


func test_looking_at_an_answer_chooses_it() -> void:
	var m := PromptModel.new()
	check(not m.is_visible(0.0), "nothing to see at first")
	check(m.open(ASK, 100.0), "the question is taken")
	check(m.is_open() and m.is_visible(100.0), "open and visible")
	check_eq(m.choices.size(), 3, "three answers")
	check_eq(m.verdict, "The majority decides.", "a vote says so")
	var sent := -1
	var now := 100.0
	for k in 8:  # the look lands on "Right", then 7 frames of 1/8 s
		now += 0.125
		sent = maxi(sent, m.update(now, 0.125, 1, false, 1.0))
	check_eq(sent, -1, "not yet")
	check_near(m.dwell_fraction(1.0), 0.875, 1e-9, "the row fills up")
	check_eq(m.update(now + 0.125, 0.125, 1, false, 1.0), 1, "after a full second the answer is sent")
	check_eq(m.selected, 1, "and marked")
	check_eq(m.update(now + 3.0, 2.0, 1, true, 1.0), -1, "the same answer is not sent again")
	check_near(m.dwell_fraction(1.0), 0.0, 1e-9, "nothing fills up on the chosen answer")


func test_looking_away_starts_again_and_the_trigger_chooses_at_once() -> void:
	var m := PromptModel.new()
	m.open(ASK, 0.0)
	m.update(0.5, 0.5, 0, false, 1.2)
	m.update(1.0, 0.5, 0, false, 1.2)
	check_eq(m.update(1.2, 0.2, -1, false, 1.2), -1, "looked away")
	check_eq(m.gazed, -1, "nothing is gazed at")
	check_eq(m.update(1.7, 0.5, 0, false, 1.2), -1, "the look starts from zero")
	check_eq(m.update(1.8, 0.1, 2, true, 1.2), 2, "trigger: the answer under the gaze, at once")
	check_eq(m.update(1.9, 0.1, 0, true, 1.2), 0, "changed the mind: another answer")
	check_eq(m.update(2.0, 0.1, -1, true, 1.2), -1, "a trigger while looking at nothing does nothing")
	check_eq(m.update(2.1, 0.1, 7, true, 1.2), -1, "nor does an answer that is not there")
	check_eq(m.update(2.2, 0.1, -1, false, 1.2, 1), 1, "desktop: the key chooses outright")
	check_eq(m.update(2.3, 0.1, -1, false, 1.2, 3), -1, "there is no fourth answer")
	m.acknowledge({"type": "answered", "prompt": "q7", "choice": 2})
	check_eq(m.selected, 2, "the hub's word counts (e.g. the seat's button was pressed)")
	m.acknowledge({"type": "answered", "prompt": "another", "choice": 0})
	check_eq(m.selected, 2, "an acknowledgement of another question is ignored")


func test_time_and_the_result() -> void:
	var m := PromptModel.new()
	m.open({"id": "q1", "text": "2 + 2?", "choices": ["3", "4"], "seconds": 10.0, "left": 4.0}, 50.0)
	check_near(m.time_fraction(50.0), 0.4, 1e-6, "joined late: 4 of 10 seconds are left")
	check_near(m.time_fraction(52.0), 0.2, 1e-6, "it runs down")
	check_near(m.time_fraction(60.0), 0.0, 1e-9, "and stays at zero")
	check(not m.close({"id": "other", "counts": [1, 1]}, 53.0, 4.0), "the result of another question is ignored")
	var result := {"id": "q1", "counts": [3, 9], "winner": 1, "correct": 1, "yours": 1, "right": true}
	check(m.close(result, 54.0, 4.0), "closed")
	check(not m.is_open() and m.is_visible(54.0), "the result is shown")
	check_eq(m.verdict, "Right!", "verdict")
	check_eq(m.best, 1, "the right answer is marked")
	check_eq(m.row_text(1), "B   4   · 9", "with the number of answers")
	check_eq(m.update(55.0, 0.1, 0, true, 1.2), -1, "nothing can be answered any more")
	check(m.is_visible(57.9), "still shown")
	check(not m.is_visible(58.0), "gone after four seconds")

	m.open({"id": "q2", "text": "?", "choices": ["a", "b"], "seconds": 5.0}, 0.0)
	m.close({"id": "q2", "counts": [0, 0], "winner": null, "yours": null, "right": false, "correct": 0}, 5.0, 4.0)
	check_eq(m.verdict, "Time is up.", "no answer given")
	m.open({"id": "q3", "text": "?", "choices": ["a", "b"], "seconds": 5.0, "mode": "vote"}, 0.0)
	m.close({"id": "q3", "counts": [2, 5], "winner": 1, "yours": 0}, 5.0, 4.0)
	check_eq(m.verdict, "Decided: b", "a vote names what was decided")
	m.open({"id": "q4", "text": "?", "choices": ["a", "b"], "seconds": 5.0}, 0.0)
	m.close({"id": "q4", "cancelled": true}, 1.0, 4.0)
	check(not m.is_visible(1.0), "a cancelled question disappears at once")
	m.open({"id": "q5", "text": "?", "choices": ["a", "b"], "seconds": 5.0}, 0.0)
	check_eq(m.update(6.5, 0.1, 0, false, 1.2), -1, "the hub's result is overdue")
	check(not m.is_visible(6.5), "a dead question is not kept up")


func test_what_cannot_be_shown_is_refused() -> void:
	var m := PromptModel.new()
	check(not m.open({"id": "x", "text": "?", "choices": ["only one"]}, 0.0), "one answer is no question")
	check(not m.open({"id": "x", "text": "?"}, 0.0), "nor is none")
	check(m.open({"id": "x", "text": "?", "choices": ["1", "2", "3", "4", "5", "6"]}, 0.0), "more than four")
	check_eq(m.choices.size(), 4, "are cut to four")


func test_where_the_gaze_falls() -> void:
	check_eq(PromptModel.choice_at(0.0, PromptModel.row_y(0), 3), 0, "middle of the first row")
	check_eq(PromptModel.choice_at(0.5, PromptModel.row_y(2), 3), 2, "third row, to the right")
	check_eq(PromptModel.choice_at(0.0, PromptModel.row_y(3), 3), -1, "there is no fourth row")
	check_eq(PromptModel.choice_at(0.7, PromptModel.row_y(0), 3), -1, "beside the panel")
	check_eq(PromptModel.choice_at(0.0, 0.4, 3), -1, "above: the question itself")
	var between := (PromptModel.row_y(0) + PromptModel.row_y(1)) * 0.5
	check_eq(PromptModel.choice_at(0.0, between + 0.005, 3), 0, "the gap counts to the nearer row")
	check_eq(PromptModel.choice_at(0.0, between - 0.005, 3), 1, "on either side")


## tests/fixtures/play_messages.json holds messages written by the hub itself (the Editor's test
## tests/play/test_play_fixtures.py keeps that file equal to what the hub sends).
func test_the_hubs_own_messages() -> void:
	var hub: Dictionary = read_json("play_messages.json")
	var m := PromptModel.new()
	check(m.open(hub["prompt_each"], 10.0), "a question as the hub sends it")
	check_eq(m.id, "q1", "its id")
	check_eq(m.choices.size(), 3, "its answers")
	check_near(m.time_fraction(10.0), 1.0, 1e-9, "all the time is left")
	m.acknowledge(hub["answered"])
	check_eq(m.selected, 1, "the answer the hub acknowledged")
	check(m.close(hub["prompt_end_right"], 20.0, 4.0), "its result")
	check_eq(m.verdict, "Right!", "right")
	check_eq(m.best, 1, "the right answer is marked")
	check_eq(m.row_text(0), "A   3   · 1", "with the number of answers")
	m.open(hub["prompt_each"], 10.0)
	m.close(hub["prompt_end_wrong"], 20.0, 4.0)
	check_eq(m.verdict, "Not this time.", "wrong")
	check_eq(m.selected, 0, "the seat's own answer")
	m.open(hub["prompt_each"], 10.0)
	m.close(hub["prompt_end_no_answer"], 20.0, 4.0)
	check_eq(m.verdict, "Time is up.", "no answer")
	check_eq(m.selected, -1, "nothing is marked as chosen")
	check(m.open(hub["prompt_vote"], 0.0), "a vote")
	check(m.close(hub["prompt_end_vote"], 8.0, 4.0), "its result")
	check_eq(m.verdict, "Decided: Right", "what the majority chose")
	check_eq(m.best, 1, "is marked")
	var welcome: Dictionary = hub["welcome_with_open_prompt"]
	check(m.open(welcome["prompt"], 0.0), "joined late: the open question comes with the welcome")
	check_near(m.time_fraction(0.0), 0.8, 1e-6, "with the time that is left")
	check(not m.close(hub["prompt_end_cancelled"], 1.0, 4.0), "the cancellation of another question is ignored")
	check(m.is_open(), "this one stays open")
