extends Button
class_name WuWaGlassButton

@export var icon_kind: String = "jump"
@export var active_glow: bool = false
@export var secondary_flag: bool = false
@export var gold_ring: bool = false


func _ready() -> void:
	flat = true
	text = ""
	focus_mode = Control.FOCUS_NONE
	var empty_sb := StyleBoxEmpty.new()
	add_theme_stylebox_override("normal", empty_sb)
	add_theme_stylebox_override("hover", empty_sb)
	add_theme_stylebox_override("pressed", empty_sb)
	add_theme_stylebox_override("disabled", empty_sb)
	add_theme_stylebox_override("focus", empty_sb)
	button_down.connect(queue_redraw)
	button_up.connect(queue_redraw)
	toggled.connect(func(_on: bool): queue_redraw())
	mouse_entered.connect(queue_redraw)
	mouse_exited.connect(queue_redraw)


func set_active_glow(active: bool, sec: bool = false, use_gold: bool = false) -> void:
	active_glow = active
	secondary_flag = sec
	gold_ring = use_gold
	queue_redraw()


func _draw() -> void:
	var c := size * 0.5
	var r := minf(size.x, size.y) * 0.5 - 3.5
	if r <= 4.0:
		return

	var is_lit := active_glow or button_pressed or (toggle_mode and button_pressed)
	var is_hover := is_hovered()

	# Subtle outer glow ring when pressed/active
	if is_lit:
		var glow_col := Color(0.95, 0.85, 0.56, 0.42) if gold_ring else Color(0.72, 0.92, 1.0, 0.36)
		draw_arc(c, r + 2.2, 0.0, TAU, 48, glow_col, 2.8, true)

	# Dark-translucent glass fill (alpha ~0.30)
	var fill_col := (Color(0.16, 0.14, 0.08, 0.44) if gold_ring else Color(0.08, 0.14, 0.22, 0.42)) if is_lit else Color(0.04, 0.06, 0.10, 0.34 if is_hover else 0.30)
	draw_circle(c, r, fill_col)

	# Subtle top-arc inner specular glass rim
	draw_arc(c, r - 1.5, PI * 1.15, PI * 1.85, 24, Color(1.0, 1.0, 1.0, 0.18), 1.0, true)

	# Crisp thin white or pale-gold border (~0.65 default, brighter when active)
	var border_col := (Color(0.98, 0.90, 0.64, 0.98) if gold_ring else Color(0.82, 0.95, 1.0, 0.94)) if is_lit else Color(1.0, 1.0, 1.0, 0.65)
	draw_arc(c, r, 0.0, TAU, 48, border_col, 1.7 if (is_lit and gold_ring) else 1.5, true)

	# Programmatically drawn WHITE / PALE-GOLD vector line-art icon
	var col := (Color(1.0, 0.95, 0.82, 0.99) if gold_ring else Color(0.88, 0.97, 1.0, 0.98)) if is_lit else Color(1.0, 1.0, 1.0, 0.92)
	var dim_col := Color(1.0, 1.0, 1.0, 0.48)
	var s := r * 0.46
	var w := 2.0

	match icon_kind:
		"jump":
			# Upward leaping double chevron + dynamic upward arc
			draw_polyline(PackedVector2Array([
				c + Vector2(-s * 0.78, s * 0.28),
				c + Vector2(0.0, -s * 0.48),
				c + Vector2(s * 0.78, s * 0.28),
			]), col, w + 0.3, true)
			draw_polyline(PackedVector2Array([
				c + Vector2(-s * 0.50, s * 0.72),
				c + Vector2(0.0, s * 0.20),
				c + Vector2(s * 0.50, s * 0.72),
			]), col, w, true)
			draw_circle(c + Vector2(0.0, -s * 0.76), 2.1, col)
		"sprint":
			# Angled sprint silhouette + speed streaks
			var head := c + Vector2(s * 0.34, -s * 0.58)
			draw_circle(head, s * 0.17, col)
			# Torso leaning forward
			var neck := c + Vector2(s * 0.22, -s * 0.36)
			var hip := c + Vector2(-s * 0.06, s * 0.14)
			draw_line(neck, hip, col, w, true)
			# Arms
			draw_polyline(PackedVector2Array([
				c + Vector2(-s * 0.28, -s * 0.12),
				neck + Vector2(-s * 0.04, s * 0.08),
				c + Vector2(s * 0.58, -s * 0.16),
			]), col, w, true)
			# Striding legs
			draw_polyline(PackedVector2Array([
				hip,
				c + Vector2(s * 0.34, s * 0.34),
				c + Vector2(s * 0.18, s * 0.78),
			]), col, w, true)
			draw_polyline(PackedVector2Array([
				hip,
				c + Vector2(-s * 0.36, s * 0.42),
				c + Vector2(-s * 0.68, s * 0.66),
			]), col, w, true)
			# Wind streaks
			draw_line(c + Vector2(-s * 0.84, -s * 0.36), c + Vector2(-s * 0.42, -s * 0.36), col, 1.5, true)
			draw_line(c + Vector2(-s * 0.92, -s * 0.06), c + Vector2(-s * 0.56, -s * 0.06), col, 1.5, true)
		"sit":
			# Clean sitting figure silhouette on bench line
			draw_circle(c + Vector2(-s * 0.14, -s * 0.56), s * 0.17, col)
			# Back & seat & legs
			draw_polyline(PackedVector2Array([
				c + Vector2(-s * 0.16, -s * 0.30),
				c + Vector2(-s * 0.16, s * 0.18),
				c + Vector2(s * 0.36, s * 0.18),
				c + Vector2(s * 0.44, s * 0.70),
			]), col, w, true)
			# Relaxed arm
			draw_polyline(PackedVector2Array([
				c + Vector2(-s * 0.16, -s * 0.18),
				c + Vector2(s * 0.16, s * 0.04),
			]), col, w, true)
			# Step/ground line
			draw_line(c + Vector2(-s * 0.62, s * 0.44), c + Vector2(s * 0.20, s * 0.44), dim_col, 1.6, true)
		"window":
			# Minimalist shoji window shutter icon (closed frame or open wings)
			var w_rect := Rect2(c - Vector2(s * 0.64, s * 0.56), Vector2(s * 1.28, s * 1.12))
			draw_rect(w_rect, col, false, w)
			draw_line(c + Vector2(0.0, -s * 0.56), c + Vector2(0.0, s * 0.56), col, 1.6, true)
			if secondary_flag:
				# Open outward wing lines
				draw_polyline(PackedVector2Array([
					w_rect.position,
					w_rect.position + Vector2(-s * 0.26, s * 0.16),
					w_rect.position + Vector2(-s * 0.26, s * 0.96),
					w_rect.position + Vector2(0.0, s * 1.12),
				]), col, 1.5, true)
				draw_polyline(PackedVector2Array([
					w_rect.position + Vector2(s * 1.28, 0.0),
					w_rect.position + Vector2(s * 1.54, s * 0.16),
					w_rect.position + Vector2(s * 1.54, s * 0.96),
					w_rect.position + Vector2(s * 1.28, s * 1.12),
				]), col, 1.5, true)
			else:
				draw_line(c + Vector2(-s * 0.64, 0.0), c + Vector2(s * 0.64, 0.0), col, 1.4, true)
		"hero":
			# Diamond-star / Resonator emblem
			draw_polyline(PackedVector2Array([
				c + Vector2(0.0, -s * 0.80),
				c + Vector2(s * 0.28, -s * 0.28),
				c + Vector2(s * 0.80, 0.0),
				c + Vector2(s * 0.28, s * 0.28),
				c + Vector2(0.0, s * 0.80),
				c + Vector2(-s * 0.28, s * 0.28),
				c + Vector2(-s * 0.80, 0.0),
				c + Vector2(-s * 0.28, -s * 0.28),
				c + Vector2(0.0, -s * 0.80),
			]), col, 1.7, true)
			draw_circle(c, s * 0.16, col)
		"climb":
			# Minimalist ascending stone steps + royal upward chevron
			draw_polyline(PackedVector2Array([
				c + Vector2(-s * 0.72, s * 0.62),
				c + Vector2(-s * 0.28, s * 0.62),
				c + Vector2(-s * 0.28, s * 0.18),
				c + Vector2(s * 0.16, s * 0.18),
				c + Vector2(s * 0.16, -s * 0.26),
				c + Vector2(s * 0.68, -s * 0.26),
			]), col, w, true)
			draw_line(c + Vector2(-s * 0.56, -s * 0.10), c + Vector2(s * 0.18, -s * 0.74), col, 1.8, true)
			draw_polyline(PackedVector2Array([
				c + Vector2(-s * 0.12, -s * 0.76),
				c + Vector2(s * 0.18, -s * 0.74),
				c + Vector2(s * 0.14, -s * 0.44),
			]), col, 1.8, true)
		"lock":
			# Minimal padlock icon for future locked lobby slots
			var body := Rect2(c + Vector2(-s * 0.46, -s * 0.05), Vector2(s * 0.92, s * 0.72))
			draw_rect(body, dim_col, false, 1.6)
			draw_arc(c + Vector2(0.0, -s * 0.08), s * 0.30, PI, TAU, 16, dim_col, 1.6, true)
			draw_circle(c + Vector2(0.0, s * 0.30), 2.0, dim_col)
		"sleep":
			# Crescent moon + tiny stars for futon Day/Night rest
			draw_arc(c + Vector2(-s * 0.08, 0.0), s * 0.62, 0.55, TAU - 0.55, 22, col, w, true)
			draw_arc(c + Vector2(s * 0.24, -s * 0.14), s * 0.44, 1.35, 4.90, 18, col, 1.7, true)
			draw_circle(c + Vector2(s * 0.48, -s * 0.44), 1.8, col)
			draw_circle(c + Vector2(s * 0.62, -s * 0.10), 1.3, dim_col)
