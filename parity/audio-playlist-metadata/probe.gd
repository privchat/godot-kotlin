extends SceneTree

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	var script := load("res://scripts/kotlin_audio_playlist_metadata.kt") as Script
	if script == null or not script.can_instantiate():
		print("AUDIO_PLAYLIST_METADATA_RESULT failures=1")
		quit(1)
		return
	var metered := script.new() as AudioStream
	var fallback := script.new() as AudioStream
	if metered == null or fallback == null:
		print("AUDIO_PLAYLIST_METADATA_RESULT failures=1")
		quit(1)
		return
	var mounted: bool = metered.call("kotlin_state") == "script=KotlinAudioPlaylistMetadata" \
		and fallback.call("kotlin_state") == "script=KotlinAudioPlaylistMetadata"
	var playlist := AudioStreamPlaylist.new()
	playlist.stream_count = 2
	playlist.set_list_stream(0, metered)
	playlist.set_list_stream(1, fallback)
	var retained := playlist.get_list_stream(0) == metered and playlist.get_list_stream(1) == fallback

	# Query the actual playlist Resource directly. Do not create or start a playback.
	metered.call("kotlin_configure_metadata", 120.0, 8, 99.0)
	fallback.call("kotlin_configure_metadata", 120.0, 0, 2.5)
	var combined := playlist.get_length()
	var derived: bool = combined == 6.5 and metered.call("kotlin_metadata_trace") == "bpm,beats"
	var zero_beats: bool = fallback.call("kotlin_metadata_trace") == "bpm,beats,length"

	playlist.set_list_stream(0, null)
	var detached := playlist.get_length()
	var detached_trace: bool = metered.call("kotlin_metadata_trace") == "bpm,beats" \
		and fallback.call("kotlin_metadata_trace") == "bpm,beats,length,bpm,beats,length"
	fallback.call("kotlin_configure_metadata", 0.0, 8, 2.5)
	var zero_bpm: bool = playlist.get_length() == 2.5 and fallback.call("kotlin_metadata_trace") == "bpm,beats,length"
	playlist.set_list_stream(1, null)
	var emptied := playlist.get_length()
	var slots_cleared: bool = playlist.get_list_stream(0) == null and playlist.get_list_stream(1) == null \
		and fallback.call("kotlin_metadata_trace") == "bpm,beats,length"

	# Keep the same public engine route for native-width checks. C# accepts Int32 only.
	playlist.set_list_stream(0, metered)
	metered.call("kotlin_configure_metadata", 120.0, 2147483647, 2.5)
	var int_max: bool = playlist.get_length() == 1073741823.5 and metered.call("kotlin_metadata_trace") == "bpm,beats"
	metered.call("kotlin_configure_metadata", 120.0, -2147483648, 2.5)
	var int_min: bool = playlist.get_length() == 2.5 and metered.call("kotlin_metadata_trace") == "bpm,beats,length"
	var wide_guard := true
	var check_wide := not ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs")
	if check_wide:
		for beats: int in [4294967304, -4294967288]:
			metered.call("kotlin_configure_metadata", 120.0, beats, 2.5)
			wide_guard = wide_guard and playlist.get_length() == 2.5 \
				and metered.call("kotlin_metadata_trace") == "bpm,beats,length"
	var bar_guard := _verify_interactive_bar_width(metered) if check_wide else true
	var bpm_guard := true
	var duration_guard := true
	if check_wide:
		for invalid: float in [INF, -INF, NAN]:
			metered.call("kotlin_configure_metadata", invalid, 8, 2.5)
			bpm_guard = playlist.get_length() == 2.5 \
				and metered.call("kotlin_metadata_trace") == "bpm,beats,length" and bpm_guard
			metered.call("kotlin_configure_metadata", 0.0, 8, invalid)
			duration_guard = playlist.get_length() == 0.0 \
				and metered.call("kotlin_metadata_trace") == "bpm,beats,length" and duration_guard
		metered.call("kotlin_configure_metadata", 120.0, 8, 2.5)
		bpm_guard = bpm_guard and playlist.get_length() == 4.0
	if check_wide:
		print("AUDIO_PLAYLIST_FINITE bpm=", bpm_guard, " duration=", duration_guard)
	else:
		print("AUDIO_PLAYLIST_FINITE shared_only")
	playlist.set_list_stream(0, null)
	print("AUDIO_PLAYLIST_BEAT_WIDTH int_min=", int_min, " int_max=", int_max, " wide_guard=", str(wide_guard) if check_wide else "not_applicable")
	var metered_ref: WeakRef = weakref(metered)
	var fallback_ref: WeakRef = weakref(fallback)
	metered = null
	fallback = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var lifetime := Node.new()
		lifetime.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _i in range(3):
			lifetime.call("CollectWrappers")
			await process_frame
		lifetime.free()
	await process_frame
	var released := metered_ref.get_ref() == null and fallback_ref.get_ref() == null

	print("AUDIO_PLAYLIST_METADATA mounted=", mounted, " retained=", retained,
		" combined=%.1f detached=%.1f emptied=%.1f" % [combined, detached, emptied],
		" derived=", derived, " zero_beats=", zero_beats, " zero_bpm=", zero_bpm, " detached_trace=", detached_trace,
		" slots_cleared=", slots_cleared, " released=", released)
	var passed: bool = mounted and retained and derived and zero_beats and zero_bpm and detached == 2.5 \
		and emptied == 0.0 and detached_trace and slots_cleared and released and int_min and int_max and wide_guard and bar_guard and bpm_guard and duration_guard
	print("AUDIO_PLAYLIST_METADATA_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)


func _verify_interactive_bar_width(source: AudioStream) -> bool:
	var silent := AudioStreamWAV.new()
	silent.format = AudioStreamWAV.FORMAT_16_BITS
	silent.mix_rate = 48000
	silent.loop_mode = AudioStreamWAV.LOOP_FORWARD
	var samples := PackedByteArray()
	samples.resize(2048)
	silent.data = samples
	silent.loop_end = 1024
	var passed := true
	for beats: int in [0, 1, -1, 2147483647, -2147483648, 4294967297, -4294967295, 1]:
		var source_playback := silent.instantiate_playback()
		source.call("kotlin_configure_bar", beats, source_playback.get_instance_id())
		var interactive := AudioStreamInteractive.new()
		interactive.clip_count = 2
		interactive.set_clip_stream(0, source)
		interactive.set_clip_stream(1, silent)
		interactive.add_transition(0, 1, AudioStreamInteractive.TRANSITION_FROM_TIME_NEXT_BAR,
			AudioStreamInteractive.TRANSITION_TO_TIME_START, AudioStreamInteractive.FADE_DISABLED, 1.0)
		# Driving mix_audio synchronously leaves the AudioServer mixer out of this probe.
		var playback := interactive.instantiate_playback() as AudioStreamPlaybackInteractive
		playback.start()
		playback.mix_audio(1.0, 32)
		playback.switch_to_clip(1)
		playback.mix_audio(1.0, 32)
		var expected_delay := beats > 0 and beats <= 2147483647
		var expected_trace := "bpm,bpm,bar,bar" if expected_delay else "bpm,bpm,bar"
		var delayed := playback.get_current_clip_index() == 0
		var trace: String = source.call("kotlin_metadata_trace")
		print("AUDIO_INTERACTIVE_BAR_WIDTH value=", beats, " delayed=", delayed, " trace=", trace)
		passed = delayed == expected_delay and trace == expected_trace and passed
		playback.stop()
		source.call("kotlin_configure_bar", 0, 0)
	print("AUDIO_INTERACTIVE_BAR_WIDTH_RESULT failures=", 0 if passed else 1)
	return passed
