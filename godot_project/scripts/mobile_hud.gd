extends CanvasLayer
class_name MobileHUD

signal window_toggle_pressed
signal lobby_pressed
signal sleep_pressed

@export var player_path: NodePath

var _player: PlayerController = null
var _joy_touch_idx: int = -1
var _joy_center := Vector2(145.0, 565.0)
var _joy_knob := Vector2(145.0, 565.0)
var _joy_radius: float = 76.0
var _windows_open_state: bool = false

@onready var joy_overlay: Control = $TouchLayer/JoystickPad
@onready var touch_layer: Control = $TouchLayer
@onready var top_bar: PanelContainer = $TopBar
@onready var location_label: Label = $TopBar/HBox/LocationLabel
@onready var fps_label: Label = $TopBar/HBox/FPSLabel
@onready var jump_btn: Button = $TouchLayer/JumpButton
@onready var sprint_btn: Button = $TouchLayer/SprintButton

var window_btn: WuWaGlassButton = null
var sit_btn: WuWaGlassButton = null
var climb_btn: WuWaGlassButton = null
var lobby_btn: Button = null
var sleep_btn: WuWaGlassButton = null
var _climb_tween: Tween = null


func _ready() -> void:
	if not player_path.is_empty():
		_player = get_node_or_null(player_path) as PlayerController

	_style_top_bar()
	_upgrade_button_to_glass(jump_btn, "jump", false)
	_upgrade_button_to_glass(sprint_btn, "sprint", true)

	jump_btn.pressed.connect(func():
		if _player:
			_player.trigger_jump()
	)
	sprint_btn.toggled.connect(func(on: bool):
		if _player:
			_player.set_sprint(on)
		if sprint_btn is WuWaGlassButton:
			(sprint_btn as WuWaGlassButton).set_active_glow(on)
	)

	_create_window_button()
	_create_sit_button()
	_create_climb_button()
	_create_lobby_button()
	_create_sleep_button()

	if _player:
		_player.sit_state_changed.connect(_on_sit_state_changed)
		_player.stair_proximity_changed.connect(_on_stair_proximity_changed)
		_player.stair_climb_mode_changed.connect(_on_stair_climb_mode_changed)
	_reposition_joystick()
	get_viewport().size_changed.connect(_reposition_joystick)


func _style_top_bar() -> void:
	if top_bar:
		var bar_style := StyleBoxFlat.new()
		bar_style.bg_color = Color(0.05, 0.07, 0.12, 0.36)
		bar_style.set_border_width_all(1)
		bar_style.border_color = Color(1.0, 1.0, 1.0, 0.38)
		bar_style.set_corner_radius_all(14)
		bar_style.content_margin_left = 14.0
		bar_style.content_margin_top = 6.0
		bar_style.content_margin_right = 14.0
		bar_style.content_margin_bottom = 6.0
		top_bar.add_theme_stylebox_override("panel", bar_style)
	if location_label:
		location_label.add_theme_color_override("font_color", Color(0.97, 0.98, 1.0, 0.96))
	if fps_label:
		fps_label.add_theme_color_override("font_color", Color(0.84, 0.93, 1.0, 0.88))


func _upgrade_button_to_glass(btn: Button, icon: String, is_toggle: bool) -> void:
	if btn == null:
		return
	btn.set_script(WuWaGlassButton)
	var gb := btn as WuWaGlassButton
	gb.icon_kind = icon
	gb.toggle_mode = is_toggle
	gb._ready()


func _create_window_button() -> void:
	window_btn = WuWaGlassButton.new()
	window_btn.name = "WindowButton"
	window_btn.icon_kind = "window"
	window_btn.visible = false
	window_btn.tooltip_text = "Open Window"
	window_btn.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	window_btn.offset_left = -106.0
	window_btn.offset_top = -208.0
	window_btn.offset_right = -42.0
	window_btn.offset_bottom = -144.0

	var prompt_lbl := Label.new()
	prompt_lbl.name = "PromptLabel"
	prompt_lbl.text = "Open Window"
	prompt_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	prompt_lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	prompt_lbl.add_theme_font_size_override("font_size", 11)
	prompt_lbl.add_theme_color_override("font_color", Color(0.97, 0.99, 1.0, 0.96))
	prompt_lbl.add_theme_color_override("font_shadow_color", Color(0.03, 0.05, 0.10, 0.85))
	prompt_lbl.add_theme_constant_override("shadow_offset_x", 1)
	prompt_lbl.add_theme_constant_override("shadow_offset_y", 1)
	prompt_lbl.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	prompt_lbl.offset_left = -28.0
	prompt_lbl.offset_right = 28.0
	prompt_lbl.offset_top = -20.0
	prompt_lbl.offset_bottom = -2.0
	window_btn.add_child(prompt_lbl)

	window_btn.pressed.connect(func():
		window_toggle_pressed.emit()
	)
	touch_layer.add_child(window_btn)


func _create_sit_button() -> void:
	sit_btn = WuWaGlassButton.new()
	sit_btn.name = "SitButton"
	sit_btn.icon_kind = "sit"
	sit_btn.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	sit_btn.offset_left = -286.0
	sit_btn.offset_top = -84.0
	sit_btn.offset_right = -226.0
	sit_btn.offset_bottom = -24.0
	sit_btn.pressed.connect(func():
		if _player:
			_player.toggle_sit()
	)
	touch_layer.add_child(sit_btn)


func _create_climb_button() -> void:
	climb_btn = WuWaGlassButton.new()
	climb_btn.name = "ClimbStairsButton"
	climb_btn.icon_kind = "climb"
	climb_btn.visible = false
	climb_btn.modulate.a = 0.0
	climb_btn.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	climb_btn.offset_left = -202.0
	climb_btn.offset_top = -180.0
	climb_btn.offset_right = -138.0
	climb_btn.offset_bottom = -116.0
	climb_btn.pressed.connect(func():
		if _player:
			_player.toggle_stair_climb()
	)
	touch_layer.add_child(climb_btn)


func _create_lobby_button() -> void:
	lobby_btn = Button.new()
	lobby_btn.name = "LobbyButton"
	lobby_btn.text = "Lobby"
	lobby_btn.focus_mode = Control.FOCUS_NONE
	lobby_btn.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	lobby_btn.offset_left = -114.0
	lobby_btn.offset_top = 16.0
	lobby_btn.offset_right = -18.0
	lobby_btn.offset_bottom = 52.0

	var pill_n := StyleBoxFlat.new()
	pill_n.bg_color = Color(0.05, 0.07, 0.12, 0.36)
	pill_n.set_border_width_all(1)
	pill_n.border_color = Color(1.0, 1.0, 1.0, 0.55)
	pill_n.set_corner_radius_all(18)

	var pill_p := StyleBoxFlat.new()
	pill_p.bg_color = Color(0.14, 0.22, 0.34, 0.55)
	pill_p.set_border_width_all(1)
	pill_p.border_color = Color(0.84, 0.96, 1.0, 0.95)
	pill_p.set_corner_radius_all(18)

	lobby_btn.add_theme_stylebox_override("normal", pill_n)
	lobby_btn.add_theme_stylebox_override("hover", pill_p)
	lobby_btn.add_theme_stylebox_override("pressed", pill_p)
	lobby_btn.add_theme_color_override("font_color", Color(0.97, 0.98, 1.0, 0.96))
	lobby_btn.add_theme_font_size_override("font_size", 14)
	lobby_btn.pressed.connect(func():
		lobby_pressed.emit()
	)
	touch_layer.add_child(lobby_btn)


func _on_sit_state_changed(sitting: bool) -> void:
	if sit_btn:
		sit_btn.set_active_glow(sitting, sitting)


func _on_stair_proximity_changed(near_stair: bool) -> void:
	var should_show: bool = near_stair or (_player != null and _player.is_stair_climbing())
	set_climb_button_visible(should_show)


func _on_stair_climb_mode_changed(climbing: bool) -> void:
	if climb_btn:
		climb_btn.set_active_glow(climbing, climbing, climbing)
	var should_show: bool = climbing or (_player != null and _player.is_near_stair())
	set_climb_button_visible(should_show)


func set_climb_button_visible(vis: bool) -> void:
	if climb_btn == null:
		return
	if _climb_tween and _climb_tween.is_valid():
		_climb_tween.kill()
	if vis:
		climb_btn.visible = true
		_climb_tween = create_tween()
		_climb_tween.tween_property(climb_btn, "modulate:a", 1.0, 0.16).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	else:
		_climb_tween = create_tween()
		_climb_tween.tween_property(climb_btn, "modulate:a", 0.0, 0.16).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
		_climb_tween.tween_callback(func():
			if climb_btn and climb_btn.modulate.a <= 0.05:
				climb_btn.visible = false
		)


func get_climb_button() -> Button:
	return climb_btn


func set_window_toggle_visible(vis: bool, windows_open: bool = false) -> void:
	_windows_open_state = windows_open
	if window_btn == null:
		return
	var prompt_txt := "Close Window" if windows_open else "Open Window"
	window_btn.visible = vis
	window_btn.tooltip_text = prompt_txt
	var lbl := window_btn.get_node_or_null("PromptLabel") as Label
	if lbl != null:
		lbl.text = prompt_txt
	window_btn.set_active_glow(windows_open, windows_open)


func is_windows_open_state() -> bool:
	return _windows_open_state


func get_window_button() -> Button:
	return window_btn


func _create_sleep_button() -> void:
	sleep_btn = WuWaGlassButton.new()
	sleep_btn.name = "SleepButton"
	sleep_btn.icon_kind = "sleep"
	sleep_btn.visible = false
	sleep_btn.tooltip_text = "Sleep"
	sleep_btn.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	sleep_btn.offset_left = -286.0
	sleep_btn.offset_top = -176.0
	sleep_btn.offset_right = -222.0
	sleep_btn.offset_bottom = -112.0
	var lbl := Label.new()
	lbl.name = "PromptLabel"
	lbl.text = "Sleep"
	lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
	lbl.add_theme_font_size_override("font_size", 11)
	lbl.add_theme_color_override("font_color", Color(0.97, 0.99, 1.0, 0.96))
	lbl.add_theme_color_override("font_shadow_color", Color(0.03, 0.05, 0.10, 0.85))
	lbl.add_theme_constant_override("shadow_offset_x", 1)
	lbl.add_theme_constant_override("shadow_offset_y", 1)
	lbl.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	lbl.offset_left = -20.0
	lbl.offset_right = 20.0
	lbl.offset_top = -20.0
	lbl.offset_bottom = -2.0
	sleep_btn.add_child(lbl)
	sleep_btn.pressed.connect(func(): sleep_pressed.emit())
	touch_layer.add_child(sleep_btn)


func set_sleep_button_visible(vis: bool, is_night: bool = false) -> void:
	if sleep_btn == null:
		return
	var txt := "Rest (Day)" if is_night else "Sleep (Night)"
	sleep_btn.visible = vis
	sleep_btn.tooltip_text = txt
	var lbl := sleep_btn.get_node_or_null("PromptLabel") as Label
	if lbl != null:
		lbl.text = "Morning" if is_night else "Sleep"
	sleep_btn.set_active_glow(is_night, is_night)


func get_sleep_button() -> Button:
	return sleep_btn


func _reposition_joystick() -> void:
	var vp := get_viewport().get_visible_rect().size
	_joy_center = Vector2(142.0, vp.y - 138.0)
	if _joy_touch_idx == -1:
		_joy_knob = _joy_center
	joy_overlay.queue_redraw()


func _process(_delta: float) -> void:
	fps_label.text = "%d FPS" % Engine.get_frames_per_second()


func set_location_text(loc_name: String) -> void:
	location_label.text = loc_name


func _input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		if event.pressed and _joy_touch_idx == -1:
			if event.position.distance_to(_joy_center) <= _joy_radius * 1.9:
				_joy_touch_idx = event.index
				_update_joystick(event.position)
				get_viewport().set_input_as_handled()
		elif not event.pressed and event.index == _joy_touch_idx:
			_joy_touch_idx = -1
			_joy_knob = _joy_center
			if _player:
				_player.set_touch_move(Vector2.ZERO)
			joy_overlay.queue_redraw()
			get_viewport().set_input_as_handled()
	elif event is InputEventScreenDrag and event.index == _joy_touch_idx:
		_update_joystick(event.position)
		get_viewport().set_input_as_handled()


func _update_joystick(pos: Vector2) -> void:
	var delta := pos - _joy_center
	if delta.length() > _joy_radius:
		delta = delta.normalized() * _joy_radius
	_joy_knob = _joy_center + delta
	if _player:
		var norm := delta / _joy_radius
		_player.set_touch_move(Vector2(norm.x, norm.y))
	joy_overlay.queue_redraw()
