extends Node

var background: ColorRect
var player: AudioStreamPlayer
var index := 0

func _ready() -> void:
	background = ColorRect.new()
	background.size = Vector2(160, 90)
	add_child(background)

func start_tone() -> void:
	player = AudioStreamPlayer.new()
	var tone := AudioStreamWAV.new()
	tone.format = AudioStreamWAV.FORMAT_16_BITS
	tone.mix_rate = 48000
	var samples := PackedByteArray()
	samples.resize(2400 * 2)
	for i in range(2400):
		samples.encode_s16(i * 2, int(sin(i * TAU / 120.0) * 12000.0))
	tone.data = samples
	player.stream = tone
	add_child(player)
	player.play()

func _process(_delta: float) -> void:
	if index == 0 and not Engine.get_write_movie_path().is_empty() and "--discard-active" not in OS.get_cmdline_user_args():
		start_tone()
	if index == 2 and "--discard-active" in OS.get_cmdline_user_args():
		get_node("/root/Capture").discard_active()
	background.color = Color.RED if index % 2 == 0 else Color.GREEN
	index += 1

func _exit_tree() -> void:
	if is_instance_valid(player):
		player.stop()
		player.stream = null
