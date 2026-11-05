extends Node

# Plays Kotlin Dodge from title to game over and back, the way a player would, and checks what the Kotlin scripts do
# along the way. Inert unless GODOT_KOTLIN_DEMO_AUTOPLAY=1, so the game itself is unaffected.
#
#   title     — the saved best is shown; a real mouse click on Start switches scenes
#   game      — the move_right action moves the Kotlin player; enemies spawn from the PackedScene export; the score
#               grows with time; the tuning comes from the DodgeSettings .tres (a Kotlin custom Resource)
#   hits      — an enemy placed on the player costs one life, plays the "hit" animation and the hit sound, and
#               updates the HUD; the last life ends the run
#   game over — the run's score and the best (saved to user://) are shown; Again returns to a title showing the best

var failures := 0

func _ready() -> void:
	# P5-37 — the windowed product check: the exported app opened with a real window (not --headless). It measures
	# the first drawn frame since engine start, waits for the Kotlin-built title screen, and captures the window's own
	# image, so "the app opens and shows the game" is a measurement rather than an assumption.
	var window_dir := OS.get_environment("GODOT_KOTLIN_DEMO_WINDOW")
	if window_dir != "":
		process_mode = Node.PROCESS_MODE_ALWAYS
		_window_check.call_deferred(window_dir)
		return
	if OS.get_environment("GODOT_KOTLIN_DEMO_AUTOPLAY") != "1":
		queue_free()
		return
	process_mode = Node.PROCESS_MODE_ALWAYS
	DirAccess.remove_absolute(ProjectSettings.globalize_path("user://kotlin_dodge_best.tres"))
	_play.call_deferred()

func _window_check(dir: String) -> void:
	await RenderingServer.frame_post_draw
	var first_frame_ms := Time.get_ticks_msec()
	print("DEMO_WINDOW first_frame_ms=", first_frame_ms, " headless=", DisplayServer.get_name() == "headless",
		" size=", get_window().size, " mode=", DisplayServer.window_get_mode())
	var title := await _scene_named("Title")
	_check(title != null, "window", "the title scene never appeared in the window")
	for i in 10:
		await RenderingServer.frame_post_draw
	var image := get_viewport().get_texture().get_image()
	var colours := {}
	if image != null:
		for y in range(0, image.get_height(), 8):
			for x in range(0, image.get_width(), 8):
				colours[image.get_pixel(x, y).to_html(false)] = true
		image.save_png(dir.path_join("demo-window-title.png"))
	print("DEMO_WINDOW title_ms=", Time.get_ticks_msec(), " image=", image.get_size() if image != null else Vector2i.ZERO,
		" colours=", colours.size())
	_check(DisplayServer.get_name() != "headless", "window", "the window check ran headless")
	_check(image != null and colours.size() >= 3, "window", "the window shows a blank image (%d colours)" % colours.size())
	print("DEMO_WINDOW_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

func _check(condition: bool, step: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("DEMO_FAIL ", step, ": ", detail)

func _frames(count: int) -> void:
	for i in count:
		await get_tree().process_frame

func _physics(count: int) -> void:
	for i in count:
		await get_tree().physics_frame

func _scene_named(name: String) -> Node:
	for i in 600:
		var scene := get_tree().current_scene
		if scene != null and scene.name == name and scene.is_node_ready():
			return scene
		await get_tree().process_frame
	_check(false, "scene", "never reached %s (at %s)" % [name, get_tree().current_scene])
	return null

func _click(button: BaseButton) -> void:
	var at := button.get_global_rect().get_center()
	for pressed in [true, false]:
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = pressed
		click.position = at
		click.global_position = at
		get_viewport().push_input(click, true)
		await _frames(2)

func _play() -> void:
	print("DEMO_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	# Title.
	var title := await _scene_named("Title")
	if title == null:
		_done()
		return
	_check(title.get_node("Best").text == "Best 0", "title", "fresh best shows %s" % title.get_node("Best").text)
	await _click(title.get_node("Start"))
	# Game.
	var game := await _scene_named("Game")
	if game == null:
		_done()
		return
	var player := game.get_node("Player")
	var settings = game.get("settings")
	_check(settings != null and settings.get_script() != null and settings.get("enemySpeed") == 220.0,
		"game", "the DodgeSettings .tres did not reach the game root: %s" % str(settings))
	_check(int(player.call("kotlin_lives")) == 3 and player.get("speed") == 260.0, "game", "the tuning did not reach the player: %s speed=%s" % [player.call("kotlin_state"), player.get("speed")])
	var start_x: float = player.position.x
	Input.action_press("move_right")
	await _physics(30)
	Input.action_release("move_right")
	_check(player.position.x > start_x + 60.0, "move", "move_right moved the player %s → %s" % [start_x, player.position.x])
	await _frames(90)
	var state := str(game.call("kotlin_state"))
	print("DEMO_GAME ", state)
	_check(int(state.get_slice("score=", 1).get_slice(" ", 0)) > 0, "score", "no score after 1.5 s: %s" % state)
	_check(int(state.get_slice("spawned=", 1).get_slice(" ", 0)) > 0 and game.get_node("Enemies").get_child_count() > 0, "spawn", "no enemies: %s" % state)
	# Hits: an enemy dropped onto the player, three times.
	var hits_seen := 0
	for life in 3:
		var before: int = int(player.call("kotlin_lives"))
		game.call("spawn", player.position.x)
		var enemies := game.get_node("Enemies")
		var enemy := enemies.get_child(enemies.get_child_count() - 1)
		enemy.position = player.position
		var waited := 0
		while int(player.call("kotlin_lives")) == before and waited < 120:
			await get_tree().physics_frame
			waited += 1
		_check(int(player.call("kotlin_lives")) == before - 1, "hit", "life %d: lives %d → %d" % [life, before, int(player.call("kotlin_lives"))])
		if life == 0:
			_check(player.get_node("Flash").is_playing() and player.get_node("Flash").current_animation == "hit", "hit", "the hit animation is not playing")
			_check(player.get_node("HitSound").playing, "hit", "the hit sound is not playing")
			await _frames(2)
			_check(game.get_node("HUD/Lives").text == "Lives 2", "hud", "the HUD shows %s" % game.get_node("HUD/Lives").text)
		hits_seen += 1
	var final_score: int = int(str(game.call("kotlin_state")).get_slice("score=", 1).get_slice(" ", 0))
	# Game over.
	var over := await _scene_named("GameOver")
	if over == null:
		_done()
		return
	var result: String = over.get_node("Result").text
	print("DEMO_OVER ", result)
	var words := result.split(" ", false)  # "Score N Best M"
	var shown := int(words[1]) if words.size() >= 4 else -1
	var best := int(words[3]) if words.size() >= 4 else -1
	_check(words.size() == 4 and words[0] == "Score" and words[2] == "Best" and shown >= final_score, "over", "result reads %s (score was %d)" % [result, final_score])
	_check(FileAccess.file_exists("user://kotlin_dodge_best.tres"), "save", "no saved best")
	_check(best > 0 and best >= shown, "save", "best %d, shown %d" % [best, shown])
	await _click(over.get_node("Again"))
	var again := await _scene_named("Title")
	if again != null:
		_check(again.get_node("Best").text == "Best %d" % best, "title", "the title shows %s, best is %d" % [again.get_node("Best").text, best])
	print("DEMO_HITS ", hits_seen)
	_done()

func _done() -> void:
	print("DEMO_RESULT failures=", failures)
	# A hit sound still playing when the level was freed is held by the audio server's playback list until that list
	# is serviced (the engine behaviour attributed in logs/qoder-parity/p2-15-audio-leak-attribution.log, here under
	# the headless Dummy driver); give it the frames to let go before the exit-time resource check runs.
	await _frames(120)
	get_tree().quit(1 if failures else 0)
