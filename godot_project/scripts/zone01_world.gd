extends Node3D

@onready var exterior_root: Node3D = $ExteriorWorld
@onready var interiors_root: Node3D = $InteriorsRoot
@onready var player: PlayerController = $Player
@onready var hud: MobileHUD = $MobileHUD
@onready var sun: DirectionalLight3D = $SunLight
@onready var world_env: WorldEnvironment = $WorldEnvironment

var _pending_return_pos: Vector3 = Vector3(-24.0, 2.25, 0.0)
var _pending_return_yaw: float = -PI * 0.5
var _ext_colliders: Array[CollisionShape3D] = []
var _ext_portals: Array[DoorPortal] = []
var _is_transitioning: bool = false

var _interior_scenes := {
	"Cliff_Shrine_Interior": preload("res://assets/zone01/interiors/Cliff_Shrine_Interior.glb"),
	"Sect_Council_Hall": preload("res://assets/zone01/interiors/Sect_Council_Hall.glb"),
	"Sect_Private_Study": preload("res://assets/zone01/interiors/Sect_Private_Study.glb"),
	"Tavern_Interior": preload("res://assets/zone01/interiors/Tavern_Interior.glb"),
	"Indoor_Dojo": preload("res://assets/zone01/interiors/Indoor_Dojo.glb"),
	"Warrior_Dormitory": preload("res://assets/zone01/interiors/Warrior_Dormitory.glb"),
}
var _interior_half_depths := {
	"Cliff_Shrine_Interior": 6.5,
	"Sect_Council_Hall": 7.5,
	"Sect_Private_Study": 5.5,
	"Tavern_Interior": 6.7,
	"Indoor_Dojo": 7.0,
	"Warrior_Dormitory": 6.5,
}
var _active_interior: Node3D = null
var _ocean_shader: Shader = preload("res://shaders/anime_ocean.gdshader")
var _wf_shader: Shader = preload("res://shaders/waterfall.gdshader")


func _ready() -> void:
	hud.add_to_group("mobile_hud")
	hud.set_location_text("Zone 01: Sakura Harbour (280m)")
	_prepare_exterior_collisions_and_shaders()
	_spawn_exterior_door_portals()


func _prepare_exterior_collisions_and_shaders() -> void:
	var ext_model := exterior_root.get_node_or_null("Zone01Map")
	if ext_model == null:
		return
	_ext_colliders.clear()
	for node in ext_model.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		var nm := mi.name.to_lower()
		# Replace Blender reference water/waterfall materials with live animated Godot shaders
		if "water_ref" in nm:
			var sm := ShaderMaterial.new()
			sm.shader = _ocean_shader
			mi.material_override = sm
			continue
		elif "waterfall_ref" in nm:
			var wf := ShaderMaterial.new()
			wf.shader = _wf_shader
			mi.material_override = wf
			continue
		# Skip decorative foliage/canopies/lanterns/shide for collision to keep 60 FPS on Android
		if "canopy" in nm or "needles" in nm or "lantern" in nm or "shide" in nm or "shimenawa" in nm:
			continue
		# Smooth invisible stair/threshold RampCol wedges: generate trimesh collision and hide mesh!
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


func _spawn_exterior_door_portals() -> void:
	# Exact doorway coordinates & verified flat ground return-spawn points (terrain_height + 0.6m)
	# Each entry: [zone_key, label, door_pos, door_rot_y_deg, return_pos, width, height, style]
	var portal_defs := [
		[
			"Cliff_Shrine_Interior", "Cliff Shrine",
			Vector3(31.25, 7.80, -10.93), -48.0,
			Vector3(28.59, 7.55, -8.54), 2.55, 2.75, "shoji"
		],
		[
			"Sect_Council_Hall", "Sect Council Hall",
			Vector3(-86.70, 12.60, -9.50), 90.0,
			Vector3(-76.00, 12.10, -9.50), 2.65, 2.85, "wood"
		],
		[
			"Sect_Private_Study", "Sect Private Study",
			Vector3(-92.50, 12.60, -17.70), 180.0,
			Vector3(-92.50, 12.10, -21.20), 2.35, 2.80, "shoji"
		],
		[
			"Tavern_Interior", "Tea House Tavern",
			Vector3(-20.90, 2.25, -16.50), 90.0,
			Vector3(-18.50, 2.25, -16.50), 2.65, 2.65, "shoji"
		],
		[
			"Indoor_Dojo", "Sect Dojo",
			Vector3(-95.00, 12.10, -0.40), 180.0,
			Vector3(-87.50, 12.10, -2.50), 2.35, 2.65, "shoji"
		],
		[
			"Warrior_Dormitory", "Village Inn / Dorm",
			Vector3(-48.70, 3.00, -13.40), 0.0,
			Vector3(-48.70, 3.10, -10.10), 2.10, 2.25, "shoji"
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
	call_deferred("_enter_interior", portal)


func _on_exit_portal_triggered(portal: DoorPortal) -> void:
	if _is_transitioning:
		return
	_is_transitioning = true
	call_deferred("_exit_to_exterior", portal)


func _enter_interior(portal: DoorPortal) -> void:
	var key := portal.target_zone_key
	if not _interior_scenes.has(key):
		_is_transitioning = false
		return

	_pending_return_pos = portal.return_position
	_pending_return_yaw = portal.return_yaw

	# Disable exterior colliders cleanly & hide exterior world
	_set_exterior_colliders_enabled(false)
	exterior_root.visible = false
	exterior_root.process_mode = Node.PROCESS_MODE_DISABLED

	if _active_interior != null:
		interiors_root.remove_child(_active_interior)
		_active_interior.queue_free()
		_active_interior = null

	var packed: PackedScene = _interior_scenes[key]
	_active_interior = packed.instantiate() as Node3D
	interiors_root.add_child(_active_interior)

	for node in _active_interior.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if "rampcol" in mi.name.to_lower():
			mi.create_trimesh_collision()
			mi.visible = false
		else:
			mi.create_trimesh_collision()

	# Warm interior fill light
	var ilight := OmniLight3D.new()
	ilight.light_color = Color(1.0, 0.90, 0.72)
	ilight.light_energy = 2.4
	ilight.omni_range = 26.0
	ilight.position = Vector3(0, 4.2, 0)
	_active_interior.add_child(ilight)

	# Real opening 3D exit door at interior's south doorway (+hd)
	var exit_z: float = _interior_half_depths.get(key, 6.5)
	var exit_p := DoorPortal.new()
	exit_p.target_zone_key = "EXTERIOR"
	exit_p.prompt_text = "Exit to Sakura Harbour"
	exit_p.position = Vector3(0.0, 0.0, exit_z)
	exit_p.rotation_degrees.y = 180.0
	exit_p.door_width = 2.6
	exit_p.door_height = 2.7
	exit_p.door_style = "shoji"
	exit_p.is_exit_portal = true
	exit_p.triggered.connect(_on_exit_portal_triggered)
	_active_interior.add_child(exit_p)

	# Place player safely inside room facing inward (-Z)
	player.velocity = Vector3.ZERO
	player.global_position = Vector3(0.0, 0.35, exit_z - 3.2)
	player.set_facing_yaw(0.0)
	player.start_portal_cooldown(1.0)
	hud.set_location_text(key.replace("_", " "))
	_is_transitioning = false


func _exit_to_exterior(_portal: DoorPortal) -> void:
	if _active_interior != null:
		interiors_root.remove_child(_active_interior)
		_active_interior.queue_free()
		_active_interior = null

	for p in _ext_portals:
		if is_instance_valid(p):
			p.force_reset_closed()

	# Re-enable exterior world AND all terrain/building colliders BEFORE moving player
	exterior_root.visible = true
	exterior_root.process_mode = Node.PROCESS_MODE_INHERIT
	_set_exterior_colliders_enabled(true)

	# Snap safely onto verified exterior ground in front of doorway (cast from +1.2m so overhead roofs are never hit)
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
