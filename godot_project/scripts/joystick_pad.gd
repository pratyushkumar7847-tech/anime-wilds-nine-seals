extends Control

@onready var hud: MobileHUD = get_parent().get_parent() as MobileHUD


func _draw() -> void:
	if hud == null:
		return
	var c := hud._joy_center
	var k := hud._joy_knob
	var r := hud._joy_radius
	var active := hud._joy_touch_idx != -1

	# Sleek WuWa dark-translucent glass base + hairline white border
	draw_circle(c, r, Color(0.05, 0.07, 0.12, 0.28))
	draw_arc(c, r, 0.0, TAU, 48, Color(1.0, 1.0, 1.0, 0.65 if active else 0.45), 1.6, true)
	draw_arc(c, r * 0.56, 0.0, TAU, 36, Color(1.0, 1.0, 1.0, 0.16), 1.0, true)

	# Cardinal tick marks
	for i in 4:
		var ang := i * PI * 0.5
		var dir := Vector2(cos(ang), sin(ang))
		draw_line(c + dir * (r * 0.86), c + dir * (r * 0.96), Color(1.0, 1.0, 1.0, 0.32), 1.3, true)

	# Minimal glowing white thumb knob
	var halo_col := Color(0.76, 0.90, 1.0, 0.26) if active else Color(1.0, 1.0, 1.0, 0.14)
	draw_circle(k, r * 0.36, halo_col)
	draw_circle(k, r * 0.24, Color(1.0, 1.0, 1.0, 0.90 if active else 0.72))
	draw_arc(k, r * 0.24, 0.0, TAU, 32, Color(0.82, 0.93, 1.0, 0.95), 1.2, true)
