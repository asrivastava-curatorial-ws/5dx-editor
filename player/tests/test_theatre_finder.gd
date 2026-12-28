extends "res://tests/test_suite.gd"
## Finding a theatre and asking to be let in: the addresses, the server's answers.


func test_who_is_asked() -> void:
	var asked := TheatreFinder.broadcast_addresses(PackedStringArray([
		"127.0.0.1", "192.168.10.31", "10.0.4.7", "192.168.10.32", "169.254.3.3", "fe80:0:0:0:1:2:3:4"]))
	check_eq(Array(asked), ["255.255.255.255", "192.168.10.255", "10.0.4.255", "127.0.0.1"], "each network once")


func test_answers() -> void:
	var good := TheatreFinder.read_reply(
		'{"service":"5dx-theatre","name":"Hall 1","version":"6.0.0","port":8080}', "192.168.10.2")
	check_eq(good, {"name": "Hall 1", "address": "192.168.10.2", "port": 8080, "version": "6.0.0"}, "a theatre")
	for wrong in ["", "5DX?", "[1]", '{"service":"other","port":1}', '{"service":"5dx-theatre"}', "{"]:
		check_eq(TheatreFinder.read_reply(wrong, "192.168.10.9"), {}, "not one: %s" % wrong)


func test_addresses() -> void:
	check_eq(TheatreFinder.base_url(" 192.168.10.2 "), "http://192.168.10.2:8080", "the usual port")
	check_eq(TheatreFinder.base_url("192.168.10.2:8131"), "http://192.168.10.2:8131", "another port")
	check_eq(TheatreFinder.base_url("http://theatre.local:8080/"), "http://theatre.local:8080", "copied from a browser")
	check_eq(TheatreFinder.base_url("ws://10.0.0.5:8080/ws/v1/device"), "http://10.0.0.5:8080", "or from a setup file")
	check_eq(TheatreFinder.base_url(""), "", "nothing")
	check_eq(TheatreFinder.base_url("my theatre"), "", "no address")
	var finder := TheatreFinder.new()
	finder.server = "http://192.168.10.2:8080"
	check_eq(finder.device_url(), "ws://192.168.10.2:8080/ws/v1/device", "where the player then connects")
	var cfg := AppConfig.new()
	cfg.device_key = "k"
	cfg.server_url = finder.device_url()
	check(cfg.validate(), "an address the configuration takes")
	finder.join("", "Quest 3")
	check_eq(finder.state, TheatreFinder.FAILED, "nothing typed")
	check(finder.message.contains("192.168"), "shows what an address looks like")
	finder.free()


func test_the_answers_of_a_theatre() -> void:
	var finder := TheatreFinder.new()
	finder.server = "http://192.168.10.2:8080"
	finder.state = TheatreFinder.ASKING
	_answer(finder, 201, '{"id":"abc"}')
	check_eq(finder.state, TheatreFinder.WAITING, "the theatre shows the player now")
	_answer(finder, 200, '{"state":"waiting"}')
	check_eq(finder.state, TheatreFinder.WAITING, "nobody has answered yet")
	_answer(finder, 200, '{"state":"accepted","client_id":"VR-02","device_key":"k2"}')
	check_eq([finder.state, finder.client_id, finder.device_key], [TheatreFinder.ACCEPTED, "VR-02", "k2"], "let in")
	finder.state = TheatreFinder.WAITING
	_answer(finder, 200, '{"state":"refused"}')
	check_eq(finder.state, TheatreFinder.FAILED, "not let in")
	finder.state = TheatreFinder.ASKING
	_answer(finder, 404, '{"detail":"Not Found"}')
	check(finder.message.contains("older than 5Dx Editor 6.0"), "a theatre that does not know joining")
	finder.state = TheatreFinder.ASKING
	finder.call("_on_answer", HTTPRequest.RESULT_CANT_CONNECT, 0, PackedStringArray(), PackedByteArray())
	check(finder.message.contains("does not answer"), "no theatre there")
	finder.free()


func _answer(finder: TheatreFinder, status: int, text: String) -> void:
	finder.call("_on_answer", HTTPRequest.RESULT_SUCCESS, status, PackedStringArray(), text.to_utf8_buffer())
