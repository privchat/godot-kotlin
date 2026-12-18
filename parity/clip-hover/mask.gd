extends RefCounted

# Offscreen control for the native frame checker. Use actual Control geometry;
# this does not exercise the system compositor or native event delivery.
const Draw := preload("res://dual_draw.gd")
const GREEN := """
#version 450
layout(location=0) out vec4 color;
void main() { color = vec4(0.0, 1.0, 0.0, 1.0); }
"""

func render(root: Window, host: Control, dst: Control) -> Image:
	var target := Draw.Target.new()
	var fixture := load("res://scripts/kotlin_compute_readback.kt") as Script
	if not target.open(root, fixture, 160, 160, GREEN):
		target.close()
		return null
	# A reflected Control can have its local origin at the right edge.
	var footprint := dst.get_global_transform() * Rect2(Vector2.ZERO, dst.size)
	var area := Rect2i(footprint).intersection(Rect2i(0, 0, 160, 160))
	if host.clip_contents:
		area = area.intersection(Rect2i(host.get_global_rect()))
	var rd := target.rd
	var draw := rd.draw_list_begin(target.framebuffer, RenderingDevice.DRAW_CLEAR_COLOR_0, [Color.RED])
	rd.draw_list_bind_render_pipeline(draw, target.pipeline)
	rd.draw_list_enable_scissor(draw, area)
	rd.draw_list_draw(draw, false, 1, 3)
	rd.draw_list_end()
	rd.submit()
	rd.sync()
	var captured := target.snapshot() and target.snapshot()
	if not target.close(true) or not captured or target.snapshots[0] != target.snapshots[1]:
		return null
	return Image.create_from_data(160, 160, false, Image.FORMAT_RGBA8, target.snapshots[0])
