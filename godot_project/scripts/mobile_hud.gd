extends CanvasLayer
class_name MobileHUD

signal window_toggle_pressed

@export var player_path: NodePath

var _player: PlayerController = null
var _joy_touch_idx: int = -1
var _joy_center := Vector2(150.0, 560.0)
var _joy_knob := Vector2(150.0, 560.0)
var _joy_radius: float = 78.0

@onready var joy_overlay: Control = $TouchLayer/JoystickPad
@onready var touch_layer: Control = $TouchLayer
@onready var location_label: Label = $TopBar/HBox/LocationLabel
@onready var fps_label: Label = $TopBar/HBox/FPSLabel
@onready var jump_btn: Button = $TouchLayer/JumpButton
@onready var sprint_btn: Button = $TouchLayer/SprintButton

var window_btn: Button = null
var sit_btn: Button = null


func _ready() -> void:
	if not player_path.is_empty():
		_player = get_node_or_null(player_path) as PlayerController
	jump_btn.pressed.connect(func():
		if _player:
			_player.trigger_jump()
	)
	sprint_btn.toggled.connect(func(on: bool):
		if _player:
			_player.set_sprint(on)
	)
	_create_window_button()
	_create_sit_button()
	if _player:
		_player.sit_state_changed.connect(_on_sit_state_changed)
	_reposition_joystick()
	get_viewport().size_changed.connect(_reposition_joystick)


func _create_window_button() -> void:
	window_btn = Button.new()
	window_btn.name = "WindowButton"
	window_btn.text = "Open Window"
	window_btn.visible = false
	window_btn.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	window_btn.offset_left = -242.0
	window_btn.offset_top = -176.0
	window_btn.offset_right = -36.0
	window_btn.offset_bottom = -124.0
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.10, 0.14, 0.22, 0.72)
	style.set_border_width_all(2)
	style.border_color = Color(0.95, 0.84, 0.58, 0.88)
	style.set_corner_radius_all(22)
	window_btn.add_theme_stylebox_override("normal", style)
	window_btn.pressed.connect(func():
		window_toggle_pressed.emit()
	)
	touch_layer.add_child(window_btn)


func _create_sit_button() -> void:
	sit_btn = Button.new()
	sit_btn.name = "SitButton"
	sit_btn.text = "Sit"
	sit_btn.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	sit_btn.offset_left = -334.0
	sit_btn.offset_top = -98.0
	sit_btn.offset_right = -256.0
	sit_btn.offset_bottom = -36.0
	var style_normal := StyleBoxFlat.new()
	style_normal.bg_color = Color(0.10, 0.14, 0.22, 0.64)
	style_normal.set_border_width_all(2)
	style_normal.border_color = Color(0.95, 0.84, 0.58, 0.85)
	style_normal.set_corner_radius_all(24)
	sit_btn.add_theme_stylebox_override("normal", style_normal)

	var style_pressed := StyleBoxFlat.new()
	style_pressed.bg_color = Color(0.76, 0.54, 0.18, 0.85)
	style_pressed.set_border_width_all(2)
	style_pressed.border_color = Color(1.0, 0.92, 0.70, 0.98)
	style_pressed.set_corner_radius_all(24)
	sit_btn.add_theme_stylebox_override("pressed", style_pressed)

	sit_btn.pressed.connect(func():
		if _player:
			_player.toggle_sit()
	)
	touch_layer.add_child(sit_btn)


func _on_sit_state_changed(sitting: bool) -> void:
	if sit_btn:
		sit_btn.text = "Stand" if sitting else "Sit"


func set_window_toggle_visible(vis: bool, windows_open: bool = false) -> void:
	if window_btn == null:
		return
	window_btn.visible = vis
	window_btn.text = "Close Window" if windows_open else "Open Window"


func get_window_button() -> Button:
	return window_btn


func _reposition_joystick() -> void:
	var vp := get_viewport().get_visible_rect().size
	_joy_center = Vector2(145.0, vp.y - 145.0)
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
