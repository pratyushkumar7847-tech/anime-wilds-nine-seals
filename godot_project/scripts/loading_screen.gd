extends CanvasLayer
class_name LoadingScreen

signal finished

const SPLASH_PATH := "res://assets/ui/loading_splash.png"
const ZONE01_SCENE_PATH := "res://scenes/Zone01_Full.tscn"

var _progress: float = 0.0
var _elapsed: float = 0.0
var _min_duration: float = 1.85
var _done: bool = false
var _fade_started: bool = false
var _threaded_started: bool = false

@onready var root_ctrl: Control = $Root
@onready var splash_rect: TextureRect = $Root/SplashImage
@onready var progress_bar: Control = $Root/BottomBarContainer/HairlineBar
@onready var status_label: Label = $Root/BottomBarContainer/StatusLabel
@onready var skip_btn: Button = $Root/SkipButton


class HairlineProgressBar extends Control:
	var value: float = 0.0:
		set(v):
			value = clampf(v, 0.0, 1.0)
			queue_redraw()

	func _draw() -> void:
		var w := size.x
		var cy := size.y * 0.5
		if w <= 2.0:
			return
		# Track hairline
		draw_line(Vector2(0.0, cy), Vector2(w, cy), Color(1.0, 1.0, 1.0, 0.16), 2.0, true)

		var fill_w := w * value
		if fill_w > 1.0:
			# Soft violet-to-white glow halo
			draw_line(Vector2(0.0, cy), Vector2(fill_w, cy), Color(0.68, 0.52, 1.0, 0.32), 6.0, true)
			# White-to-violet crisp segmented gradient fill
			var segs := 16
			for i in range(segs):
				var t0 := float(i) / float(segs)
				var t1 := float(i + 1) / float(segs)
				var x0 := fill_w * t0
				var x1 := fill_w * t1
				var col := Color(0.96, 0.97, 1.0, 0.96).lerp(Color(0.68, 0.50, 1.0, 0.98), (t0 + t1) * 0.5)
				if i >= segs - 3:
					col = col.lerp(Color(1.0, 1.0, 1.0, 1.0), 0.72)
				draw_line(Vector2(x0, cy), Vector2(x1, cy), col, 2.5, true)
			# Glowing white leading spark
			draw_circle(Vector2(fill_w, cy), 4.0, Color(0.84, 0.74, 1.0, 0.45))
			draw_circle(Vector2(fill_w, cy), 2.1, Color(1.0, 1.0, 1.0, 1.0))


func _ready() -> void:
	layer = 20
	if splash_rect:
		var tex := load(SPLASH_PATH) as Texture2D
		if tex:
			splash_rect.texture = tex
		splash_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		splash_rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		splash_rect.pivot_offset_ratio = Vector2(0.5, 0.5)

	if progress_bar:
		progress_bar.set_script(HairlineProgressBar)
		progress_bar.set("value", 0.0)

	if skip_btn:
		_style_skip_pill()
		skip_btn.pressed.connect(skip_loading)

	if ResourceLoader.exists(ZONE01_SCENE_PATH):
		var err := ResourceLoader.load_threaded_request(ZONE01_SCENE_PATH)
		_threaded_started = (err == OK)

	_update_status(0.0)


func _style_skip_pill() -> void:
	skip_btn.text = "SKIP"
	skip_btn.focus_mode = Control.FOCUS_NONE
	var pill_n := StyleBoxFlat.new()
	pill_n.bg_color = Color(0.04, 0.06, 0.11, 0.45)
	pill_n.set_border_width_all(1)
	pill_n.border_color = Color(1.0, 1.0, 1.0, 0.60)
	pill_n.set_corner_radius_all(16)
	var pill_p := StyleBoxFlat.new()
	pill_p.bg_color = Color(0.18, 0.16, 0.30, 0.72)
	pill_p.set_border_width_all(1)
	pill_p.border_color = Color(1.0, 1.0, 1.0, 0.95)
	pill_p.set_corner_radius_all(16)
	skip_btn.add_theme_stylebox_override("normal", pill_n)
	skip_btn.add_theme_stylebox_override("hover", pill_p)
	skip_btn.add_theme_stylebox_override("pressed", pill_p)
	skip_btn.add_theme_color_override("font_color", Color(0.98, 0.98, 1.0, 0.96))
	skip_btn.add_theme_font_size_override("font_size", 13)


func _process(delta: float) -> void:
	_elapsed += delta
	# Subtle slow Ken Burns zoom breathing
	if splash_rect:
		var breath := 1.0 + 0.042 * (0.5 - 0.5 * cos(_elapsed * 0.65))
		splash_rect.scale = Vector2(breath, breath)

	if _done:
		return

	var real_prog := 1.0
	if _threaded_started:
		var prog_arr: Array = []
		var st := ResourceLoader.load_threaded_get_status(ZONE01_SCENE_PATH, prog_arr)
		if st == ResourceLoader.THREAD_LOAD_IN_PROGRESS and not prog_arr.is_empty():
			real_prog = clampf(float(prog_arr[0]), 0.0, 0.98)
		elif st == ResourceLoader.THREAD_LOAD_LOADED:
			real_prog = 1.0

	var time_prog := clampf(_elapsed / _min_duration, 0.0, 1.0)
	var target_prog := minf(time_prog, real_prog)
	_progress = lerpf(_progress, target_prog, minf(1.0, delta * 9.0))
	if target_prog >= 0.995 and _elapsed >= _min_duration:
		_progress = 1.0

	_update_status(_progress)
	if _progress >= 0.999:
		_complete_and_crossfade()


func _update_status(p: float) -> void:
	if progress_bar:
		progress_bar.set("value", p)
	if status_label:
		status_label.text = "Loading Sakura Harbour... %d%%" % int(round(p * 100.0))


func skip_loading() -> void:
	if _fade_started:
		return
	_progress = 1.0
	_update_status(1.0)
	_complete_and_crossfade()


func _complete_and_crossfade() -> void:
	if _fade_started:
		return
	_done = true
	_fade_started = true
	finished.emit()
	if root_ctrl:
		root_ctrl.mouse_filter = Control.MOUSE_FILTER_IGNORE
		if skip_btn:
			skip_btn.disabled = true
		var tw := create_tween()
		tw.tween_property(root_ctrl, "modulate:a", 0.0, 0.55).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
		tw.tween_callback(func():
			queue_free()
		)
	else:
		queue_free()


func get_progress_ratio() -> float:
	return _progress
