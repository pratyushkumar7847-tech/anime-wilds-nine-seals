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

var touch_move_vec: Vector2 = Vector2.ZERO
var touch_sprint: bool = false
var _cam_touch_idx: int = -1
var _yaw: float = 0.0
var _pitch: float = -0.32
var _run_phase: float = 0.0
var _nearby_portal: Node = null
var _portal_cooldown: float = 0.0
var _last_safe_pos: Vector3 = Vector3(-24.0, 2.25, 0.0)


func _ready() -> void:
	floor_max_angle = deg_to_rad(52.0)
	floor_snap_length = 0.40
	floor_stop_on_slope = true
	floor_constant_speed = true
	_yaw = rotation.y
	visual_root.rotation.y = _yaw
	cam_pivot.top_level = true
	cam_pivot.global_position = global_position + Vector3(0, 1.5, 0)
	spring_arm.add_excluded_object(get_rid())
	_build_anime_character_mesh()


func _build_anime_character_mesh() -> void:
	if visual_root.get_child_count() > 0:
		return
	var mats := {
		"skin": _make_mat(Color(0.98, 0.84, 0.75), 0.75),
		"hair": _make_mat(Color(0.11, 0.12, 0.17), 0.55),
		"coat": _make_mat(Color(0.55, 0.16, 0.14), 0.78),
		"cream": _make_mat(Color(0.92, 0.89, 0.82), 0.82),
		"dark": _make_mat(Color(0.14, 0.14, 0.18), 0.80),
		"gold": _make_mat(Color(0.86, 0.68, 0.25), 0.35, 0.7),
		"scarf": _make_mat(Color(0.22, 0.62, 0.74), 0.75),
	}

	# Legs
	for side in [-0.14, 0.14]:
		var leg := MeshInstance3D.new()
		var lm := CapsuleMesh.new()
		lm.radius = 0.095
		lm.height = 0.78
		leg.mesh = lm
		leg.material_override = mats["dark"]
		leg.position = Vector3(side, 0.40, 0)
		visual_root.add_child(leg)

	# Torso Coat
	var torso := MeshInstance3D.new()
	var tm := CylinderMesh.new()
	tm.top_radius = 0.20
	tm.bottom_radius = 0.27
	tm.height = 0.72
	torso.mesh = tm
	torso.material_override = mats["cream"]
	torso.position = Vector3(0, 1.06, 0)
	visual_root.add_child(torso)

	# Coat Haori Shoulder Mantel
	var haori := MeshInstance3D.new()
	var hm := CylinderMesh.new()
	hm.top_radius = 0.24
	hm.bottom_radius = 0.32
	hm.height = 0.55
	haori.mesh = hm
	haori.material_override = mats["coat"]
	haori.position = Vector3(0, 1.12, 0.02)
	visual_root.add_child(haori)

	# Arms
	for side in [-0.28, 0.28]:
		var arm := MeshInstance3D.new()
		var am := CapsuleMesh.new()
		am.radius = 0.075
		am.height = 0.60
		arm.mesh = am
		arm.material_override = mats["coat"]
		arm.position = Vector3(side, 1.04, 0)
		arm.rotation_degrees.z = -12.0 if side > 0 else 12.0
		visual_root.add_child(arm)

	# Flowing Scarf / Cape
	var scarf := MeshInstance3D.new()
	var sm := BoxMesh.new()
	sm.size = Vector3(0.32, 0.52, 0.06)
	scarf.mesh = sm
	scarf.material_override = mats["scarf"]
	scarf.position = Vector3(0.0, 1.15, 0.24)
	scarf.rotation_degrees.x = 16.0
	visual_root.add_child(scarf)

	# Head & Anime Hair
	var head := MeshInstance3D.new()
	var hdm := SphereMesh.new()
	hdm.radius = 0.175
	hdm.height = 0.35
	head.mesh = hdm
	head.material_override = mats["skin"]
	head.position = Vector3(0, 1.58, 0)
	visual_root.add_child(head)

	var hair := MeshInstance3D.new()
	var hrm := SphereMesh.new()
	hrm.radius = 0.19
	hrm.height = 0.36
	hair.mesh = hrm
	hair.material_override = mats["hair"]
	hair.position = Vector3(0, 1.62, 0.03)
	visual_root.add_child(hair)

	# Katana Scabbard on Back
	var sword := MeshInstance3D.new()
	var swm := CylinderMesh.new()
	swm.top_radius = 0.032
	swm.bottom_radius = 0.025
	swm.height = 1.15
	sword.mesh = swm
	sword.material_override = mats["gold"]
	sword.position = Vector3(0.06, 1.18, 0.22)
	sword.rotation_degrees = Vector3(12.0, 0.0, -34.0)
	visual_root.add_child(sword)


func _make_mat(col: Color, rough: float, metal: float = 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.roughness = rough
	m.metallic = metal
	return m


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
	elif event is InputEventKey and event.pressed and not event.echo:
		if event.keycode == KEY_E or event.keycode == KEY_F:
			interact_nearby()


func trigger_jump() -> void:
	if is_on_floor():
		velocity.y = jump_velocity


func set_touch_move(vec: Vector2) -> void:
	touch_move_vec = vec


func set_sprint(active: bool) -> void:
	touch_sprint = active


func start_portal_cooldown(seconds: float) -> void:
	_portal_cooldown = max(_portal_cooldown, seconds)


func can_use_portal() -> bool:
	return _portal_cooldown <= 0.0


func set_facing_yaw(yaw_rad: float) -> void:
	_yaw = yaw_rad
	if visual_root:
		visual_root.rotation.y = yaw_rad
	if cam_pivot:
		cam_pivot.global_position = global_position + Vector3(0.0, 1.55, 0.0)
		cam_pivot.rotation = Vector3(_pitch, _yaw, 0.0)


func set_nearby_portal(portal: Node) -> void:
	_nearby_portal = portal


func interact_nearby() -> void:
	if _nearby_portal != null and _nearby_portal.has_method("activate"):
		_nearby_portal.activate(self)


func _physics_process(delta: float) -> void:
	if _portal_cooldown > 0.0:
		_portal_cooldown = max(0.0, _portal_cooldown - delta)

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
		visual_root.rotation.y = lerp_angle(visual_root.rotation.y, target_yaw, 12.0 * delta)
		_run_phase += delta * (13.0 if is_sprinting else 8.5)
		visual_root.position.y = abs(sin(_run_phase)) * 0.06
		visual_root.rotation.x = lerpf(visual_root.rotation.x, 0.08 if is_sprinting else 0.04, 10.0 * delta)
	else:
		velocity.x = lerpf(velocity.x, 0.0, 14.0 * delta)
		velocity.z = lerpf(velocity.z, 0.0, 14.0 * delta)
		visual_root.position.y = lerpf(visual_root.position.y, 0.0, 10.0 * delta)
		visual_root.rotation.x = lerpf(visual_root.rotation.x, 0.0, 10.0 * delta)

	move_and_slide()

	# Smooth camera follow
	var desired_pivot := global_position + Vector3(0.0, 1.55, 0.0)
	cam_pivot.global_position = cam_pivot.global_position.lerp(desired_pivot, 16.0 * delta)
	cam_pivot.rotation = Vector3(_pitch, _yaw, 0.0)
