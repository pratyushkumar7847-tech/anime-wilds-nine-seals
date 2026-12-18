extends CharacterBody3D
class_name PlayerController

signal sit_state_changed(is_sitting: bool)
signal stair_proximity_changed(near_stair: bool)
signal stair_climb_mode_changed(climbing: bool)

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
const CLOTH_SHADER_PATH := "res://shaders/hero_dynamic_cloth.gdshader"
const STAND_PIVOT_Y := 1.52
const SIT_PIVOT_Y := 1.24
const LOOPING_ANIMS := ["Idle", "Walk", "Run", "Sit", "Climb", "ClimbDown", "ClimbIdle"]
const STAIR_DETECT_RADIUS := 2.2
const STAIR_COLLISION_MASK := 8
const CLIMB_STRIDE_SPEED := 2.05
const CLIMB_DOWN_STRIDE_SPEED := 1.95

var touch_move_vec: Vector2 = Vector2.ZERO
var touch_sprint: bool = false
var is_sitting: bool = false
var _cam_touch_idx: int = -1
var _yaw: float = 0.0
var _pitch: float = -0.16
var _indoors: bool = false
var _last_safe_pos: Vector3 = Vector3(-24.0, 2.25, 0.0)
var _anim_player: AnimationPlayer = null
var _cloth_physics: Skeleton3D = null
var _current_anim: String = ""
var _visual_y_offset: float = 0.0
var _cam_y_smoothed: float = 2.20 + STAND_PIVOT_Y
var _was_on_floor: bool = true
var _climb_hold_timer: float = 0.0
var _prev_pos_y: float = 2.20

var _near_stair: bool = false
var _is_stair_climbing: bool = false
var _has_stepped_onto_stair_slope: bool = false
var _stair_align_timer: float = 0.0
var _stair_up_dir: Vector3 = Vector3.FORWARD
var _stair_cam_pitch_offset: float = 0.0
var _stair_pivot_y_offset: float = 0.0
var _stair_sphere: SphereShape3D = null
var _stair_probe_tick: int = 0


func _ready() -> void:
	floor_max_angle = deg_to_rad(54.0)
	floor_snap_length = 0.45
	floor_stop_on_slope = true
	floor_constant_speed = true
	_stair_sphere = SphereShape3D.new()
	_stair_sphere.radius = STAIR_DETECT_RADIUS
	_yaw = rotation.y
	rotation.y = 0.0
	visual_root.rotation.y = _yaw
	_prev_pos_y = global_position.y
	_cam_y_smoothed = global_position.y + STAND_PIVOT_Y
	cam_pivot.top_level = true
	cam_pivot.global_position = Vector3(global_position.x, _cam_y_smoothed, global_position.z)
	spring_arm.add_excluded_object(get_rid())
	spring_arm.margin = 0.32
	spring_arm.spring_length = 4.6
	_setup_character_visual()


func _setup_character_visual() -> void:
	var model_path := HERO_MODEL_PATH
	var node_name := "HeroSakura"
	var ripple_amp := 0.036
	var gs := get_node_or_null("/root/GameState")
	if gs != null:
		var hdata: Dictionary = gs.call("get_selected_hero_data")
		model_path = str(hdata.get("model_path", HERO_MODEL_PATH))
		node_name = str(hdata.get("node_name", "HeroSakura"))
		ripple_amp = float(hdata.get("ripple_amp", 0.036))

	var needs_spawn := (visual_root.get_child_count() == 0)
	if not needs_spawn and visual_root.get_child(0).name != node_name:
		for ch in visual_root.get_children():
			visual_root.remove_child(ch)
			ch.queue_free()
		needs_spawn = true

	if needs_spawn:
		var packed := load(model_path) as PackedScene
		if packed:
			var inst := packed.instantiate()
			inst.name = node_name
			visual_root.add_child(inst)

	var cloth_sh := load(CLOTH_SHADER_PATH) as Shader
	_cloth_physics = HeroClothPhysics.attach_to_hero(visual_root, visual_root, cloth_sh, ripple_amp)
	if _cloth_physics and _cloth_physics.has_method("set_stair_climbing"):
		_cloth_physics.call("set_stair_climbing", _is_stair_climbing)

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
			_current_anim = ""
			_play_anim("Idle", 0.0)


func get_animation_player() -> AnimationPlayer:
	return _anim_player


func get_cloth_physics() -> Skeleton3D:
	return _cloth_physics


func is_near_stair() -> bool:
	return _near_stair


func is_stair_climbing() -> bool:
	return _is_stair_climbing


func get_visual_y_offset() -> float:
	return _visual_y_offset


func get_cam_y_smoothed() -> float:
	return _cam_y_smoothed


func _play_anim(anim_name: String, blend: float = -1.0, force_restart: bool = false, speed_scale: float = 1.0) -> void:
	if _anim_player == null or not _anim_player.has_animation(anim_name):
		return
	var fade := anim_crossfade if blend < 0.0 else blend
	if force_restart or _current_anim != anim_name:
		_current_anim = anim_name
		_anim_player.play(anim_name, fade)
		if force_restart:
			_anim_player.seek(0.0, true)
	# Snap stride playback directly to root speed (no sluggish lerp lag / foot sliding)
	_anim_player.speed_scale = clampf(speed_scale, 0.55, 1.45)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		if event.pressed and _cam_touch_idx == -1 and event.position.x > get_viewport().get_visible_rect().size.x * 0.38:
			_cam_touch_idx = event.index
		elif not event.pressed and event.index == _cam_touch_idx:
			_cam_touch_idx = -1
	elif event is InputEventScreenDrag and event.index == _cam_touch_idx:
		_yaw -= event.relative.x * cam_sensitivity
		_pitch = clamp(_pitch - event.relative.y * cam_sensitivity, -0.36 if _indoors else -0.85, 0.28 if _indoors else 0.35)
	elif event is InputEventMouseMotion and Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT):
		_yaw -= event.relative.x * cam_sensitivity
		_pitch = clamp(_pitch - event.relative.y * cam_sensitivity, -0.36 if _indoors else -0.85, 0.28 if _indoors else 0.35)
	elif event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_C:
		toggle_sit()


func trigger_jump() -> void:
	if _is_stair_climbing:
		set_stair_climb(false)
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
	if active and _is_stair_climbing:
		set_stair_climb(false)
	is_sitting = active
	if is_sitting:
		velocity.x = 0.0
		velocity.z = 0.0
	sit_state_changed.emit(is_sitting)


func toggle_stair_climb() -> void:
	set_stair_climb(not _is_stair_climbing)


func set_stair_climb(active: bool, override_up_dir: Vector3 = Vector3.ZERO) -> void:
	if active and not _near_stair and override_up_dir.length_squared() < 0.01:
		return
	if override_up_dir.length_squared() >= 0.01:
		_stair_up_dir = Vector3(override_up_dir.x, 0.0, override_up_dir.z).normalized()
	if _is_stair_climbing == active:
		return
	if active and is_sitting:
		set_sitting(false)
	_is_stair_climbing = active
	if _is_stair_climbing:
		_stair_align_timer = 0.15
		var on_slope_now := is_on_floor() and get_floor_normal().y <= 0.96
		_has_stepped_onto_stair_slope = on_slope_now
		velocity = Vector3.ZERO
	else:
		_has_stepped_onto_stair_slope = false
	if _cloth_physics and _cloth_physics.has_method("set_stair_climbing"):
		_cloth_physics.call("set_stair_climbing", _is_stair_climbing)
	stair_climb_mode_changed.emit(_is_stair_climbing)


func _probe_stair_ramp(at_pos: Vector3) -> Dictionary:
	var space := get_world_3d().direct_space_state
	if space == null:
		return {}
	var rq := PhysicsRayQueryParameters3D.create(
		at_pos + Vector3(0.0, 1.2, 0.0),
		at_pos + Vector3(0.0, -1.5, 0.0),
		STAIR_COLLISION_MASK
	)
	rq.exclude = [get_rid()]
	var rh := space.intersect_ray(rq)
	if rh.is_empty():
		return {}
	var rn: Vector3 = rh.normal
	if rn.y <= 0.972 and rn.y >= 0.50:
		return rh
	return {}


func _update_stair_proximity() -> void:
	var found := false
	var best_up := _stair_up_dir

	# 1. Directly standing on a walkable stair slope
	if is_on_floor():
		var fn := get_floor_normal()
		if fn.y <= 0.972 and fn.y >= 0.50:
			var horiz := Vector3(-fn.x, 0.0, -fn.z)
			if horiz.length_squared() > 0.0005:
				found = true
				best_up = horiz.normalized()

	# 2. Within 2.2m sphere of any stair RampCol collider
	if not found and _stair_sphere != null:
		var space := get_world_3d().direct_space_state
		if space != null:
			var sq := PhysicsShapeQueryParameters3D.new()
			sq.shape = _stair_sphere
			sq.transform = Transform3D(Basis.IDENTITY, global_position + Vector3(0.0, 0.85, 0.0))
			sq.collision_mask = STAIR_COLLISION_MASK
			sq.exclude = [get_rid()]
			var hits := space.intersect_shape(sq, 6)
			if not hits.is_empty():
				var best_d2 := INF
				for r_dist in [0.70, 1.45, 2.15]:
					for i_ang in 8:
						var ang := float(i_ang) * (TAU / 8.0)
						var offset := Vector3(cos(ang) * r_dist, 0.0, sin(ang) * r_dist)
						var ray_from := global_position + offset + Vector3(0.0, 2.4, 0.0)
						var ray_to := global_position + offset + Vector3(0.0, -2.4, 0.0)
						var rq := PhysicsRayQueryParameters3D.create(ray_from, ray_to, STAIR_COLLISION_MASK)
						rq.exclude = [get_rid()]
						var rh := space.intersect_ray(rq)
						if not rh.is_empty():
							var rn: Vector3 = rh.normal
							if rn.y <= 0.972 and rn.y >= 0.50:
								var d2 := global_position.distance_squared_to(rh.position)
								if d2 < best_d2:
									best_d2 = d2
									var uh := Vector3(-rn.x, 0.0, -rn.z)
									if uh.length_squared() > 0.0005:
										best_up = uh.normalized()
										found = true

	if found:
		_stair_up_dir = best_up
	if _near_stair != found:
		_near_stair = found
		stair_proximity_changed.emit(_near_stair)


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
		_cam_y_smoothed = global_position.y + piv_y
		cam_pivot.global_position = Vector3(global_position.x, _cam_y_smoothed, global_position.z)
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

	# Raycast straight down ahead of the capsule (radius 0.40m) to find exact step surface
	var space := get_world_3d().direct_space_state
	if space == null:
		return
	var best_rise := 0.0
	for probe_fwd: float in [0.32, 0.46, maxf(step_dist + 0.44, 0.56)]:
		var probe_origin: Vector3 = global_position + up_motion + move_dir * probe_fwd + Vector3(0.0, 0.08, 0.0)
		var probe_end: Vector3 = probe_origin - Vector3(0.0, max_step_height + 0.12, 0.0)
		var query := PhysicsRayQueryParameters3D.create(probe_origin, probe_end)
		query.exclude = [get_rid()]
		var hit := space.intersect_ray(query)
		if hit.is_empty():
			continue
		var hit_normal: Vector3 = hit.normal
		if hit_normal.angle_to(Vector3.UP) > floor_max_angle:
			continue
		var step_rise: float = float(hit.position.y) - global_position.y
		if step_rise > 0.015 and step_rise <= max_step_height + 0.02 and step_rise > best_rise:
			best_rise = step_rise
	if best_rise <= 0.015:
		return

	global_position.y += best_rise
	_visual_y_offset = clampf(_visual_y_offset - best_rise, -max_step_height, max_step_height)
	_climb_hold_timer = 0.30


func _apply_visual_glide(delta: float) -> void:
	_visual_y_offset = lerpf(_visual_y_offset, 0.0, 1.0 - exp(-10.0 * delta))
	visual_root.position.y = _visual_y_offset
	visual_root.rotation.x = 0.0
	visual_root.rotation.z = 0.0
	visual_root.scale = Vector3.ONE


func set_indoors(flag: bool) -> void:
	_indoors = flag


func _update_camera_follow(delta: float, target_pivot_y: float) -> void:
	var target_y := global_position.y + target_pivot_y
	_cam_y_smoothed = lerpf(_cam_y_smoothed, target_y, 1.0 - exp(-6.0 * delta))
	var horiz_t := 1.0 - exp(-18.0 * delta)
	var cam_x := lerpf(cam_pivot.global_position.x, global_position.x, horiz_t)
	var cam_z := lerpf(cam_pivot.global_position.z, global_position.z, horiz_t)
	cam_pivot.global_position = Vector3(cam_x, _cam_y_smoothed, cam_z)
	var min_p := -0.36 if _indoors else -0.85
	var max_p := 0.28 if _indoors else 0.42
	_pitch = clampf(_pitch, min_p, max_p)
	cam_pivot.rotation = Vector3(clampf(_pitch + _stair_cam_pitch_offset, min_p, max_p), _yaw, 0.0)
	if spring_arm != null:
		var target_arm := 2.65 if _indoors else 4.60
		spring_arm.spring_length = lerpf(spring_arm.spring_length, target_arm, 1.0 - exp(-7.0 * delta))


func _physics_process(delta: float) -> void:
	if is_on_floor() and global_position.y > 0.2:
		_last_safe_pos = global_position

	# Void fall safety net (recovers to last solid floor if ever out-of-bounds)
	if global_position.y < -10.0:
		velocity = Vector3.ZERO
		global_position = _last_safe_pos + Vector3(0.0, 0.6, 0.0)
		_visual_y_offset = 0.0
		_cam_y_smoothed = global_position.y + STAND_PIVOT_Y
		set_sitting(false)
		if _is_stair_climbing:
			set_stair_climb(false)

	_stair_probe_tick += 1
	if _stair_probe_tick % 2 == 0 or _is_stair_climbing:
		_update_stair_proximity()

	if Input.is_action_just_pressed("jump"):
		trigger_jump()

	var kb_dir := Vector2(
		Input.get_action_strength("move_right") - Input.get_action_strength("move_left"),
		Input.get_action_strength("move_back") - Input.get_action_strength("move_forward")
	)
	var input_vec := touch_move_vec if touch_move_vec.length() > 0.08 else kb_dir
	if input_vec.length() > 1.0:
		input_vec = input_vec.normalized()

	if _is_stair_climbing:
		_process_stair_climb_mode(delta, input_vec)
		return

	if not is_on_floor():
		velocity.y -= gravity * delta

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

	var pre_slide_y := global_position.y
	var pre_horiz_speed := Vector2(velocity.x, velocity.z).length()
	move_and_slide()
	var slide_dy := global_position.y - pre_slide_y
	if is_on_floor() and _was_on_floor and velocity.y <= 0.5:
		if absf(slide_dy) > 0.015 and (get_floor_normal().y > 0.975 or absf(slide_dy) > pre_horiz_speed * delta * 1.15 + 0.02):
			_visual_y_offset = clampf(_visual_y_offset - slide_dy, -max_step_height, max_step_height)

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

	# Smoothly decay stair step-up visual offset & cinematic stair camera offsets
	_stair_cam_pitch_offset = lerpf(_stair_cam_pitch_offset, 0.0, minf(1.0, 6.0 * delta))
	_stair_pivot_y_offset = lerpf(_stair_pivot_y_offset, 0.0, minf(1.0, 6.0 * delta))
	_apply_visual_glide(delta)

	# Drive 0.15s crossfaded skeletal animations with STRICT root-speed <-> stride-speed sync (zero foot slip)
	if not is_on_floor():
		_play_anim("Jump", -1.0, false, 1.0)
	elif is_sitting:
		_play_anim("Sit", -1.0, false, 1.0)
	elif _climb_hold_timer > 0.0 and horiz_speed > 0.35:
		_play_anim("Climb", -1.0, false, horiz_speed / CLIMB_STRIDE_SPEED)
	elif horiz_speed > walk_speed * 1.28:
		_play_anim("Run", -1.0, false, horiz_speed / sprint_speed)
	elif horiz_speed > 0.35:
		_play_anim("Walk", -1.0, false, horiz_speed / walk_speed)
	else:
		_play_anim("Idle", -1.0, false, 1.0)

	var target_pivot_y := (SIT_PIVOT_Y if is_sitting else STAND_PIVOT_Y) + _stair_pivot_y_offset
	_update_camera_follow(delta, target_pivot_y)


func _process_stair_climb_mode(delta: float, input_vec: Vector2) -> void:
	_stair_align_timer = maxf(0.0, _stair_align_timer - delta)
	var forward_input := -input_vec.y  # screen up / W -> positive forward ascent

	if is_on_floor():
		var fn := get_floor_normal()
		if fn.y <= 0.96:
			_has_stepped_onto_stair_slope = true
		elif _has_stepped_onto_stair_slope and fn.y > 0.96 and _stair_align_timer <= 0.0:
			# Confirm we are truly on a flat landing (not a stepped stone tread above RampCol)
			var still_on_stair := not _probe_stair_ramp(global_position).is_empty()
			if not still_on_stair:
				set_stair_climb(false)
				return
	if not _has_stepped_onto_stair_slope and not _near_stair and _stair_align_timer <= 0.0:
		set_stair_climb(false)
		return

	var ramp_hit := _probe_stair_ramp(global_position)
	var has_ramp := not ramp_hit.is_empty()
	var ramp_normal := (ramp_hit.normal as Vector3) if has_ramp else Vector3.UP
	var up_yaw := atan2(-_stair_up_dir.x, -_stair_up_dir.z)
	var align_rate := 24.0 if _stair_align_timer > 0.0 else 12.0

	if forward_input > 0.15:
		var tilt_t := clampf((forward_input - 0.15) / 0.85, 0.0, 1.0)
		var climb_spd := lerpf(1.6, 2.5, tilt_t)
		if has_ramp:
			var slope_up := (_stair_up_dir - ramp_normal * _stair_up_dir.dot(ramp_normal)).normalized()
			var target_vel := slope_up * climb_spd
			velocity.x = lerpf(velocity.x, target_vel.x, minf(1.0, 20.0 * delta))
			velocity.z = lerpf(velocity.z, target_vel.z, minf(1.0, 20.0 * delta))
			velocity.y = target_vel.y
		else:
			velocity.x = lerpf(velocity.x, _stair_up_dir.x * climb_spd, minf(1.0, 20.0 * delta))
			velocity.z = lerpf(velocity.z, _stair_up_dir.z * climb_spd, minf(1.0, 20.0 * delta))
			velocity.y = -gravity * 0.35 * delta if not is_on_floor() else 0.0
			_try_step_up(_stair_up_dir, climb_spd, delta)

		visual_root.rotation.y = lerp_angle(visual_root.rotation.y, up_yaw - rotation.y, minf(1.0, align_rate * delta))
		var pre_y := global_position.y
		var expected_dy := velocity.y * delta
		move_and_slide()
		var snap_err := (global_position.y - pre_y) - expected_dy
		if is_on_floor() and absf(snap_err) > 0.015:
			_visual_y_offset = clampf(_visual_y_offset - snap_err, -max_step_height, max_step_height)

		# Strict RampCol root-speed <-> stride playback sync using realized horizontal slope velocity
		_play_anim("Climb", -1.0, false, clampf(climb_spd / CLIMB_STRIDE_SPEED, 0.80, 1.30))
		# Keep the camera calm & level on stairs (no sluggish pitch wobble / crawl tilt)
		_stair_cam_pitch_offset = 0.0
		_stair_pivot_y_offset = lerpf(_stair_pivot_y_offset, -0.04, minf(1.0, 6.0 * delta))
	elif forward_input < -0.15:
		var tilt_d := clampf((-forward_input - 0.15) / 0.85, 0.0, 1.0)
		var desc_spd := lerpf(1.5, 2.3, tilt_d)
		var down_dir := -_stair_up_dir
		var down_yaw := atan2(-down_dir.x, -down_dir.z)
		if has_ramp:
			var slope_down := (down_dir - ramp_normal * down_dir.dot(ramp_normal)).normalized()
			var target_vel_d := slope_down * desc_spd
			velocity.x = lerpf(velocity.x, target_vel_d.x, minf(1.0, 20.0 * delta))
			velocity.z = lerpf(velocity.z, target_vel_d.z, minf(1.0, 20.0 * delta))
			velocity.y = target_vel_d.y
		else:
			velocity.x = lerpf(velocity.x, down_dir.x * desc_spd, minf(1.0, 20.0 * delta))
			velocity.z = lerpf(velocity.z, down_dir.z * desc_spd, minf(1.0, 20.0 * delta))
			velocity.y = -gravity * 0.50 * delta if not is_on_floor() else -0.30

		visual_root.rotation.y = lerp_angle(visual_root.rotation.y, down_yaw - rotation.y, minf(1.0, align_rate * delta))
		var pre_y_d := global_position.y
		var expected_dy_d := velocity.y * delta
		move_and_slide()
		var snap_err_d := (global_position.y - pre_y_d) - expected_dy_d
		if is_on_floor() and absf(snap_err_d) > 0.015:
			_visual_y_offset = clampf(_visual_y_offset - snap_err_d, -max_step_height, max_step_height)

		_play_anim("ClimbDown", -1.0, false, clampf(desc_spd / CLIMB_DOWN_STRIDE_SPEED, 0.80, 1.28))
		_stair_cam_pitch_offset = 0.0
		_stair_pivot_y_offset = lerpf(_stair_pivot_y_offset, 0.0, minf(1.0, 6.0 * delta))
	else:
		# Neutral joystick: ZERO downhill slip (gravity paused on stair), poised ClimbIdle
		velocity = Vector3.ZERO
		visual_root.rotation.y = lerp_angle(visual_root.rotation.y, up_yaw - rotation.y, minf(1.0, align_rate * delta))
		if not is_on_floor():
			velocity = Vector3(0.0, -4.0, 0.0)
			move_and_slide()
			velocity = Vector3.ZERO
		_play_anim("ClimbIdle", -1.0, false, 1.0)
		_stair_cam_pitch_offset = 0.0
		_stair_pivot_y_offset = lerpf(_stair_pivot_y_offset, -0.02, minf(1.0, 6.0 * delta))

	_was_on_floor = is_on_floor()
	_prev_pos_y = global_position.y
	_apply_visual_glide(delta)
	_update_camera_follow(delta, STAND_PIVOT_Y + _stair_pivot_y_offset)
