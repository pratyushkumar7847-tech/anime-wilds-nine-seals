extends CanvasLayer
class_name MobileHUD

signal portal_requested

@export var player_path: NodePath

var _player: PlayerController = null
var _joy_touch_idx: int = -1
var _joy_center := Vector2(150.0, 560.0)
var _joy_knob := Vector2(150.0, 560.0)
var _joy_radius: float = 78.0

@onready var joy_overlay: Control = $TouchLayer/JoystickPad
@onready var location_label: Label = $TopBar/HBox/LocationLabel
@onready var fps_label: Label = $TopBar/HBox/FPSLabel
@onready var interact_btn: Button = $TouchLayer/InteractButton
@onready var jump_btn: Button = $TouchLayer/JumpButton
@onready var sprint_btn: Button = $TouchLayer/SprintButton


func _ready() -> void:
	if not player_path.is_empty():
		_player = get_node_or_null(player_path) as PlayerController
	interact_btn.visible = false
	interact_btn.pressed.connect(func():
		if _player:
			_player.interact_nearby()
		portal_requested.emit()
	)
	jump_btn.pressed.connect(func():
		if _player:
			_player.trigger_jump()
	)
	sprint_btn.toggled.connect(func(on: bool):
		if _player:
			_player.set_sprint(on)
	)
	_reposition_joystick()
	get_viewport().size_changed.connect(_reposition_joystick)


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


func show_interact_prompt(visible_flag: bool, text_label: String = "Enter") -> void:
	interact_btn.visible = visible_flag
	if visible_flag:
		interact_btn.text = text_label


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
