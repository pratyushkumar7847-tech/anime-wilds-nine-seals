extends Control

@onready var hud: MobileHUD = get_parent().get_parent() as MobileHUD


func _draw() -> void:
	if hud == null:
		return
	var c := hud._joy_center
	var k := hud._joy_knob
	var r := hud._joy_radius
	draw_circle(c, r, Color(0.08, 0.12, 0.18, 0.42))
	draw_arc(c, r, 0.0, TAU, 36, Color(0.95, 0.88, 0.72, 0.72), 3.0)
	draw_circle(k, r * 0.42, Color(0.98, 0.85, 0.60, 0.82))
