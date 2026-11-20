@tool
extends RefCounted

static func counters() -> String:
	return KotlinScript.new().probe_state()
