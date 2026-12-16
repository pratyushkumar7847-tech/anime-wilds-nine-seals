extends Node3D

@onready var exterior_root: Node3D = $ExteriorWorld
@onready var interiors_root: Node3D = $InteriorsRoot
@onready var player: PlayerController = $Player
@onready var hud: MobileHUD = $MobileHUD
@onready var sun: DirectionalLight3D = $SunLight
@onready var world_env: WorldEnvironment = $WorldEnvironment
@onready var sakura_petals: GPUParticles3D = $ExteriorWorld/SakuraPetals
@onready var player_cam: Camera3D = $Player/CameraPivot/SpringArm3D/Camera3D
@onready var player_spring: SpringArm3D = $Player/CameraPivot/SpringArm3D

var _pending_return_pos: Vector3 = Vector3(-24.0, 2.25, 0.0)
var _pending_return_yaw: float = -PI * 0.5
var _ext_colliders: Array[CollisionShape3D] = []
var _ext_portals: Array[DoorPortal] = []
var _is_transitioning: bool = false
var _exterior_env: Environment = null
var _interior_env: Environment = null
var _interior_cache: Dictionary = {}

var _interior_scenes := {
	"Cliff_Shrine_Interior": preload("res://assets/zone01/interiors/Cliff_Shrine_Interior.glb"),
	"Sect_Council_Hall": preload("res://assets/zone01/interiors/Sect_Council_Hall.glb"),
	"Sect_Private_Study": preload("res://assets/zone01/interiors/Sect_Private_Study.glb"),
	"Tavern_Interior": preload("res://assets/zone01/interiors/Tavern_Interior.glb"),
	"Indoor_Dojo": preload("res://assets/zone01/interiors/Indoor_Dojo.glb"),
	"Warrior_Dormitory": preload("res://assets/zone01/interiors/Warrior_Dormitory.glb"),
	"Hero_Home_Interior": preload("res://assets/zone01/interiors/Hero_Home_Interior.glb"),
}
var _interior_half_depths := {
	"Cliff_Shrine_Interior": 6.5,
	"Sect_Council_Hall": 7.5,
	"Sect_Private_Study": 5.5,
	"Tavern_Interior": 6.7,
	"Indoor_Dojo": 7.0,
	"Warrior_Dormitory": 6.5,
	"Hero_Home_Interior": 4.75,
}
var _active_interior: Node3D = null
var _ocean_shader: Shader = preload("res://shaders/anime_ocean.gdshader")
var _wf_shader: Shader = preload("res://shaders/waterfall.gdshader")
var _water_ripple_nor: Texture2D = preload("res://assets/textures/polyhaven/water_ripple_nor_1k.jpg")
var _water_caustic_disp: Texture2D = preload("res://assets/textures/polyhaven/water_caustic_disp_1k.jpg")


func _ready() -> void:
	hud.add_to_group("mobile_hud")
	hud.set_location_text("Zone 01: Sakura Harbour (280m)")
	_exterior_env = world_env.environment
	_build_lightweight_interior_env()
	_prepare_exterior_collisions_and_shaders()
	_spawn_exterior_door_portals()


func _build_lightweight_interior_env() -> void:
	# Lean mobile interior environment: no sky radiance sampling, no fog, no expensive bloom pass
	_interior_env = Environment.new()
	_interior_env.background_mode = Environment.BG_COLOR
	_interior_env.background_color = Color(0.08, 0.06, 0.05)
	_interior_env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	_interior_env.ambient_light_color = Color(0.92, 0.84, 0.72)
	_interior_env.ambient_light_energy = 1.05
	_interior_env.tonemap_mode = Environment.TONE_MAPPER_AGX
	_interior_env.tonemap_exposure = 1.02
	_interior_env.glow_enabled = false
	_interior_env.fog_enabled = false


func _prepare_exterior_collisions_and_shaders() -> void:
	var ext_model := exterior_root.get_node_or_null("Zone01Map")
	if ext_model == null:
		return
	_ext_colliders.clear()
	for node in ext_model.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		var nm := mi.name.to_lower()
		# Hide static GLB door placeholders on enterable buildings (DoorPortal provides animated 3D doors)
		if nm.begins_with("portaldoor_"):
			mi.visible = false
			continue
		# Replace Blender reference water/waterfall materials with live animated Godot shaders + Poly Haven textures
		if "water_ref" in nm:
			var sm := ShaderMaterial.new()
			sm.shader = _ocean_shader
			sm.set_shader_parameter("ripple_normal_tex", _water_ripple_nor)
			sm.set_shader_parameter("caustic_tex", _water_caustic_disp)
			mi.material_override = sm
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			continue
		elif "waterfall_ref" in nm:
			var wf := ShaderMaterial.new()
			wf.shader = _wf_shader
			mi.material_override = wf
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			continue
		# Skip decorative foliage/canopies/lanterns/shide for collision to keep 60 FPS on Android
		if "canopy" in nm or "needles" in nm or "lantern" in nm or "shide" in nm or "shimenawa" in nm or "brass" in nm or "planter" in nm:
			continue
		if "rampcol" in nm:
			mi.create_trimesh_collision()
			mi.visible = false
		else:
			mi.create_trimesh_collision()

	for cshape in ext_model.find_children("*", "CollisionShape3D", true, false):
		if cshape is CollisionShape3D:
			_ext_colliders.append(cshape)


func _set_exterior_colliders_enabled(enabled: bool) -> void:
	for cshape in _ext_colliders:
		if is_instance_valid(cshape):
			cshape.disabled = not enabled


func _set_interior_colliders_enabled(int_node: Node3D, enabled: bool) -> void:
	if int_node == null:
		return
	for cshape in int_node.find_children("*", "CollisionShape3D", true, false):
		if cshape is CollisionShape3D:
			cshape.disabled = not enabled


func _make_interior_door(
	target_key: String, label: String, pos: Vector3, rot_y: float,
	w: float, h: float, style: String, is_exit: bool, ret_pos: Vector3, ret_yaw: float
) -> DoorPortal:
	var dp := DoorPortal.new()
	dp.target_zone_key = target_key
	dp.prompt_text = label
	dp.position = pos
	dp.rotation_degrees.y = rot_y
	dp.door_width = w
	dp.door_height = h
	dp.door_style = style
	dp.is_exit_portal = is_exit
	dp.return_position = ret_pos
	dp.return_yaw = ret_yaw
	if target_key == "EXTERIOR":
		dp.triggered.connect(_on_exit_portal_triggered)
	else:
		dp.triggered.connect(_on_internal_portal_triggered)
	return dp


func _get_or_build_interior(key: String) -> Node3D:
	if _interior_cache.has(key) and is_instance_valid(_interior_cache[key]):
		var cached := _interior_cache[key] as Node3D
		if cached.get_parent() != interiors_root:
			interiors_root.add_child(cached)
		cached.visible = true
		cached.process_mode = Node.PROCESS_MODE_INHERIT
		_set_interior_colliders_enabled(cached, true)
		return cached

	var packed: PackedScene = _interior_scenes[key]
	var inst := packed.instantiate() as Node3D
	for node in inst.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		var nm := mi.name.to_lower()
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if "rampcol" in nm:
			mi.create_trimesh_collision()
			mi.visible = false
		elif "lantern" in nm or "glow" in nm or "noren" in nm or "gold" in nm or "rune" in nm or "tatami" in nm or "canopy" in nm or "rafter" in nm:
			continue
		else:
			mi.create_trimesh_collision()

	# Single lightweight unshadowed warm interior fill light (paired with _interior_env ambient)
	var ilight := OmniLight3D.new()
	ilight.light_color = Color(1.0, 0.90, 0.72)
	ilight.light_energy = 1.45
	ilight.omni_range = 18.0
	ilight.omni_attenuation = 1.15
	ilight.shadow_enabled = false
	ilight.position = Vector3(0.0, 4.0, 0.0)
	inst.add_child(ilight)

	var exit_z: float = _interior_half_depths.get(key, 6.5)

	# 3-in-1 Connected Mansion Interior Links:
	# - Sect_Council_Hall has 1 exterior front door (EXTERIOR) + West interior door to Indoor_Dojo + East interior door to Sect_Private_Study + walkable stairs to 2nd floor!
	# - Indoor_Dojo & Sect_Private_Study return directly back inside Sect_Council_Hall!
	if key == "Indoor_Dojo":
		inst.add_child(_make_interior_door(
			"Sect_Council_Hall", "Council Hall",
			Vector3(0.0, 0.0, exit_z), 180.0, 2.6, 2.7, "shoji", true,
			Vector3(-6.2, 0.35, 0.0), -PI * 0.5
		))
	elif key == "Sect_Private_Study":
		inst.add_child(_make_interior_door(
			"Sect_Council_Hall", "Council Hall",
			Vector3(0.0, 0.0, exit_z), 180.0, 2.6, 2.7, "shoji", true,
			Vector3(6.2, 0.35, 0.0), PI * 0.5
		))
	else:
		inst.add_child(_make_interior_door(
			"EXTERIOR", "Exit to Sakura Harbour",
			Vector3(0.0, 0.0, exit_z), 180.0, 2.6, 2.7, "shoji", true,
			Vector3.ZERO, 0.0
		))
		if key == "Sect_Council_Hall":
			# Part (a): Connected West Wing (Indoor_Dojo)
			inst.add_child(_make_interior_door(
				"Indoor_Dojo", "Dojo Wing",
				Vector3(-8.9, 0.0, 0.0), 90.0, 2.4, 2.7, "shoji", false,
				Vector3.ZERO, 0.0
			))
			# Part (b): Connected Side Wing (Sect_Private_Study)
			inst.add_child(_make_interior_door(
				"Sect_Private_Study", "Private Study",
				Vector3(8.9, 0.0, 0.0), -90.0, 2.4, 2.7, "shoji", false,
				Vector3.ZERO, 0.0
			))

	interiors_root.add_child(inst)
	_interior_cache[key] = inst
	return inst


func _spawn_exterior_door_portals() -> void:
	# Exterior front entrances (NOTE: 3-in-1 Sect Mansion Complex has ONLY ONE exterior front door: Sect_Council_Hall!)
	# Each entry: [zone_key, label, door_pos, door_rot_y_deg, return_pos, width, height, style]
	var portal_defs := [
		[
			"Cliff_Shrine_Interior", "Cliff Shrine",
			Vector3(31.25, 7.80, -10.93), -48.0,
			Vector3(28.59, 7.55, -8.54), 2.55, 2.75, "shoji"
		],
		[
			"Sect_Council_Hall", "Sect Leader Mansion",
			Vector3(-86.70, 12.60, -9.50), 90.0,
			Vector3(-76.00, 12.10, -9.50), 2.65, 2.85, "wood"
		],
		[
			"Tavern_Interior", "Tea House Tavern",
			Vector3(-20.90, 2.25, -16.50), 90.0,
			Vector3(-18.50, 2.25, -16.50), 2.65, 2.65, "shoji"
		],
		[
			"Warrior_Dormitory", "Village Inn / Dorm",
			Vector3(-50.76, 3.02, -16.25), 0.0,
			Vector3(-50.76, 3.10, -13.10), 2.10, 2.25, "shoji"
		],
		[
			"Hero_Home_Interior", "Hero Home",
			Vector3(-22.40, 2.15, 10.70), 90.0,
			Vector3(-19.50, 1.85, 10.70), 2.10, 2.25, "shoji"
		],
	]
	_ext_portals.clear()
	for pdef in portal_defs:
		var portal := DoorPortal.new()
		portal.target_zone_key = pdef[0]
		portal.prompt_text = pdef[1]
		portal.position = pdef[2]
		portal.rotation_degrees.y = pdef[3]
		portal.return_position = pdef[4]
		portal.return_yaw = deg_to_rad(pdef[3]) + PI
		portal.door_width = pdef[5]
		portal.door_height = pdef[6]
		portal.door_style = pdef[7]
		portal.is_exit_portal = false
		portal.triggered.connect(_on_enter_portal_triggered)
		exterior_root.add_child(portal)
		_ext_portals.append(portal)


func _on_enter_portal_triggered(portal: DoorPortal) -> void:
	if _is_transitioning:
		return
	_is_transitioning = true
	call_deferred("_enter_interior", portal, false)


func _on_internal_portal_triggered(portal: DoorPortal) -> void:
	if _is_transitioning:
		return
	_is_transitioning = true
	call_deferred("_enter_interior", portal, true)


func _on_exit_portal_triggered(portal: DoorPortal) -> void:
	if _is_transitioning:
		return
	_is_transitioning = true
	call_deferred("_exit_to_exterior", portal)


func _enter_interior(portal: DoorPortal, is_internal_wing: bool = false) -> void:
	var key := portal.target_zone_key
	if not _interior_scenes.has(key):
		_is_transitioning = false
		return

	if not is_internal_wing:
		_pending_return_pos = portal.return_position
		_pending_return_yaw = portal.return_yaw

	# Disable exterior colliders, hide exterior world, stop particles, and kill expensive exterior passes
	_set_exterior_colliders_enabled(false)
	if sakura_petals:
		sakura_petals.emitting = false
		sakura_petals.visible = false
	exterior_root.visible = false
	exterior_root.process_mode = Node.PROCESS_MODE_DISABLED

	if sun:
		sun.visible = false
		sun.shadow_enabled = false
	if _interior_env:
		world_env.environment = _interior_env
	get_viewport().msaa_3d = Viewport.MSAA_DISABLED
	if player_cam:
		player_cam.far = 48.0
	if player_spring:
		player_spring.spring_length = 4.2

	if _active_interior != null and is_instance_valid(_active_interior):
		_set_interior_colliders_enabled(_active_interior, false)
		_active_interior.visible = false
		_active_interior.process_mode = Node.PROCESS_MODE_DISABLED
		if _active_interior.get_parent() == interiors_root:
			interiors_root.remove_child(_active_interior)

	_active_interior = _get_or_build_interior(key)
	for p in _active_interior.find_children("*", "DoorPortal", true, false):
		if p is DoorPortal:
			p.force_reset_closed()

	var exit_z: float = _interior_half_depths.get(key, 6.5)

	player.velocity = Vector3.ZERO
	if is_internal_wing and portal.return_position != Vector3.ZERO:
		player.global_position = portal.return_position
		player.set_facing_yaw(portal.return_yaw)
	else:
		player.global_position = Vector3(0.0, 0.35, exit_z - 3.0)
		player.set_facing_yaw(0.0)
	player.start_portal_cooldown(1.0)
	hud.set_location_text(key.replace("_", " "))
	_is_transitioning = false


func _exit_to_exterior(_portal: DoorPortal) -> void:
	if _active_interior != null and is_instance_valid(_active_interior):
		_set_interior_colliders_enabled(_active_interior, false)
		_active_interior.visible = false
		_active_interior.process_mode = Node.PROCESS_MODE_DISABLED
		if _active_interior.get_parent() == interiors_root:
			interiors_root.remove_child(_active_interior)
		_active_interior = null

	for p in _ext_portals:
		if is_instance_valid(p):
			p.force_reset_closed()

	if sun:
		sun.visible = true
		sun.shadow_enabled = true
	if _exterior_env:
		world_env.environment = _exterior_env
	get_viewport().msaa_3d = Viewport.MSAA_2X
	if player_cam:
		player_cam.far = 420.0
	if player_spring:
		player_spring.spring_length = 6.2
	if sakura_petals:
		sakura_petals.visible = true
		sakura_petals.emitting = true

	exterior_root.visible = true
	exterior_root.process_mode = Node.PROCESS_MODE_INHERIT
	_set_exterior_colliders_enabled(true)

	var spawn_pos := _pending_return_pos
	var space_state := get_world_3d().direct_space_state
	if space_state != null:
		var q := PhysicsRayQueryParameters3D.create(
			spawn_pos + Vector3(0.0, 1.2, 0.0),
			spawn_pos + Vector3(0.0, -4.0, 0.0)
		)
		q.exclude = [player.get_rid()]
		var hit := space_state.intersect_ray(q)
		if not hit.is_empty():
			spawn_pos.y = max(spawn_pos.y, hit.position.y + 0.45)

	player.velocity = Vector3.ZERO
	player.global_position = spawn_pos
	player.set_facing_yaw(_pending_return_yaw)
	player.start_portal_cooldown(1.2)
	hud.set_location_text("Zone 01: Sakura Harbour (280m)")
	_is_transitioning = false


func _exit_tree() -> void:
	for k in _interior_cache:
		var inst = _interior_cache[k]
		if is_instance_valid(inst) and inst.get_parent() == null:
			inst.free()
	_interior_cache.clear()
