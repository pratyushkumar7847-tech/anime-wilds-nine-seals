extends Node3D

@onready var exterior_root: Node3D = $ExteriorWorld
@onready var interiors_root: Node3D = $InteriorsRoot
@onready var player: PlayerController = $Player
@onready var hud: MobileHUD = $MobileHUD
@onready var sun: DirectionalLight3D = $SunLight
@onready var world_env: WorldEnvironment = $WorldEnvironment
@onready var sakura_petals: GPUParticles3D = $ExteriorWorld/SakuraPetals
@onready var waterfall_mist: GPUParticles3D = get_node_or_null("ExteriorWorld/WaterfallMist")
@onready var player_cam: Camera3D = $Player/CameraPivot/SpringArm3D/Camera3D
@onready var player_spring: SpringArm3D = $Player/CameraPivot/SpringArm3D

var _pending_return_pos: Vector3 = Vector3(-24.0, 2.25, 0.0)
var _pending_return_yaw: float = -PI * 0.5
var _ext_colliders: Array[CollisionShape3D] = []
var _ext_portals: Array[DoorPortal] = []
var _is_transitioning: bool = false
var _exterior_env: Environment = null
var _interior_env: Environment = null
var _vista_backdrop: Node3D = null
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
var _wf_foam_shader: Shader = preload("res://shaders/waterfall_foam.gdshader")
var _cliff_shader: Shader = preload("res://shaders/anime_cliff_triplanar.gdshader")
var _distant_mtn_shader: Shader = preload("res://shaders/anime_distant_mountain.gdshader")
var _foliage_shader: Shader = preload("res://shaders/anime_foliage.gdshader")
var _water_ripple_nor: Texture2D = preload("res://assets/textures/polyhaven/water_ripple_nor_1k.jpg")
var _water_caustic_disp: Texture2D = preload("res://assets/textures/polyhaven/water_caustic_disp_1k.jpg")
var _wf_foam_opacity: Texture2D = preload("res://assets/textures/polyhaven/waterfall_foam_opacity_1k.jpg")
var _wf_foam_streak: Texture2D = preload("res://assets/textures/zone01/tex_waterfall_streaks.png")
var _cliff_rock_tex: Texture2D = preload("res://assets/textures/zone01/tex_cliff_rock.png")
var _cliff_normal_tex: Texture2D = preload("res://assets/textures/zone01/tex_cliff_rock_normal.png")
var _grass_meadow_tex: Texture2D = preload("res://assets/textures/zone01/tex_grass_meadow.png")
var _green_foliage_tex: Texture2D = preload("res://assets/textures/zone01/tex_green_foliage.png")
var _sakura_petal_tex: Texture2D = preload("res://assets/textures/zone01/tex_sakura_petal.png")


func _ready() -> void:
	hud.add_to_group("mobile_hud")
	hud.set_location_text("Zone 01: Sakura Harbour (280m)")
	_exterior_env = world_env.environment
	_build_lightweight_interior_env()
	_build_lightweight_interior_vista()
	_prepare_exterior_collisions_and_shaders()
	_spawn_exterior_door_portals()


func _build_lightweight_interior_env() -> void:
	# Keep the bright sunlit Poly Haven cloud sky visible outside open interior doors/windows!
	# Use flat ambient color (no expensive sky radiance convolution) + no bloom/fog for 45-60 FPS on Android.
	_interior_env = Environment.new()
	if _exterior_env != null and _exterior_env.sky != null:
		_interior_env.background_mode = Environment.BG_SKY
		_interior_env.sky = _exterior_env.sky
	else:
		_interior_env.background_mode = Environment.BG_COLOR
		_interior_env.background_color = Color(0.45, 0.72, 0.94)
	_interior_env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	_interior_env.ambient_light_color = Color(0.98, 0.90, 0.78)
	_interior_env.ambient_light_energy = 1.18
	_interior_env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	_interior_env.tonemap_exposure = 1.04
	_interior_env.glow_enabled = false
	_interior_env.fog_enabled = false


func _build_lightweight_interior_vista() -> void:
	# Super-lightweight (~15 simple unshadowed meshes, 0 collision) scenic exterior harbour vista
	# visible outside open shoji verandas so players NEVER see a black void below the horizon.
	_vista_backdrop = Node3D.new()
	_vista_backdrop.name = "InteriorVistaBackdrop"
	_vista_backdrop.visible = false

	var mat_sea := StandardMaterial3D.new()
	mat_sea.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat_sea.albedo_color = Color(0.059, 0.420, 0.549)

	var mat_hill := StandardMaterial3D.new()
	mat_hill.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat_hill.albedo_color = Color(0.32, 0.62, 0.30)

	var mat_cliff := StandardMaterial3D.new()
	mat_cliff.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat_cliff.albedo_color = Color(0.369, 0.420, 0.455)

	var mat_sakura := StandardMaterial3D.new()
	mat_sakura.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat_sakura.albedo_color = Color(0.98, 0.70, 0.82)

	var mat_shrine := StandardMaterial3D.new()
	mat_shrine.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat_shrine.albedo_color = Color(0.76, 0.22, 0.18)

	var sea := MeshInstance3D.new()
	var sm := CylinderMesh.new()
	sm.top_radius = 165.0
	sm.bottom_radius = 165.0
	sm.height = 0.4
	sm.radial_segments = 16
	sea.mesh = sm
	sea.material_override = mat_sea
	sea.position = Vector3(0.0, -13.0, 0.0)
	sea.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_vista_backdrop.add_child(sea)

	# Distant coastal hills & sakura clusters framing the East (+X) and North (-Z) open verandas
	var hill_specs := [
		[Vector3(68.0, -4.0, -52.0), Vector3(44.0, 22.0, 34.0), mat_hill],
		[Vector3(88.0, -2.0, 22.0), Vector3(38.0, 24.0, 42.0), mat_cliff],
		[Vector3(-18.0, -1.0, -78.0), Vector3(68.0, 28.0, 32.0), mat_hill],
		[Vector3(-68.0, 0.0, -56.0), Vector3(42.0, 26.0, 36.0), mat_cliff],
		[Vector3(38.0, -7.5, -24.0), Vector3(22.0, 12.0, 18.0), mat_cliff],
		[Vector3(38.0, -1.8, -24.0), Vector3(20.0, 2.2, 16.0), mat_hill],
		[Vector3(34.0, 1.5, -21.0), Vector3(5.5, 4.5, 5.5), mat_sakura],
		[Vector3(42.0, 1.2, -26.0), Vector3(4.5, 3.8, 4.5), mat_shrine],
		[Vector3(24.0, -6.5, 18.0), Vector3(14.0, 7.0, 14.0), mat_hill],
		[Vector3(22.0, -1.5, 16.0), Vector3(5.2, 4.2, 5.2), mat_sakura],
		[Vector3(-24.0, -6.0, -34.0), Vector3(18.0, 8.0, 14.0), mat_hill],
		[Vector3(-20.0, -0.8, -32.0), Vector3(6.0, 4.5, 6.0), mat_sakura],
		[Vector3(-36.0, 1.2, 12.0), Vector3(6.5, 5.0, 6.5), mat_sakura],
	]
	for spec in hill_specs:
		var mi := MeshInstance3D.new()
		var sp := SphereMesh.new()
		sp.radius = 0.5
		sp.height = 1.0
		sp.radial_segments = 10
		sp.rings = 6
		mi.mesh = sp
		mi.material_override = spec[2]
		mi.position = spec[0]
		mi.scale = spec[1]
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_vista_backdrop.add_child(mi)

	interiors_root.add_child(_vista_backdrop)


func _prepare_exterior_collisions_and_shaders() -> void:
	var ext_model := exterior_root.get_node_or_null("Zone01Map")
	if ext_model == null:
		return

	# Shared Mobile-safe ShaderMaterials (reused across meshes to minimize Android GPU pipeline switches)
	var cliff_mat := ShaderMaterial.new()
	cliff_mat.shader = _cliff_shader
	cliff_mat.set_shader_parameter("rock_albedo_tex", _cliff_rock_tex)
	cliff_mat.set_shader_parameter("rock_normal_tex", _cliff_normal_tex)
	cliff_mat.set_shader_parameter("grass_albedo_tex", _grass_meadow_tex)

	var distant_coastal_mat := ShaderMaterial.new()
	distant_coastal_mat.shader = _distant_mtn_shader
	distant_coastal_mat.set_shader_parameter("base_blue", Color(0.49, 0.65, 0.78))
	distant_coastal_mat.set_shader_parameter("shadow_blue", Color(0.37, 0.52, 0.66))
	distant_coastal_mat.set_shader_parameter("height_ref", 75.0)
	distant_coastal_mat.set_shader_parameter("mist_strength", 0.78)

	var distant_far_mat := ShaderMaterial.new()
	distant_far_mat.shader = _distant_mtn_shader
	distant_far_mat.set_shader_parameter("base_blue", Color(0.541, 0.698, 0.808)) # #8AB2CE
	distant_far_mat.set_shader_parameter("shadow_blue", Color(0.45, 0.61, 0.74))
	distant_far_mat.set_shader_parameter("height_ref", 115.0)
	distant_far_mat.set_shader_parameter("mist_strength", 0.88)

	var green_foliage_mat := ShaderMaterial.new()
	green_foliage_mat.shader = _foliage_shader
	green_foliage_mat.set_shader_parameter("leaf_tex", _green_foliage_tex)
	green_foliage_mat.set_shader_parameter("highlight_col", Color(0.498, 0.722, 0.259)) # #7FB842
	green_foliage_mat.set_shader_parameter("shadow_col", Color(0.176, 0.369, 0.220))    # #2D5E38
	green_foliage_mat.set_shader_parameter("rim_strength", 0.14)

	var sakura_foliage_mat := ShaderMaterial.new()
	sakura_foliage_mat.shader = _foliage_shader
	sakura_foliage_mat.set_shader_parameter("leaf_tex", _sakura_petal_tex)
	sakura_foliage_mat.set_shader_parameter("highlight_col", Color(0.973, 0.769, 0.855)) # #F8C4DA
	sakura_foliage_mat.set_shader_parameter("shadow_col", Color(0.776, 0.471, 0.635))    # #C678A2
	sakura_foliage_mat.set_shader_parameter("rim_strength", 0.18)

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
			wf.set_shader_parameter("foam_streak_tex", _wf_foam_streak)
			wf.set_shader_parameter("foam_opacity_tex", _wf_foam_opacity)
			mi.material_override = wf
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			continue
		elif "waterfall_foam" in nm or "waterfall_mist" in nm:
			var fm := ShaderMaterial.new()
			fm.shader = _wf_foam_shader
			fm.set_shader_parameter("foam_opacity_tex", _wf_foam_opacity)
			mi.material_override = fm
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			continue
		# Distant horizon mountains/islands: lightweight unshaded cool blue-mist gradient, no collision or shadows
		if "distant" in nm:
			mi.material_override = distant_far_mat if "horizon" in nm else distant_coastal_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			continue
		# Foliage canopies: two-tone anime foliage shader, skip heavy trimesh collision
		if "canopy" in nm or "needles" in nm:
			if "sakura" in nm:
				mi.material_override = sakura_foliage_mat
			elif "pine" in nm or "needles" in nm:
				mi.material_override = green_foliage_mat
			continue
		if "lantern" in nm or "shide" in nm or "shimenawa" in nm or "brass" in nm or "planter" in nm:
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			continue
		# Near cliffs, sea cave arch, small boulders & terrain rock surfaces -> Triplanar Slope-Grass Cliff Shader
		if "cliff_massif" in nm or "seacave_cliffarch" in nm:
			mi.material_override = cliff_mat
		elif "small_boulder" in nm:
			mi.material_override = cliff_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif "terrain_280m" in nm and mi.mesh != null:
			for s_idx in range(mi.mesh.get_surface_count()):
				var smat := mi.mesh.surface_get_material(s_idx)
				if smat != null and "cliff" in smat.resource_name.to_lower():
					mi.set_surface_override_material(s_idx, cliff_mat)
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


func _add_box_collider(body: StaticBody3D, center: Vector3, size: Vector3) -> void:
	var cs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = size
	cs.shape = box
	cs.position = center
	body.add_child(cs)


func _add_interior_safety_colliders(inst: Node3D, key: String) -> void:
	# 100% solid StaticBody3D / BoxShape3D floor slabs under every room, wing, veranda, mezzanine,
	# plus perimeter wall & railing colliders so the player can NEVER fall through floors or edges.
	var body := StaticBody3D.new()
	body.name = "InteriorSafetyBoxes"

	match key:
		"Cliff_Shrine_Interior":
			# Room [-7.5..7.5] x Z[-6.5..6.5], plus back veranda Z[-8.85..-6.5] & right veranda X[7.5..9.85]
			_add_box_collider(body, Vector3(1.1, -0.45, -1.2), Vector3(19.6, 0.90, 16.8))
			_add_box_collider(body, Vector3(-7.7, 1.5, -1.2), Vector3(0.4, 3.2, 16.0))
			_add_box_collider(body, Vector3(9.85, 1.5, -1.2), Vector3(0.4, 3.2, 16.0))
			_add_box_collider(body, Vector3(1.1, 1.5, -8.85), Vector3(18.0, 3.2, 0.4))
			_add_box_collider(body, Vector3(-4.5, 1.5, 6.65), Vector3(6.6, 3.2, 0.4))
			_add_box_collider(body, Vector3(4.5, 1.5, 6.65), Vector3(6.6, 3.2, 0.4))
			_add_box_collider(body, Vector3(8.7, 1.5, 6.45), Vector3(2.6, 3.2, 0.4))
		"Sect_Council_Hall":
			# Room [-9..9] x Z[-7.5..7.5], plus left front veranda X[-11.35..-9] & right veranda X[9..11.35]
			_add_box_collider(body, Vector3(0.0, -0.45, 0.0), Vector3(24.0, 0.90, 16.4))
			_add_box_collider(body, Vector3(-11.35, 1.5, 3.8), Vector3(0.4, 3.2, 7.6))
			_add_box_collider(body, Vector3(-9.15, 1.5, -4.4), Vector3(0.4, 3.2, 6.8))
			_add_box_collider(body, Vector3(-10.2, 1.5, 0.8), Vector3(2.5, 3.2, 0.4))
			_add_box_collider(body, Vector3(-10.2, 1.5, 6.8), Vector3(2.5, 3.2, 0.4))
			_add_box_collider(body, Vector3(11.35, 1.5, 0.0), Vector3(0.4, 3.2, 15.6))
			_add_box_collider(body, Vector3(0.0, 1.5, -7.65), Vector3(23.0, 3.2, 0.4))
			_add_box_collider(body, Vector3(-5.4, 1.5, 7.65), Vector3(8.0, 3.2, 0.4))
			_add_box_collider(body, Vector3(5.4, 1.5, 7.65), Vector3(8.0, 3.2, 0.4))
			# 2nd-floor Mezzanine Gallery slab (top at y=4.89) + guard rails (open at X in [-7.8, -5.8] stair top)
			_add_box_collider(body, Vector3(0.0, 4.74, -6.15), Vector3(18.0, 0.30, 2.8))
			_add_box_collider(body, Vector3(1.5, 5.75, -4.86), Vector3(14.6, 1.8, 0.25))
			_add_box_collider(body, Vector3(-8.4, 5.75, -4.86), Vector3(1.2, 1.8, 0.25))
			_add_box_collider(body, Vector3(-8.95, 5.75, -6.15), Vector3(0.3, 1.8, 2.8))
			_add_box_collider(body, Vector3(8.95, 5.75, -6.15), Vector3(0.3, 1.8, 2.8))
		"Sect_Private_Study":
			# Room [-6.5..6.5] x Z[-5.5..5.5], plus right veranda X[6.5..8.85]
			_add_box_collider(body, Vector3(1.15, -0.45, 0.0), Vector3(16.8, 0.90, 12.6))
			_add_box_collider(body, Vector3(-6.65, 1.5, 0.0), Vector3(0.4, 3.2, 12.0))
			_add_box_collider(body, Vector3(8.85, 1.5, 0.0), Vector3(0.4, 3.2, 12.0))
			_add_box_collider(body, Vector3(1.15, 1.5, -5.65), Vector3(16.2, 3.2, 0.4))
			_add_box_collider(body, Vector3(-3.9, 1.5, 5.65), Vector3(5.6, 3.2, 0.4))
			_add_box_collider(body, Vector3(3.9, 1.5, 5.65), Vector3(5.6, 3.2, 0.4))
			_add_box_collider(body, Vector3(7.65, 1.5, 4.55), Vector3(2.6, 3.2, 0.4))
			_add_box_collider(body, Vector3(7.65, 1.5, -3.55), Vector3(2.6, 3.2, 0.4))
		"Tavern_Interior":
			# Room [-8.2..8.2] x Z[-6.7..6.7], plus back veranda Z[-9.05..-6.7] & right veranda X[8.2..10.55]
			_add_box_collider(body, Vector3(1.1, -0.45, -1.1), Vector3(20.4, 0.90, 17.4))
			_add_box_collider(body, Vector3(-8.35, 1.5, -1.1), Vector3(0.4, 3.2, 16.6))
			_add_box_collider(body, Vector3(10.55, 1.5, -1.1), Vector3(0.4, 3.2, 16.6))
			_add_box_collider(body, Vector3(1.1, 1.5, -9.05), Vector3(19.6, 3.2, 0.4))
			_add_box_collider(body, Vector3(-4.9, 1.5, 6.85), Vector3(6.8, 3.2, 0.4))
			_add_box_collider(body, Vector3(4.9, 1.5, 6.85), Vector3(6.8, 3.2, 0.4))
			_add_box_collider(body, Vector3(-2.1, 1.5, -7.85), Vector3(0.4, 3.2, 2.5))
			_add_box_collider(body, Vector3(9.35, 1.5, 5.3), Vector3(2.6, 3.2, 0.4))
			# 2nd-floor Mezzanine Loft slabs (with stairwell opening at X[-7.7..-5.9], Z[-5.4..-1.4])
			_add_box_collider(body, Vector3(-4.7, 3.76, 0.0), Vector3(2.4, 0.28, 13.4))
			_add_box_collider(body, Vector3(-7.0, 3.76, 2.6), Vector3(2.4, 0.28, 8.0))
			_add_box_collider(body, Vector3(-7.0, 3.76, -6.0), Vector3(2.4, 0.28, 1.4))
			_add_box_collider(body, Vector3(-3.55, 4.75, 0.0), Vector3(0.25, 1.8, 13.4))
			_add_box_collider(body, Vector3(-5.9, 4.75, -3.4), Vector3(0.25, 1.8, 4.0))
			_add_box_collider(body, Vector3(-7.0, 4.75, -1.4), Vector3(2.2, 1.8, 0.25))
		"Indoor_Dojo":
			_add_box_collider(body, Vector3(0.0, -0.45, 0.0), Vector3(17.6, 0.90, 15.6))
			_add_box_collider(body, Vector3(-8.15, 1.5, 0.0), Vector3(0.4, 3.2, 15.0))
			_add_box_collider(body, Vector3(8.15, 1.5, 0.0), Vector3(0.4, 3.2, 15.0))
			_add_box_collider(body, Vector3(0.0, 1.5, -7.15), Vector3(16.6, 3.2, 0.4))
			_add_box_collider(body, Vector3(-4.8, 1.5, 7.15), Vector3(6.8, 3.2, 0.4))
			_add_box_collider(body, Vector3(4.8, 1.5, 7.15), Vector3(6.8, 3.2, 0.4))
		"Warrior_Dormitory":
			# Room [-7.5..7.5] x Z[-6.5..6.5], plus right veranda X[7.5..9.85]
			_add_box_collider(body, Vector3(1.15, -0.45, 0.0), Vector3(18.8, 0.90, 14.4))
			_add_box_collider(body, Vector3(-7.65, 1.5, 0.0), Vector3(0.4, 3.2, 13.8))
			_add_box_collider(body, Vector3(9.85, 1.5, 0.0), Vector3(0.4, 3.2, 13.8))
			_add_box_collider(body, Vector3(1.15, 1.5, -6.65), Vector3(18.2, 3.2, 0.4))
			_add_box_collider(body, Vector3(-4.5, 1.5, 6.65), Vector3(6.4, 3.2, 0.4))
			_add_box_collider(body, Vector3(4.5, 1.5, 6.65), Vector3(6.4, 3.2, 0.4))
			_add_box_collider(body, Vector3(8.7, 1.5, 5.7), Vector3(2.6, 3.2, 0.4))
			_add_box_collider(body, Vector3(8.7, 1.5, -6.1), Vector3(2.6, 3.2, 0.4))
		"Hero_Home_Interior":
			# Room [-5.5..5.5] x Z[-4.75..4.75], plus back veranda Z[-7.10..-4.75]
			_add_box_collider(body, Vector3(0.0, -0.45, -1.1), Vector3(12.4, 0.90, 13.2))
			_add_box_collider(body, Vector3(-5.65, 1.5, -1.1), Vector3(0.4, 3.2, 12.6))
			_add_box_collider(body, Vector3(5.65, 1.5, -1.1), Vector3(0.4, 3.2, 12.6))
			_add_box_collider(body, Vector3(0.0, 1.5, -7.10), Vector3(11.6, 3.2, 0.4))
			_add_box_collider(body, Vector3(-3.4, 1.5, 4.90), Vector3(4.6, 3.2, 0.4))
			_add_box_collider(body, Vector3(3.4, 1.5, 4.90), Vector3(4.6, 3.2, 0.4))

	inst.add_child(body)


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
	inst.name = key
	for node in inst.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		var nm := mi.name.to_lower()
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if "rampcol" in nm:
			mi.create_trimesh_collision()
			mi.visible = false
		elif "lantern" in nm or "glow" in nm or "noren" in nm or "gold" in nm or "rune" in nm or "tatami" in nm or "canopy" in nm:
			continue
		else:
			mi.create_trimesh_collision()

	# Add guaranteed solid BoxShape3D floor slabs, veranda slabs, mezzanine slabs & perimeter railings
	_add_interior_safety_colliders(inst, key)

	# Single lightweight unshadowed warm interior fill light (paired with _interior_env ambient)
	var ilight := OmniLight3D.new()
	ilight.light_color = Color(1.0, 0.91, 0.75)
	ilight.light_energy = 1.55
	ilight.omni_range = 20.0
	ilight.omni_attenuation = 1.10
	ilight.shadow_enabled = false
	ilight.position = Vector3(0.0, 4.2, 0.0)
	inst.add_child(ilight)

	var exit_z: float = _interior_half_depths.get(key, 6.5)

	# 3-in-1 Connected Mansion Interior Links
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
			inst.add_child(_make_interior_door(
				"Indoor_Dojo", "Dojo Wing",
				Vector3(-8.9, 0.0, 0.0), 90.0, 2.4, 2.7, "shoji", false,
				Vector3.ZERO, 0.0
			))
			inst.add_child(_make_interior_door(
				"Sect_Private_Study", "Private Study",
				Vector3(8.9, 0.0, 0.0), -90.0, 2.4, 2.7, "shoji", false,
				Vector3.ZERO, 0.0
			))

	interiors_root.add_child(inst)
	_interior_cache[key] = inst
	return inst


func _spawn_exterior_door_portals() -> void:
	# Exterior front entrances (synced with spaced Zone 01 buildings)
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
			Vector3(-20.40, 2.25, -16.50), 90.0,
			Vector3(-17.80, 2.25, -16.50), 2.65, 2.65, "shoji"
		],
		[
			"Warrior_Dormitory", "Village Inn / Dorm",
			Vector3(-52.26, 3.02, -24.75), 0.0,
			Vector3(-52.26, 3.10, -21.50), 2.10, 2.25, "shoji"
		],
		[
			"Hero_Home_Interior", "Hero Home",
			Vector3(-21.90, 2.15, 11.70), 90.0,
			Vector3(-18.80, 1.85, 11.70), 2.10, 2.25, "shoji"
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

	# Disable heavy exterior meshes, colliders, particles & 2048px shadows for 45-60 FPS on mobile
	_set_exterior_colliders_enabled(false)
	for gp in [sakura_petals, waterfall_mist]:
		if gp:
			gp.emitting = false
			gp.visible = false
	exterior_root.visible = false
	exterior_root.process_mode = Node.PROCESS_MODE_DISABLED

	if sun:
		sun.visible = false
		sun.shadow_enabled = false
	if _interior_env:
		world_env.environment = _interior_env
	if _vista_backdrop:
		_vista_backdrop.visible = true
	get_viewport().msaa_3d = Viewport.MSAA_DISABLED
	if player_cam:
		player_cam.far = 200.0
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

	if _vista_backdrop:
		_vista_backdrop.visible = false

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
		player_cam.far = 750.0
	if player_spring:
		player_spring.spring_length = 6.2
	for gp in [sakura_petals, waterfall_mist]:
		if gp:
			gp.visible = true
			gp.emitting = true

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
