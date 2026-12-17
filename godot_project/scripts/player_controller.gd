extends CharacterBody3D
class_name PlayerController

@export var walk_speed: float = 7.0
@export var sprint_speed: float = 11.5
@export var jump_velocity: float = 7.4
@export var gravity: float = 20.0
@export var cam_sensitivity: float = 0.0055

@onready var cam_pivot: Node3D = $CameraPivot
@onready var spring_arm: SpringArm3D = $CameraPivot/SpringArm3D
@onready var visual_root: Node3D = $VisualRoot

const HERO_MODEL_PATH := "res://assets/characters/hero_sakura_player.glb"

var touch_move_vec: Vector2 = Vector2.ZERO
var touch_sprint: bool = false
var _cam_touch_idx: int = -1
var _yaw: float = 0.0
var _pitch: float = -0.32
var _run_phase: float = 0.0
var _idle_time: float = 0.0
var _last_safe_pos: Vector3 = Vector3(-24.0, 2.25, 0.0)


func _ready() -> void:
	floor_max_angle = deg_to_rad(52.0)
	floor_snap_length = 0.40
	floor_stop_on_slope = true
	floor_constant_speed = true
	_yaw = rotation.y
	rotation.y = 0.0
	visual_root.rotation.y = _yaw
	cam_pivot.top_level = true
	cam_pivot.global_position = global_position + Vector3(0, 1.5, 0)
	spring_arm.add_excluded_object(get_rid())
	_setup_character_visual()


func _setup_character_visual() -> void:
	if visual_root.get_child_count() == 0:
		var packed := load(HERO_MODEL_PATH) as PackedScene
		if packed:
			var inst := packed.instantiate()
			inst.name = "HeroSakura"
			visual_root.add_child(inst)
	for node in visual_root.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi:
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		if event.pressed and _cam_touch_idx == -1 and event.position.x > get_viewport().get_visible_rect().size.x * 0.38:
			_cam_touch_idx = event.index
		elif not event.pressed and event.index == _cam_touch_idx:
			_cam_touch_idx = -1
	elif event is InputEventScreenDrag and event.index == _cam_touch_idx:
		_yaw -= event.relative.x * cam_sensitivity
		_pitch = clamp(_pitch - event.relative.y * cam_sensitivity, -1.05, 0.35)
	elif event is InputEventMouseMotion and Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT):
		_yaw -= event.relative.x * cam_sensitivity
		_pitch = clamp(_pitch - event.relative.y * cam_sensitivity, -1.05, 0.35)


func trigger_jump() -> void:
	if is_on_floor():
		velocity.y = jump_velocity


func set_touch_move(vec: Vector2) -> void:
	touch_move_vec = vec


func set_sprint(active: bool) -> void:
	touch_sprint = active


func set_facing_yaw(yaw_rad: float) -> void:
	_yaw = yaw_rad
	if visual_root:
		visual_root.rotation.y = yaw_rad - rotation.y
	if cam_pivot:
		cam_pivot.global_position = global_position + Vector3(0.0, 1.55, 0.0)
		cam_pivot.rotation = Vector3(_pitch, _yaw, 0.0)


func _physics_process(delta: float) -> void:

	if is_on_floor() and global_position.y > 0.2:
		_last_safe_pos = global_position

	# Void fall safety net (recovers to last solid floor if ever out-of-bounds)
	if global_position.y < -10.0:
		velocity = Vector3.ZERO
		global_position = _last_safe_pos + Vector3(0.0, 0.6, 0.0)

	if not is_on_floor():
		velocity.y -= gravity * delta

	if Input.is_action_just_pressed("jump") and is_on_floor():
		velocity.y = jump_velocity

	var kb_dir := Vector2(
		Input.get_action_strength("move_right") - Input.get_action_strength("move_left"),
		Input.get_action_strength("move_back") - Input.get_action_strength("move_forward")
	)
	var input_vec := touch_move_vec if touch_move_vec.length() > 0.08 else kb_dir
	if input_vec.length() > 1.0:
		input_vec = input_vec.normalized()

	var cam_basis := Basis(Vector3.UP, _yaw)
	var move_dir := (cam_basis * Vector3(input_vec.x, 0.0, input_vec.y))
	move_dir.y = 0.0
	if move_dir.length() > 0.001:
		move_dir = move_dir.normalized()

	var is_sprinting := touch_sprint or Input.is_action_pressed("sprint") or input_vec.length() > 0.85
	var target_speed := sprint_speed if is_sprinting else walk_speed

	if move_dir.length() > 0.01:
		velocity.x = lerpf(velocity.x, move_dir.x * target_speed, 12.0 * delta)
		velocity.z = lerpf(velocity.z, move_dir.z * target_speed, 12.0 * delta)
		var target_yaw := atan2(-move_dir.x, -move_dir.z)
		visual_root.rotation.y = lerp_angle(visual_root.rotation.y, target_yaw - rotation.y, 12.0 * delta)
		_run_phase += delta * (13.0 if is_sprinting else 8.5)
		var grounded := is_on_floor()
		var bob := absf(sin(_run_phase)) * (0.065 if is_sprinting else 0.038) if grounded else 0.0
		var target_lean := (-0.09 if is_sprinting else -0.045) if grounded else -0.03
		var target_sway := cos(_run_phase) * (0.030 if is_sprinting else 0.016) if grounded else 0.0
		visual_root.position.y = lerpf(visual_root.position.y, bob, 14.0 * delta)
		visual_root.rotation.x = lerpf(visual_root.rotation.x, target_lean, 10.0 * delta)
		visual_root.rotation.z = lerpf(visual_root.rotation.z, target_sway, 10.0 * delta)
		visual_root.scale = visual_root.scale.lerp(Vector3.ONE, 10.0 * delta)
	else:
		velocity.x = lerpf(velocity.x, 0.0, 14.0 * delta)
		velocity.z = lerpf(velocity.z, 0.0, 14.0 * delta)
		_idle_time += delta
		var breath := sin(_idle_time * 2.1)
		var idle_scale := Vector3(1.0 - breath * 0.005, 1.0 + breath * 0.010, 1.0 - breath * 0.005)
		visual_root.position.y = lerpf(visual_root.position.y, 0.0, 10.0 * delta)
		visual_root.rotation.x = lerpf(visual_root.rotation.x, 0.0, 10.0 * delta)
		visual_root.rotation.z = lerpf(visual_root.rotation.z, sin(_idle_time * 1.05) * 0.010, 6.0 * delta)
		visual_root.scale = visual_root.scale.lerp(idle_scale, 8.0 * delta)

	move_and_slide()

	# Smooth camera follow
	var desired_pivot := global_position + Vector3(0.0, 1.55, 0.0)
	cam_pivot.global_position = cam_pivot.global_position.lerp(desired_pivot, 16.0 * delta)
	cam_pivot.rotation = Vector3(_pitch, _yaw, 0.0)
