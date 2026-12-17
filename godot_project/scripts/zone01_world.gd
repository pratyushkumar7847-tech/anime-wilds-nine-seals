extends Node3D

@onready var exterior_root: Node3D = $ExteriorWorld
@onready var player: PlayerController = $Player
@onready var hud: MobileHUD = $MobileHUD
@onready var sun: DirectionalLight3D = $SunLight
@onready var world_env: WorldEnvironment = $WorldEnvironment

var _ext_doors: Array[DoorPortal] = []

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
	_prepare_exterior_collisions_and_shaders()
	_spawn_walkin_doors()
	_spawn_live_interior_lights()


func _should_disable_shadows(nm: String) -> bool:
	return (
		"water_ref" in nm
		or "waterfall_ref" in nm
		or "waterfall_foam" in nm
		or "waterfall_mist" in nm
		or "distant" in nm
		or "small_boulder" in nm
		or "lantern" in nm
		or "shide" in nm
		or "shimenawa" in nm
		or "brass" in nm
		or "planter" in nm
		or "noren" in nm
		or "doorrecess" in nm
		or "sail" in nm
		or "mast" in nm
		or "runes" in nm
		or nm.begins_with("livehero_")
		or nm.begins_with("livedorm_")
		or nm.begins_with("livetavern_")
		or nm.begins_with("liveshrine_")
		or nm.begins_with("livemansion_")
	)


func _needs_collision(nm: String) -> bool:
	if (
		"water_ref" in nm
		or "waterfall_ref" in nm
		or "waterfall_foam" in nm
		or "waterfall_mist" in nm
		or "distant" in nm
		or "canopy" in nm
		or "needles" in nm
		or "lantern" in nm
		or "shide" in nm
		or "shimenawa" in nm
		or "brass" in nm
		or "planter" in nm
		or "noren" in nm
		or "sail" in nm
		or "runes" in nm
		or "doorrecess" in nm
	):
		return false
	return true


func _prepare_exterior_collisions_and_shaders() -> void:
	var ext_model := exterior_root.get_node_or_null("Zone01Map") as Node3D
	if ext_model == null:
		return

	# Shared Mobile-safe ShaderMaterials (reused across batches to minimize GPU pipeline switches)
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

	var ocean_mat := ShaderMaterial.new()
	ocean_mat.shader = _ocean_shader
	ocean_mat.set_shader_parameter("ripple_normal_tex", _water_ripple_nor)
	ocean_mat.set_shader_parameter("caustic_tex", _water_caustic_disp)

	var wf_mat := ShaderMaterial.new()
	wf_mat.shader = _wf_shader
	wf_mat.set_shader_parameter("foam_streak_tex", _wf_foam_streak)
	wf_mat.set_shader_parameter("foam_opacity_tex", _wf_foam_opacity)

	var foam_mat := ShaderMaterial.new()
	foam_mat.shader = _wf_foam_shader
	foam_mat.set_shader_parameter("foam_opacity_tex", _wf_foam_opacity)

	var batches: Dictionary = {}

	for node in ext_model.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		var nm := mi.name.to_lower()

		# Hide static GLB door placeholders (DoorPortal provides animated walk-in 3D doors)
		if nm.begins_with("portaldoor_"):
			mi.visible = false
			continue

		if "rampcol" in nm:
			mi.create_trimesh_collision()
			mi.visible = false
			continue

		# Assign live shaders & Android-friendly shadow settings
		if "water_ref" in nm:
			mi.material_override = ocean_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			continue
		elif "waterfall_ref" in nm:
			mi.material_override = wf_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			continue
		elif "waterfall_foam" in nm or "waterfall_mist" in nm:
			mi.material_override = foam_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			continue
		elif "distant" in nm:
			mi.material_override = distant_far_mat if "horizon" in nm else distant_coastal_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif "canopy" in nm or "needles" in nm:
			if "sakura" in nm:
				mi.material_override = sakura_foliage_mat
			elif "pine" in nm or "needles" in nm:
				mi.material_override = green_foliage_mat
		elif "cliff_massif" in nm or "seacave_cliffarch" in nm or "small_boulder" in nm:
			mi.material_override = cliff_mat
		elif "terrain_280m" in nm and mi.mesh != null:
			for s_idx in range(mi.mesh.get_surface_count()):
				var smat := mi.mesh.surface_get_material(s_idx)
				if smat != null and "cliff" in smat.resource_name.to_lower():
					mi.set_surface_override_material(s_idx, cliff_mat)

		if _should_disable_shadows(nm):
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

		var wants_col := _needs_collision(nm)
		var can_batch := (
			mi.mesh != null
			and mi.mesh.get_surface_count() == 1
			and not ("terrain_280m" in nm)
		)
		if not can_batch:
			if wants_col:
				mi.create_trimesh_collision()
			continue

		var mat_id: int = mi.material_override.get_rid().get_id() if mi.material_override != null else 0
		var bkey: String = "%d_%d_%d" % [mi.mesh.get_rid().get_id(), mat_id, int(mi.cast_shadow)]
		if not batches.has(bkey):
			batches[bkey] = []
		batches[bkey].append({"mi": mi, "needs_col": wants_col})

	# Convert every repeated mesh group (>= 2 instances) into a single MultiMeshInstance3D to slash draw calls!
	var ext_inv: Transform3D = ext_model.global_transform.affine_inverse()
	var mm_root := Node3D.new()
	mm_root.name = "BatchedMultiMeshes"
	ext_model.add_child(mm_root)

	var col_root := Node3D.new()
	col_root.name = "BatchedColliders"
	ext_model.add_child(col_root)

	var shape_cache: Dictionary = {}
	for bkey in batches:
		var items: Array = batches[bkey]
		if items.size() < 2:
			var single_mi := items[0]["mi"] as MeshInstance3D
			if items[0]["needs_col"]:
				single_mi.create_trimesh_collision()
			continue

		var sample_mi := items[0]["mi"] as MeshInstance3D
		var mesh_res: Mesh = sample_mi.mesh
		var mesh_id: int = mesh_res.get_rid().get_id()

		var mmi := MultiMeshInstance3D.new()
		mmi.name = "MM_" + sample_mi.name
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = mesh_res
		mm.instance_count = items.size()
		mmi.multimesh = mm
		mmi.material_override = sample_mi.material_override
		mmi.cast_shadow = sample_mi.cast_shadow

		var shared_shape: ConcavePolygonShape3D = null
		for i in range(items.size()):
			var item_mi := items[i]["mi"] as MeshInstance3D
			var rel_xform: Transform3D = ext_inv * item_mi.global_transform
			mm.set_instance_transform(i, rel_xform)
			if items[i]["needs_col"]:
				if shared_shape == null:
					if shape_cache.has(mesh_id):
						shared_shape = shape_cache[mesh_id] as ConcavePolygonShape3D
					else:
						shared_shape = mesh_res.create_trimesh_shape()
						shape_cache[mesh_id] = shared_shape
				var sb := StaticBody3D.new()
				var cs := CollisionShape3D.new()
				cs.shape = shared_shape
				sb.transform = rel_xform
				sb.add_child(cs)
				col_root.add_child(sb)
			if item_mi.get_parent() != null:
				item_mi.get_parent().remove_child(item_mi)
			item_mi.queue_free()

		mm_root.add_child(mmi)


func _spawn_walkin_doors() -> void:
	# 5 seamless walk-in physical doors aligned with live exterior building openings (no teleport!)
	var door_defs := [
		[Vector3(31.25, 7.80, -10.93), -48.0, 2.55, 2.75, "shoji"],
		[Vector3(-86.70, 12.60, -9.50), 90.0, 2.65, 2.85, "wood"],
		[Vector3(-20.40, 2.25, -16.50), 90.0, 2.65, 2.65, "shoji"],
		[Vector3(-52.26, 3.02, -24.75), 0.0, 2.10, 2.25, "shoji"],
		[Vector3(-21.90, 2.15, 11.70), 90.0, 2.10, 2.25, "shoji"],
	]
	_ext_doors.clear()
	for ddef in door_defs:
		var door := DoorPortal.new()
		door.position = ddef[0]
		door.rotation_degrees.y = ddef[1]
		door.door_width = ddef[2]
		door.door_height = ddef[3]
		door.door_style = ddef[4]
		exterior_root.add_child(door)
		_ext_doors.append(door)


func _spawn_live_interior_lights() -> void:
	# Distance-faded unshadowed warm fill lights inside each live interior so approaching/entering feels cozy at 0 far cost
	var light_positions := [
		Vector3(33.42, 10.60, -12.88),  # Cliff Shrine
		Vector3(-92.50, 15.80, -9.50),  # Sect Council Hall
		Vector3(-95.00, 14.90, 3.50),   # Sect Dojo Wing
		Vector3(-25.00, 5.15, -16.50),  # Tea House Tavern
		Vector3(-25.00, 4.35, 10.50),   # Hero Home
		Vector3(-51.00, 5.34, -28.00),  # Warrior Dormitory
	]
	for pos in light_positions:
		var ilight := OmniLight3D.new()
		ilight.light_color = Color(1.0, 0.90, 0.72)
		ilight.light_energy = 1.45
		ilight.omni_range = 12.0
		ilight.omni_attenuation = 1.15
		ilight.shadow_enabled = false
		ilight.distance_fade_enabled = true
		ilight.distance_fade_begin = 22.0
		ilight.distance_fade_length = 8.0
		ilight.position = pos
		exterior_root.add_child(ilight)
