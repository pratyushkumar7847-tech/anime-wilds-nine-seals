extends Node3D

@onready var exterior_root: Node3D = $ExteriorWorld
@onready var interiors_root: Node3D = $InteriorsRoot
@onready var player: PlayerController = $Player
@onready var hud: MobileHUD = $MobileHUD
@onready var sun: DirectionalLight3D = $SunLight
@onready var world_env: WorldEnvironment = $WorldEnvironment

var _saved_ext_pos: Vector3 = Vector3(-24.0, 2.2, 0.0)
var _interior_scenes := {
	"Cliff_Shrine_Interior": preload("res://assets/zone01/interiors/Cliff_Shrine_Interior.glb"),
	"Sect_Council_Hall": preload("res://assets/zone01/interiors/Sect_Council_Hall.glb"),
	"Sect_Private_Study": preload("res://assets/zone01/interiors/Sect_Private_Study.glb"),
	"Tavern_Interior": preload("res://assets/zone01/interiors/Tavern_Interior.glb"),
	"Indoor_Dojo": preload("res://assets/zone01/interiors/Indoor_Dojo.glb"),
	"Warrior_Dormitory": preload("res://assets/zone01/interiors/Warrior_Dormitory.glb"),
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
		# Skip decorative foliage/canopies for collision to keep physics super fast (60 FPS Android)
		if "canopy" in nm or "needles" in nm or "lantern" in nm:
			continue
		mi.create_trimesh_collision()


func _spawn_exterior_door_portals() -> void:
	# Note: Blender (X, Y, Z_up) -> glTF/Godot (X, Y=Z_up, Z=-Y_blender)
	var portal_defs := [
		["Cliff_Shrine_Interior", "Enter Cliff Shrine", Vector3(31.23, 7.80, -10.91)],
		["Sect_Council_Hall", "Enter Sect Council Hall", Vector3(-86.70, 12.60, -9.50)],
		["Sect_Private_Study", "Enter Sect Private Study", Vector3(-92.50, 12.60, -18.20)],
		["Tavern_Interior", "Enter Tea House Tavern", Vector3(-20.90, 2.25, -16.50)],
		["Indoor_Dojo", "Enter Sect Dojo", Vector3(-95.00, 12.10, -0.40)],
		["Warrior_Dormitory", "Enter Village Inn / Dorm", Vector3(-48.70, 3.00, -13.38)],
	]
	for pdef in portal_defs:
		var portal := _make_portal_node(pdef[0], pdef[1], pdef[2], true)
		exterior_root.add_child(portal)


func _make_portal_node(zone_key: String, label: String, pos: Vector3, is_exterior: bool) -> DoorPortal:
	var portal := DoorPortal.new()
	portal.target_zone_key = zone_key
	portal.prompt_text = label
	portal.position = pos

	var col := CollisionShape3D.new()
	var sphere := SphereShape3D.new()
	sphere.radius = 2.4 if is_exterior else 1.8
	col.shape = sphere
	portal.add_child(col)

	# Glowing cyan/gold Seal Ring indicator on ground
	var ring := MeshInstance3D.new()
	var cm := CylinderMesh.new()
	cm.top_radius = 1.1
	cm.bottom_radius = 1.2
	cm.height = 0.08
	ring.mesh = cm
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.25, 0.90, 1.0, 0.65)
	mat.emission_enabled = true
	mat.emission = Color(0.25, 0.90, 1.0)
	mat.emission_energy_multiplier = 2.2
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	ring.material_override = mat
	ring.position = Vector3(0, 0.1, 0)
	portal.add_child(ring)

	if is_exterior:
		portal.triggered.connect(_enter_interior)
	else:
		portal.triggered.connect(_exit_to_exterior)
	return portal


func _enter_interior(portal: DoorPortal) -> void:
	var key := portal.target_zone_key
	if not _interior_scenes.has(key):
		return
	_saved_ext_pos = player.global_position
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
		mi.create_trimesh_collision()

	# Warm interior fill light
	var ilight := OmniLight3D.new()
	ilight.light_color = Color(1.0, 0.88, 0.68)
	ilight.light_energy = 2.2
	ilight.omni_range = 24.0
	ilight.position = Vector3(0, 4.2, 0)
	_active_interior.add_child(ilight)

	# Exit portal at south doorway (Z = +5.2 in Godot coords)
	var exit_p := _make_portal_node("EXTERIOR", "Exit to Sakura Harbour", Vector3(0.0, 0.3, 5.2), false)
	_active_interior.add_child(exit_p)

	player.global_position = Vector3(0.0, 0.3, 2.8)
	player.velocity = Vector3.ZERO
	hud.show_interact_prompt(false)
	hud.set_location_text(key.replace("_", " "))


func _exit_to_exterior(_portal: DoorPortal) -> void:
	if _active_interior != null:
		interiors_root.remove_child(_active_interior)
		_active_interior.queue_free()
		_active_interior = null
	exterior_root.visible = true
	exterior_root.process_mode = Node.PROCESS_MODE_INHERIT
	player.global_position = _saved_ext_pos + Vector3(0, 0.4, 0)
	player.velocity = Vector3.ZERO
	hud.show_interact_prompt(false)
	hud.set_location_text("Zone 01: Sakura Harbour (280m)")
