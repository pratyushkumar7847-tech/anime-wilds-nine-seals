extends Skeleton3D
class_name HeroClothPhysics

const CHAIN_SPECS := [
	# Back Hair (3 chains x 3 bones -> parented to head; clamped <= 3.5 deg with unified shared phase 0.0)
	{
		"name": "HairBack_L",
		"bones": ["HairBack_L_1", "HairBack_L_2", "HairBack_L_3"],
		"kind": "hair_back",
		"stiffness": 28.0,
		"damping": 0.86,
		"drag": 0.35,
		"gravity_w": 0.34,
		"wind_w": 0.24,
		"max_deg": 3.5,
		"phase": 0.0,
	},
	{
		"name": "HairBack_C",
		"bones": ["HairBack_C_1", "HairBack_C_2", "HairBack_C_3"],
		"kind": "hair_back",
		"stiffness": 28.0,
		"damping": 0.86,
		"drag": 0.35,
		"gravity_w": 0.34,
		"wind_w": 0.24,
		"max_deg": 3.5,
		"phase": 0.0,
	},
	{
		"name": "HairBack_R",
		"bones": ["HairBack_R_1", "HairBack_R_2", "HairBack_R_3"],
		"kind": "hair_back",
		"stiffness": 28.0,
		"damping": 0.86,
		"drag": 0.35,
		"gravity_w": 0.34,
		"wind_w": 0.24,
		"max_deg": 3.5,
		"phase": 0.0,
	},
	# Side Hair Locks (2 chains x 2 bones -> parented to head; clamped <= 3.0 deg, shared phase 0.0)
	{
		"name": "HairSide_L",
		"bones": ["HairSide_L_1", "HairSide_L_2"],
		"kind": "hair_side",
		"stiffness": 30.0,
		"damping": 0.86,
		"drag": 0.30,
		"gravity_w": 0.20,
		"wind_w": 0.30,
		"max_deg": 3.0,
		"phase": 0.0,
	},
	{
		"name": "HairSide_R",
		"bones": ["HairSide_R_1", "HairSide_R_2"],
		"kind": "hair_side",
		"stiffness": 30.0,
		"damping": 0.86,
		"drag": 0.30,
		"gravity_w": 0.20,
		"wind_w": 0.30,
		"max_deg": 3.0,
		"phase": 0.0,
	},
	# Hanging Kimono Sleeves (2 chains x 2 bones -> parented to forearm.L / forearm.R; clamped <= 3.0 deg)
	{
		"name": "Sleeve_L",
		"bones": ["Sleeve_L_1", "Sleeve_L_2"],
		"kind": "sleeve",
		"stiffness": 28.0,
		"damping": 0.86,
		"drag": 0.32,
		"gravity_w": 0.30,
		"wind_w": 0.32,
		"max_deg": 3.0,
		"phase": 0.0,
	},
	{
		"name": "Sleeve_R",
		"bones": ["Sleeve_R_1", "Sleeve_R_2"],
		"kind": "sleeve",
		"stiffness": 28.0,
		"damping": 0.86,
		"drag": 0.32,
		"gravity_w": 0.30,
		"wind_w": 0.32,
		"max_deg": 3.0,
		"phase": 0.0,
	},
	# Skirt / Coat-Tails / Ribbons (4 chains x 3 bones -> parented to hips; clamped <= 3.5 deg, shared phase)
	{
		"name": "SkirtFront",
		"bones": ["SkirtFront_1", "SkirtFront_2", "SkirtFront_3"],
		"kind": "skirt_front",
		"stiffness": 28.0,
		"damping": 0.86,
		"drag": 0.32,
		"gravity_w": 0.25,
		"wind_w": 0.32,
		"max_deg": 3.5,
		"phase": 0.0,
	},
	{
		"name": "SkirtBack",
		"bones": ["SkirtBack_1", "SkirtBack_2", "SkirtBack_3"],
		"kind": "skirt_back",
		"stiffness": 28.0,
		"damping": 0.86,
		"drag": 0.35,
		"gravity_w": 0.34,
		"wind_w": 0.24,
		"max_deg": 3.5,
		"phase": 0.0,
	},
	{
		"name": "SkirtLeft",
		"bones": ["SkirtLeft_1", "SkirtLeft_2", "SkirtLeft_3"],
		"kind": "skirt_left",
		"stiffness": 28.0,
		"damping": 0.86,
		"drag": 0.32,
		"gravity_w": 0.25,
		"wind_w": 0.32,
		"max_deg": 3.5,
		"phase": 0.0,
	},
	{
		"name": "SkirtRight",
		"bones": ["SkirtRight_1", "SkirtRight_2", "SkirtRight_3"],
		"kind": "skirt_right",
		"stiffness": 28.0,
		"damping": 0.86,
		"drag": 0.32,
		"gravity_w": 0.25,
		"wind_w": 0.32,
		"max_deg": 3.5,
		"phase": 0.0,
	},
]

var _chains: Array[Dictionary] = []
var _shader_mats: Array[ShaderMaterial] = []
var _track_node: Node3D = null
var _initialized: bool = false

var _hips_idx: int = -1
var _spine_idx: int = -1
var _chest_idx: int = -1
var _thigh_l_idx: int = -1
var _thigh_r_idx: int = -1
var _shin_l_idx: int = -1
var _shin_r_idx: int = -1

var _time: float = 0.0
var _prev_root_pos: Vector3 = Vector3.ZERO
var _smooth_vel: Vector3 = Vector3.ZERO
var _prev_smooth_vel: Vector3 = Vector3.ZERO
var _prev_vy: float = 0.0
var _prev_yaw: float = 0.0
var _smooth_yaw_vel: float = 0.0
var _landing_impulse: float = 0.0
var _prev_hips_y: float = 0.0
var _step_bounce: float = 0.0
var _is_stair_climbing: bool = false


func set_stair_climbing(climbing: bool) -> void:
	_is_stair_climbing = climbing


func _ready() -> void:
	if not _initialized:
		initialize_cloth_physics(_track_node, _shader_mats)


func initialize_cloth_physics(track_node: Node3D = null, mats: Array = []) -> void:
	_track_node = track_node if track_node != null else (get_parent() as Node3D)
	_shader_mats.clear()
	for m in mats:
		if m is ShaderMaterial:
			_shader_mats.append(m)

	_hips_idx = find_bone("hips")
	_spine_idx = find_bone("spine")
	_chest_idx = find_bone("chest")
	_thigh_l_idx = find_bone("thigh.L")
	_thigh_r_idx = find_bone("thigh.R")
	_shin_l_idx = find_bone("shin.L")
	_shin_r_idx = find_bone("shin.R")

	_chains.clear()
	var skel_world := global_transform
	for spec in CHAIN_SPECS:
		var bone_names: Array = spec["bones"]
		var indices: Array[int] = []
		var valid := true
		for bn in bone_names:
			var bidx := find_bone(str(bn))
			if bidx < 0:
				valid = false
				break
			indices.append(bidx)
		if not valid or indices.is_empty():
			continue

		var parent_idx := get_bone_parent(indices[0])
		if parent_idx < 0:
			continue

		var n := indices.size()
		var rest_locals: Array[Transform3D] = []
		var rest_quats: Array[Quaternion] = []
		var local_axes: Array[Vector3] = []
		var seg_lens: Array[float] = []
		var particles: Array[Vector3] = []
		var prev_particles: Array[Vector3] = []

		for k in range(n):
			var b_idx := indices[k]
			var r_loc := get_bone_rest(b_idx)
			rest_locals.append(r_loc)
			rest_quats.append(r_loc.basis.get_rotation_quaternion().normalized())

			var g_cur := get_bone_global_rest(b_idx)
			var seg_len := 0.18
			var l_axis := Vector3.UP
			if k < n - 1:
				var g_next := get_bone_global_rest(indices[k + 1])
				var delta_rest := g_next.origin - g_cur.origin
				seg_len = maxf(0.06, delta_rest.length())
				if delta_rest.length_squared() > 1e-6:
					l_axis = (g_cur.basis.inverse() * delta_rest).normalized()
			else:
				seg_len = seg_lens[k - 1] if k > 0 else 0.18
				l_axis = local_axes[k - 1] if k > 0 else Vector3.UP
			local_axes.append(l_axis)
			seg_lens.append(seg_len)

		# Initial world particle positions from current skeleton pose
		var p_world := skel_world * get_bone_global_pose(parent_idx)
		var cur_xform := p_world * rest_locals[0]
		particles.append(cur_xform.origin)
		prev_particles.append(cur_xform.origin)
		for k in range(n):
			if k > 0:
				cur_xform = cur_xform * rest_locals[k]
			var tip_w := cur_xform * (local_axes[k] * seg_lens[k])
			particles.append(tip_w)
			prev_particles.append(tip_w)

		_chains.append({
			"name": spec["name"],
			"kind": spec["kind"],
			"indices": indices,
			"parent_idx": parent_idx,
			"rest_locals": rest_locals,
			"rest_quats": rest_quats,
			"local_axes": local_axes,
			"seg_lens": seg_lens,
			"particles": particles,
			"prev_particles": prev_particles,
			"stiffness": float(spec["stiffness"]),
			"damping": float(spec["damping"]),
			"drag": float(spec["drag"]),
			"gravity_w": float(spec["gravity_w"]),
			"wind_w": float(spec["wind_w"]),
			"max_rad": deg_to_rad(float(spec["max_deg"])),
			"phase": float(spec["phase"]),
		})

	var ref_xform := _track_node.global_transform if _track_node != null else skel_world
	_prev_root_pos = ref_xform.origin
	var fwd := (-ref_xform.basis.z).normalized()
	_prev_yaw = atan2(fwd.x, fwd.z)
	if _hips_idx >= 0:
		_prev_hips_y = (skel_world * get_bone_global_pose(_hips_idx)).origin.y
	else:
		_prev_hips_y = skel_world.origin.y

	_initialized = true
	process_priority = 20
	set_process(true)


func register_shader_materials(mats: Array) -> void:
	for m in mats:
		if m is ShaderMaterial and not _shader_mats.has(m):
			_shader_mats.append(m)


func get_chain_count() -> int:
	return _chains.size()


func get_secondary_bone_count() -> int:
	var total := 0
	for ch in _chains:
		total += (ch["indices"] as Array).size()
	return total


static func make_outline_material(width: float = 0.0030) -> ShaderMaterial:
	var sh := load("res://shaders/hero_outline.gdshader") as Shader
	if sh == null:
		return null
	var om := ShaderMaterial.new()
	om.shader = sh
	om.set_shader_parameter("outline_color", Color(0.141, 0.110, 0.157, 1.0)) # #241C28
	om.set_shader_parameter("outline_width", clampf(width, 0.0025, 0.004))
	return om


static func attach_to_hero(hero_root: Node3D, track_node: Node3D, cloth_shader: Shader, ripple_amp: float = 0.036) -> Skeleton3D:
	var ponytail_drape := 1.0 if (hero_root != null and (hero_root.get_node_or_null("HeroSlot03") != null or hero_root.find_child("HeroSlot03", true, false) != null)) else 0.0
	var mats: Array[ShaderMaterial] = []
	for node in hero_root.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi == null:
			continue
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if cloth_shader != null and mi.mesh != null:
			for s_idx in range(mi.mesh.get_surface_count()):
				var src_mat := mi.get_active_material(s_idx)
				if src_mat is ShaderMaterial and (src_mat as ShaderMaterial).shader == cloth_shader:
					var existing_sm := src_mat as ShaderMaterial
					existing_sm.set_shader_parameter("u_ripple_amp", ripple_amp)
					existing_sm.set_shader_parameter("u_ponytail_drape", ponytail_drape)
					if existing_sm.next_pass == null:
						existing_sm.next_pass = make_outline_material()
					mats.append(existing_sm)
				elif src_mat is BaseMaterial3D:
					var bmat := src_mat as BaseMaterial3D
					var smat := ShaderMaterial.new()
					smat.shader = cloth_shader
					smat.set_shader_parameter("u_ripple_amp", ripple_amp)
					smat.set_shader_parameter("u_ponytail_drape", ponytail_drape)
					smat.set_shader_parameter("albedo_color", bmat.albedo_color)
					smat.set_shader_parameter("has_albedo_tex", bmat.albedo_texture != null)
					if bmat.albedo_texture:
						smat.set_shader_parameter("albedo_tex", bmat.albedo_texture)
					var has_norm := bmat.normal_enabled and bmat.normal_texture != null
					smat.set_shader_parameter("has_normal_tex", has_norm)
					if has_norm:
						smat.set_shader_parameter("normal_tex", bmat.normal_texture)
						smat.set_shader_parameter("normal_scale", bmat.normal_scale)
					var has_orm := bmat.roughness_texture != null
					smat.set_shader_parameter("has_orm_tex", has_orm)
					if has_orm:
						smat.set_shader_parameter("orm_tex", bmat.roughness_texture)
					smat.next_pass = make_outline_material()
					mi.set_surface_override_material(s_idx, smat)
					mats.append(smat)

	var skel_nodes := hero_root.find_children("*", "Skeleton3D", true, false)
	if skel_nodes.is_empty():
		return null
	var skel := skel_nodes[0] as Skeleton3D
	if skel == null:
		return null
	var cloth_script := load("res://scripts/hero_cloth_physics.gd") as Script
	if cloth_script != null and skel.get_script() != cloth_script:
		skel.set_script(cloth_script)
	skel.call("initialize_cloth_physics", track_node, mats)
	return skel


func _process(delta: float) -> void:
	if not _initialized or _chains.is_empty():
		return
	var dt := clampf(delta, 0.001, 0.033)
	_time += dt

	var skel_world := global_transform
	var ref_xform := _track_node.global_transform if _track_node != null else skel_world
	var cur_pos := ref_xform.origin

	# Teleport / scene-reset safety check
	if cur_pos.distance_squared_to(_prev_root_pos) > 9.0:
		_reset_particles_to_rest(skel_world)
		_prev_root_pos = cur_pos
		_smooth_vel = Vector3.ZERO
		_prev_smooth_vel = Vector3.ZERO
		_smooth_yaw_vel = 0.0
		return

	var inst_vel := (cur_pos - _prev_root_pos) / dt
	_prev_root_pos = cur_pos
	_prev_smooth_vel = _smooth_vel
	_smooth_vel = _smooth_vel.lerp(inst_vel, minf(1.0, dt * 14.0))
	var accel_vec := (_smooth_vel - _prev_smooth_vel) / dt

	var horiz_vel := Vector3(_smooth_vel.x, 0.0, _smooth_vel.z)
	var speed := horiz_vel.length()
	var speed_norm := clampf(speed / 7.6, 0.0, 1.35)
	var vy := _smooth_vel.y

	# Landing impact flare (+20 deg upward bloom on fall->ground)
	if _prev_vy < -1.8 and vy > -0.7:
		_landing_impulse = clampf(-_prev_vy * 0.34, 0.45, 2.2)
	else:
		_landing_impulse = maxf(0.0, _landing_impulse - dt * 4.2)
	_prev_vy = vy

	# Root angular yaw velocity (360 Lobby drag spin & gameplay camera/movement turns)
	var fwd := -ref_xform.basis.z
	fwd.y = 0.0
	if fwd.length_squared() > 1e-6:
		fwd = fwd.normalized()
	else:
		fwd = Vector3.FORWARD
	var cur_yaw := atan2(fwd.x, fwd.z)
	var dyaw := wrapf(cur_yaw - _prev_yaw, -PI, PI)
	_prev_yaw = cur_yaw
	var raw_yaw_vel := clampf(dyaw / dt, -18.0, 18.0)
	_smooth_yaw_vel = lerpf(_smooth_yaw_vel, raw_yaw_vel, minf(1.0, dt * 12.0))

	# Calm royal stair-climb silhouette: attenuate vertical pelvis bob & cloth step-bounce on stairs
	if _is_stair_climbing and _hips_idx >= 0:
		var hp := get_bone_pose_position(_hips_idx)
		var hr := get_bone_rest(_hips_idx).origin
		set_bone_pose_position(_hips_idx, Vector3(hp.x, lerpf(hr.y, hp.y, 0.25), hp.z))

	# Skeleton core transforms for pelvis bounce & anti-clipping capsule checks
	var hips_world := skel_world * get_bone_global_pose(_hips_idx) if _hips_idx >= 0 else skel_world
	var spine_world := skel_world * get_bone_global_pose(_spine_idx) if _spine_idx >= 0 else hips_world
	var chest_world := skel_world * get_bone_global_pose(_chest_idx) if _chest_idx >= 0 else hips_world
	var skel_inv := skel_world.affine_inverse()
	var torso_a := spine_world.origin
	var torso_b := chest_world.origin + Vector3(0.0, 0.16, 0.0)
	var hips_dy := (hips_world.origin.y - _prev_hips_y) / dt
	_prev_hips_y = hips_world.origin.y
	var raw_bounce := clampf(-hips_dy * 1.4, -3.5, 3.5)
	if _is_stair_climbing:
		raw_bounce *= 0.20
	_step_bounce = lerpf(_step_bounce, raw_bounce, minf(1.0, dt * 16.0))

	# Build thigh/shin capsules in world space for leg anti-clipping
	var th_l_a := Vector3.ZERO
	var th_l_b := Vector3.ZERO
	var th_r_a := Vector3.ZERO
	var th_r_b := Vector3.ZERO
	var has_legs := (_thigh_l_idx >= 0 and _thigh_r_idx >= 0 and _shin_l_idx >= 0 and _shin_r_idx >= 0)
	if has_legs:
		th_l_a = (skel_world * get_bone_global_pose(_thigh_l_idx)).origin
		th_l_b = (skel_world * get_bone_global_pose(_shin_l_idx)).origin
		th_r_a = (skel_world * get_bone_global_pose(_thigh_r_idx)).origin
		th_r_b = (skel_world * get_bone_global_pose(_shin_r_idx)).origin

	# Continuous 3D multi-frequency wind
	var gust := 0.58 + 0.42 * sin(_time * 1.15) * cos(_time * 0.43)
	var wind_base := Vector3(
		sin(_time * 0.42 + 0.6),
		0.14 + 0.12 * sin(_time * 1.65),
		cos(_time * 0.37)
	).normalized()

	var yaw_abs := absf(_smooth_yaw_vel)
	var yaw_axis := Vector3(0.0, _smooth_yaw_vel, 0.0)

	# Solve all 11 secondary Verlet chains
	for ch in _chains:
		var indices: Array = ch["indices"]
		var n := indices.size()
		var parent_idx: int = ch["parent_idx"]
		var rest_locals: Array = ch["rest_locals"]
		var local_axes: Array = ch["local_axes"]
		var seg_lens: Array = ch["seg_lens"]
		var particles: Array = ch["particles"]
		var prev_particles: Array = ch["prev_particles"]
		var kind: String = ch["kind"]
		var stiffness: float = ch["stiffness"]
		var damping: float = ch["damping"]
		var drag: float = ch["drag"]
		var gravity_w: float = ch["gravity_w"]
		var wind_w: float = ch["wind_w"]
		var max_rad: float = ch["max_rad"]
		var phase: float = ch["phase"]

		var parent_world := skel_world * get_bone_global_pose(parent_idx)

		# Propagate rest targets down chain from animated parent
		var targets: Array[Vector3] = []
		var ref_b := parent_world * (rest_locals[0] as Transform3D)
		targets.append(ref_b.origin)
		for k in range(n):
			if k > 0:
				ref_b = ref_b * (rest_locals[k] as Transform3D)
			targets.append(ref_b * ((local_axes[k] as Vector3) * float(seg_lens[k])))

		# Pin root particle
		particles[0] = targets[0]
		prev_particles[0] = targets[0]

		# Integrate particles 1..N
		for k in range(1, n + 1):
			var p: Vector3 = particles[k]
			var pp: Vector3 = prev_particles[k]
			var tgt: Vector3 = targets[k]
			var tip_factor := float(k) / float(n)

			# Radial vector from spine/hips axis for centrifugal flare & tangential spin whip
			var radial := Vector3(p.x - hips_world.origin.x, 0.0, p.z - hips_world.origin.z)
			var r_len := radial.length()
			var radial_n := radial / r_len if r_len > 0.002 else Vector3.ZERO
			var tang_vel := yaw_axis.cross(radial)

			# 1. Spring pull back to rest pose (softer at tips for silky secondary wave)
			var k_stiff := stiffness * (1.18 - 0.36 * tip_factor)
			var force := (tgt - p) * k_stiff

			# 2. Gravity + jump/fall/landing/step vertical bounce
			force.y -= 9.8 * gravity_w * 0.42
			force.y += _step_bounce * (0.45 + 0.55 * tip_factor)
			if vy > 0.4:
				force.y -= minf(vy * 0.38, 4.0) * (0.5 + 0.5 * tip_factor)
			elif vy < -0.4:
				var fall_bloom := clampf(-vy * 0.42, 0.0, 5.2)
				force.y += fall_bloom * (0.5 + 0.6 * tip_factor)
				force += radial_n * (fall_bloom * 0.55)
			if _landing_impulse > 0.02:
				force.y += _landing_impulse * 4.4 * tip_factor
				force += radial_n * (_landing_impulse * 3.0 * tip_factor)

			# 3. Sprint backward trail & sudden-stop forward inertia overshoot
			force -= horiz_vel * (drag * 1.18) * (0.62 + 0.58 * tip_factor)
			force -= Vector3(accel_vec.x, 0.0, accel_vec.z) * (0.042 * drag * tip_factor)

			# 4. 360 Spin & Turn Whip (tangential inertia + centrifugal outward flare)
			if yaw_abs > 0.05:
				force -= tang_vel * (drag * 1.65) * (0.60 + 0.60 * tip_factor)
				var cent_flare := (yaw_abs * 1.15 + yaw_abs * yaw_abs * 0.16) * tip_factor
				force += radial_n * cent_flare

			# 5. Continuous 3D multi-frequency turbulent wind gusts
			var phi := phase + float(k) * 0.65
			var turb := Vector3(
				sin(_time * 2.7 + phi) * 0.70 + sin(_time * 5.6 + phi * 1.6) * 0.35,
				sin(_time * 3.2 + phi * 1.2) * 0.28,
				cos(_time * 2.4 + phi * 0.9) * 0.70 + cos(_time * 5.1 + phi * 1.4) * 0.35
			)
			force += (wind_base * (1.35 + 1.35 * gust) + turb * 1.05) * wind_w * (0.55 + 0.65 * tip_factor)

			# Verlet position step
			var vel_v := (p - pp) * damping
			prev_particles[k] = p
			particles[k] = p + vel_v + force * (dt * dt)

		# Segment length constraints + cone angle limit + anti-clipping capsule clamps (2 passes)
		for _iter in range(2):
			for k in range(1, n + 1):
				var p_prev: Vector3 = particles[k - 1]
				var p_cur: Vector3 = particles[k]
				var seg_len := float(seg_lens[k - 1])
				var rest_dir := (targets[k] - targets[k - 1])
				var rest_n := rest_dir.normalized() if rest_dir.length_squared() > 1e-6 else Vector3.DOWN

				var dir := p_cur - p_prev
				var d := dir.length()
				var dir_n := dir / d if d > 1e-5 else rest_n

				# Cone angle limit against rest pose
				var ang := dir_n.angle_to(rest_n)
				if ang > max_rad and ang > 1e-4:
					var axis := rest_n.cross(dir_n)
					if axis.length_squared() > 1e-6:
						dir_n = rest_n.rotated(axis.normalized(), max_rad)

				p_cur = p_prev + dir_n * seg_len

				# Anti-clipping clamps (roll-independent torso/leg capsules + HeroSakura local Z guard)
				if kind == "hair_back":
					p_cur = _push_out_of_segment(p_cur, torso_a, torso_b, 0.145)
					var loc := skel_inv * p_cur
					if loc.z < 0.055:
						loc.z = 0.055
						p_cur = skel_world * loc
				elif kind == "hair_side":
					p_cur = _push_out_of_segment(p_cur, torso_a, torso_b, 0.125)
					var loc_s := skel_inv * p_cur
					if loc_s.z > -0.025:
						loc_s.z = -0.025
						p_cur = skel_world * loc_s
				elif has_legs and kind.begins_with("skirt"):
					# Push skirt/coat-tail panels cleanly out of raised thigh capsules
					p_cur = _push_out_of_segment(p_cur, th_l_a, th_l_b, 0.105)
					p_cur = _push_out_of_segment(p_cur, th_r_a, th_r_b, 0.105)
					if kind == "skirt_back":
						var loc_b := skel_inv * p_cur
						if loc_b.z < 0.06:
							loc_b.z = 0.06
							p_cur = skel_world * loc_b

				# Re-enforce <= max_rad cone angle clamp & exact segment length after collision push
				var final_dir := p_cur - p_prev
				var fd := final_dir.length()
				if fd > 1e-5:
					var final_n := final_dir / fd
					var final_ang := final_n.angle_to(rest_n)
					if final_ang > max_rad and final_ang > 1e-4:
						var final_axis := rest_n.cross(final_n)
						if final_axis.length_squared() > 1e-6:
							final_n = rest_n.rotated(final_axis.normalized(), max_rad)
					particles[k] = p_prev + final_n * seg_len

		# Write solved bone rotations back to Skeleton3D
		var cur_parent_world := parent_world
		for k in range(n):
			var b_idx: int = indices[k]
			var r_loc: Transform3D = rest_locals[k]
			var q_rest: Quaternion = ch["rest_quats"][k]
			var l_axis: Vector3 = local_axes[k]

			var desired_w: Vector3 = (particles[k + 1] as Vector3) - (particles[k] as Vector3)
			if desired_w.length_squared() < 1e-6:
				continue
			desired_w = desired_w.normalized()

			var v_from: Vector3 = (r_loc.basis * l_axis).normalized()
			var v_to: Vector3 = (cur_parent_world.basis.inverse() * desired_w).normalized()
			var q_delta := Quaternion(v_from, v_to)
			var pose_rot := (q_delta * q_rest).normalized()
			set_bone_pose_rotation(b_idx, pose_rot)

			cur_parent_world = cur_parent_world * Transform3D(Basis(pose_rot), r_loc.origin)

	# Drive continuous world-space cloth wave uniforms on hero_dynamic_cloth.gdshader materials
	if not _shader_mats.is_empty():
		var inv_basis := skel_world.basis.inverse()
		var local_wind := (inv_basis * wind_base).normalized()
		var local_vel := inv_basis * _smooth_vel
		var combined_vy := clampf(vy - _landing_impulse * 2.4 + _step_bounce * 0.25, -12.0, 12.0)
		for smat in _shader_mats:
			smat.set_shader_parameter("u_wind_dir", local_wind)
			smat.set_shader_parameter("u_local_vel", local_vel)
			smat.set_shader_parameter("u_yaw_vel", _smooth_yaw_vel)
			smat.set_shader_parameter("u_vy", combined_vy)
			smat.set_shader_parameter("u_speed_norm", speed_norm)
			smat.set_shader_parameter("u_gust", gust)
	_relax_arm_bones()


func _push_out_of_segment(p: Vector3, a: Vector3, b: Vector3, radius: float) -> Vector3:
	var ab := b - a
	var denom := ab.length_squared()
	if denom < 1e-6:
		return p
	var t := clampf((p - a).dot(ab) / denom, 0.0, 1.0)
	var closest := a + ab * t
	var diff := p - closest
	var dist := diff.length()
	if dist < radius:
		var push_n := diff / dist if dist > 1e-4 else Vector3.FORWARD
		return closest + push_n * radius
	return p


func _reset_particles_to_rest(skel_world: Transform3D) -> void:
	for ch in _chains:
		var n := (ch["indices"] as Array).size()
		var parent_idx: int = ch["parent_idx"]
		var rest_locals: Array = ch["rest_locals"]
		var local_axes: Array = ch["local_axes"]
		var seg_lens: Array = ch["seg_lens"]
		var particles: Array = ch["particles"]
		var prev_particles: Array = ch["prev_particles"]

		var cur_xform := skel_world * get_bone_global_pose(parent_idx) * (rest_locals[0] as Transform3D)
		particles[0] = cur_xform.origin
		prev_particles[0] = cur_xform.origin
		for k in range(n):
			if k > 0:
				cur_xform = cur_xform * (rest_locals[k] as Transform3D)
			var tip_w := cur_xform * ((local_axes[k] as Vector3) * float(seg_lens[k]))
			particles[k + 1] = tip_w
			prev_particles[k + 1] = tip_w


var _arm_relax_cache: Array[Dictionary] = []
var _arm_relax_ready: bool = false

func _relax_arm_bones() -> void:
	if not _arm_relax_ready:
		_arm_relax_ready = true
		var targets := {
			"forearm.L": 0.42, "forearm.R": 0.42,
			"hand.L": 0.55, "hand.R": 0.55,
		}
		for bname in targets.keys():
			var idx := find_bone(bname)
			if idx >= 0:
				_arm_relax_cache.append({"idx": idx, "w": float(targets[bname])})
	for item in _arm_relax_cache:
		var idx: int = item["idx"]
		var w: float = item["w"]
		var cur_q := get_bone_pose_rotation(idx)
		set_bone_pose_rotation(idx, cur_q.slerp(Quaternion.IDENTITY, w))
