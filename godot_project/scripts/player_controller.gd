extends CharacterBody3D
class_name PlayerController

signal sit_state_changed(is_sitting: bool)

@export var walk_speed: float = 4.0
@export var sprint_speed: float = 7.6
@export var jump_velocity: float = 8.4
@export var gravity: float = 22.0
@export var max_step_height: float = 0.45
@export var anim_crossfade: float = 0.15
@export var cam_sensitivity: float = 0.0055

@onready var cam_pivot: Node3D = $CameraPivot
@onready var spring_arm: SpringArm3D = $CameraPivot/SpringArm3D
@onready var visual_root: Node3D = $VisualRoot

const HERO_MODEL_PATH := "res://assets/characters/hero_sakura_player.glb"
const STAND_PIVOT_Y := 1.82
const SIT_PIVOT_Y := 1.24
const LOOPING_ANIMS := ["Idle", "Walk", "Run", "Sit", "Climb"]

var touch_move_vec: Vector2 = Vector2.ZERO
var touch_sprint: bool = false
var is_sitting: bool = false
var _cam_touch_idx: int = -1
var _yaw: float = 0.0
var _pitch: float = -0.32
var _last_safe_pos: Vector3 = Vector3(-24.0, 2.25, 0.0)
var _anim_player: AnimationPlayer = null
var _current_anim: String = ""
var _step_visual_offset: float = 0.0
var _was_on_floor: bool = true
var _climb_hold_timer: float = 0.0
var _prev_pos_y: float = 2.20


func _ready() -> void:
	floor_max_angle = deg_to_rad(52.0)
	floor_snap_length = 0.40
	floor_stop_on_slope = true
	floor_constant_speed = true
	_yaw = rotation.y
	rotation.y = 0.0
	visual_root.rotation.y = _yaw
	_prev_pos_y = global_position.y
	cam_pivot.top_level = true
	cam_pivot.global_position = global_position + Vector3(0.0, STAND_PIVOT_Y, 0.0)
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

	var anim_nodes := visual_root.find_children("*", "AnimationPlayer", true, false)
	if not anim_nodes.is_empty():
		_anim_player = anim_nodes[0] as AnimationPlayer
		if _anim_player:
			for aname in LOOPING_ANIMS:
				if _anim_player.has_animation(aname):
					var anim := _anim_player.get_animation(aname)
					if anim:
						anim.loop_mode = Animation.LOOP_LINEAR
			if _anim_player.has_animation("Jump"):
				var janim := _anim_player.get_animation("Jump")
				if janim:
					janim.loop_mode = Animation.LOOP_NONE
			_play_anim("Idle", 0.0)


func get_animation_player() -> AnimationPlayer:
	return _anim_player


func _play_anim(anim_name: String, blend: float = -1.0, force_restart: bool = false, speed_scale: float = 1.0) -> void:
	if _anim_player == null or not _anim_player.has_animation(anim_name):
		return
	var fade := anim_crossfade if blend < 0.0 else blend
	if force_restart or _current_anim != anim_name:
		_current_anim = anim_name
		_anim_player.play(anim_name, fade)
		if force_restart:
			_anim_player.seek(0.0, true)
	_anim_player.speed_scale = lerpf(_anim_player.speed_scale, speed_scale, 0.25) if not force_restart else speed_scale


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
	elif event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_C:
		toggle_sit()


func trigger_jump() -> void:
	if is_sitting:
		set_sitting(false)
	if is_on_floor():
		velocity.y = jump_velocity
		_play_anim("Jump", anim_crossfade, true)


func toggle_sit() -> void:
	set_sitting(not is_sitting)


func set_sitting(active: bool) -> void:
	if active and not is_on_floor():
		return
	if is_sitting == active:
		return
	is_sitting = active
	if is_sitting:
		velocity.x = 0.0
		velocity.z = 0.0
	sit_state_changed.emit(is_sitting)


func set_touch_move(vec: Vector2) -> void:
	touch_move_vec = vec


func set_sprint(active: bool) -> void:
	touch_sprint = active


func set_facing_yaw(yaw_rad: float) -> void:
	_yaw = yaw_rad
	if visual_root:
		visual_root.rotation.y = yaw_rad - rotation.y
	if cam_pivot:
		var piv_y := SIT_PIVOT_Y if is_sitting else STAND_PIVOT_Y
		cam_pivot.global_position = global_position + Vector3(0.0, piv_y, 0.0)
		cam_pivot.rotation = Vector3(_pitch, _yaw, 0.0)


func _try_step_up(move_dir: Vector3, horiz_speed: float, delta: float) -> void:
	if not _was_on_floor or velocity.y > 0.5 or horiz_speed < 0.25:
		return
	var step_dist := maxf(horiz_speed * delta, 0.14)
	var fwd_motion := move_dir * step_dist
	if not test_move(global_transform, fwd_motion):
		return

	# Check headroom at +max_step_height and whether forward motion clears the lip
	var up_motion := Vector3(0.0, max_step_height, 0.0)
	if test_move(global_transform, up_motion):
		return
	var raised_xform := global_transform.translated(up_motion)
	if test_move(raised_xform, fwd_motion):
		return

	# Raycast straight down from ahead of the raised position to find exact step surface
	var space := get_world_3d().direct_space_state
	if space == null:
		return
	var probe_origin := global_position + up_motion + move_dir * maxf(step_dist, 0.26) + Vector3(0.0, 0.08, 0.0)
	var probe_end := probe_origin - Vector3(0.0, max_step_height + 0.12, 0.0)
	var query := PhysicsRayQueryParameters3D.create(probe_origin, probe_end)
	query.exclude = [get_rid()]
	var hit := space.intersect_ray(query)
	if hit.is_empty():
		return

	var hit_normal: Vector3 = hit.normal
	if hit_normal.angle_to(Vector3.UP) > floor_max_angle:
		return
	var step_rise: float = float(hit.position.y) - global_position.y
	if step_rise <= 0.015 or step_rise > max_step_height + 0.02:
		return

	global_position.y += step_rise
	_step_visual_offset = clampf(_step_visual_offset - step_rise, -max_step_height, 0.0)
	_climb_hold_timer = 0.30


func _physics_process(delta: float) -> void:
	if is_on_floor() and global_position.y > 0.2:
		_last_safe_pos = global_position

	# Void fall safety net (recovers to last solid floor if ever out-of-bounds)
	if global_position.y < -10.0:
		velocity = Vector3.ZERO
		global_position = _last_safe_pos + Vector3(0.0, 0.6, 0.0)
		set_sitting(false)

	if not is_on_floor():
		velocity.y -= gravity * delta

	if Input.is_action_just_pressed("jump"):
		trigger_jump()

	var kb_dir := Vector2(
		Input.get_action_strength("move_right") - Input.get_action_strength("move_left"),
		Input.get_action_strength("move_back") - Input.get_action_strength("move_forward")
	)
	var input_vec := touch_move_vec if touch_move_vec.length() > 0.08 else kb_dir
	if input_vec.length() > 1.0:
		input_vec = input_vec.normalized()

	if is_sitting and input_vec.length() > 0.12:
		set_sitting(false)

	var cam_basis := Basis(Vector3.UP, _yaw)
	var move_dir := cam_basis * Vector3(input_vec.x, 0.0, input_vec.y)
	move_dir.y = 0.0
	if move_dir.length() > 0.001:
		move_dir = move_dir.normalized()

	var is_sprinting := touch_sprint or Input.is_action_pressed("sprint")
	var target_speed := sprint_speed if is_sprinting else walk_speed

	if not is_sitting and move_dir.length() > 0.01:
		velocity.x = lerpf(velocity.x, move_dir.x * target_speed, 14.0 * delta)
		velocity.z = lerpf(velocity.z, move_dir.z * target_speed, 14.0 * delta)
		var target_yaw := atan2(-move_dir.x, -move_dir.z)
		visual_root.rotation.y = lerp_angle(visual_root.rotation.y, target_yaw - rotation.y, 12.0 * delta)
		_try_step_up(move_dir, Vector2(velocity.x, velocity.z).length(), delta)
	else:
		velocity.x = lerpf(velocity.x, 0.0, 16.0 * delta)
		velocity.z = lerpf(velocity.z, 0.0, 16.0 * delta)

	move_and_slide()
	_was_on_floor = is_on_floor()

	var dy_rate := (global_position.y - _prev_pos_y) / maxf(delta, 0.001)
	_prev_pos_y = global_position.y
	var horiz_speed := Vector2(velocity.x, velocity.z).length()

	if is_on_floor() and not is_sitting and horiz_speed > 0.45:
		var floor_ny := get_floor_normal().y
		if floor_ny < 0.965 and dy_rate > 0.22:
			_climb_hold_timer = 0.28
		elif floor_ny >= 0.985 and dy_rate <= 0.10:
			_climb_hold_timer = maxf(0.0, _climb_hold_timer - delta * 1.4)
		else:
			_climb_hold_timer = maxf(0.0, _climb_hold_timer - delta)
	else:
		_climb_hold_timer = maxf(0.0, _climb_hold_timer - delta * 2.0)

	# Smoothly decay stair step-up visual offset so character & camera glide smoothly
	_step_visual_offset = lerpf(_step_visual_offset, 0.0, minf(1.0, 18.0 * delta))
	visual_root.position.y = _step_visual_offset
	visual_root.rotation.x = 0.0
	visual_root.rotation.z = 0.0
	visual_root.scale = Vector3.ONE

	# Drive 0.15s crossfaded skeletal animations with natural speed-synced playback
	if not is_on_floor():
		_play_anim("Jump", -1.0, false, 1.0)
	elif is_sitting:
		_play_anim("Sit", -1.0, false, 1.0)
	elif _climb_hold_timer > 0.0 and horiz_speed > 0.35:
		var climb_rate := clampf(horiz_speed / walk_speed, 0.85, 1.35)
		_play_anim("Climb", -1.0, false, climb_rate)
	elif horiz_speed > walk_speed * 1.28:
		var run_rate := clampf(horiz_speed / sprint_speed, 0.78, 1.22)
		_play_anim("Run", -1.0, false, run_rate)
	elif horiz_speed > 0.35:
		var walk_rate := clampf(horiz_speed / walk_speed, 0.72, 1.25)
		_play_anim("Walk", -1.0, false, walk_rate)
	else:
		_play_anim("Idle", -1.0, false, 1.0)

	# Smooth camera follow (with subtle lower offset when sitting)
	var target_pivot_y := SIT_PIVOT_Y if is_sitting else STAND_PIVOT_Y
	var desired_pivot := global_position + Vector3(0.0, target_pivot_y + _step_visual_offset * 0.5, 0.0)
	cam_pivot.global_position = cam_pivot.global_position.lerp(desired_pivot, 16.0 * delta)
	cam_pivot.rotation = Vector3(_pitch, _yaw, 0.0)
