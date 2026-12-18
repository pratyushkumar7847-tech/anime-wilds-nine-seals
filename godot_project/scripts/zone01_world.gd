extends Node3D

@onready var exterior_root: Node3D = $ExteriorWorld
@onready var player: PlayerController = $Player
@onready var hud: MobileHUD = $MobileHUD
@onready var sun: DirectionalLight3D = $SunLight
@onready var world_env: WorldEnvironment = $WorldEnvironment

const WINDOW_PROXIMITY_MAX_DIST := 2.2
const COMPANION_BUILDING_ID := "Village_House_14"
const COMPANION_FUTON_LOCAL := Vector3(-2.343, 3.92, -0.406)
const COMPANION_DOOR_MARKER_COLOR := Color(1.0, 0.80, 0.40, 1.0)
const FUTON_SLEEP_MAX_DIST := 2.2
const FUTON_SLEEP_MAX_DY := 1.6
const FUTON_1F_BUILDINGS := ["Village_House_05", "Village_House_10", "Village_House_13"]

var _ext_doors: Array[DoorPortal] = []
var _building_doors: Dictionary = {}
var _building_windows: Dictionary = {}
var _interior_roots: Dictionary = {}
var _door_near: Dictionary = {}
var _inside_counts: Dictionary = {}
var _windows_open: Dictionary = {}
var _foliage_mat_cache: Dictionary = {}
var _interior_mat_cache: Dictionary = {}
var _near_window: WindowShutter = null
var _near_window_bid: String = ""
var _companion_marker: Node3D = null
var _companion_marker_base_y: float = 0.0
var _is_night: bool = false
var _sleep_fading: bool = false
var _sleep_fade_rect: ColorRect = null

var _ocean_shader: Shader = preload("res://shaders/anime_ocean.gdshader")
var _wf_shader: Shader = preload("res://shaders/waterfall.gdshader")
var _wf_foam_shader: Shader = preload("res://shaders/waterfall_foam.gdshader")
var _cliff_shader: Shader = preload("res://shaders/anime_cliff_triplanar.gdshader")
var _ground_grass_shader: Shader = preload("res://shaders/anime_ground_grass.gdshader")
var _distant_mtn_shader: Shader = preload("res://shaders/anime_distant_mountain.gdshader")
var _foliage_shader: Shader = preload("res://shaders/anime_foliage.gdshader")
var _water_ripple_nor: Texture2D = preload("res://assets/textures/polyhaven/water_ripple_nor_1k.jpg")
var _water_caustic_disp: Texture2D = preload("res://assets/textures/polyhaven/water_caustic_disp_1k.jpg")
var _wf_foam_opacity: Texture2D = preload("res://assets/textures/polyhaven/waterfall_foam_opacity_1k.jpg")
var _wf_foam_streak: Texture2D = preload("res://assets/textures/zone01/tex_waterfall_streaks.png")
var _grass_meadow_tex: Texture2D = preload("res://assets/textures/zone01/tex_grass_meadow.png")
var _sand_shore_tex: Texture2D = preload("res://assets/textures/zone01/tex_sand_shore.png")
var _cliff_rock_tex: Texture2D = preload("res://assets/textures/zone01/tex_cliff_rock.png")
var _cliff_rock_nor: Texture2D = preload("res://assets/textures/zone01/tex_cliff_rock_normal.png")
var _green_foliage_tex: Texture2D = preload("res://assets/textures/zone01/tex_green_foliage.png")
var _sakura_petal_tex: Texture2D = preload("res://assets/textures/zone01/tex_sakura_petal.png")


func _ready() -> void:
	hud.add_to_group("mobile_hud")
	hud.set_location_text("Zone 01: Sakura Harbour (280m)")
	hud.window_toggle_pressed.connect(_on_hud_window_toggle_pressed)
	hud.lobby_pressed.connect(_on_hud_lobby_pressed)
	hud.sleep_pressed.connect(_on_hud_sleep_pressed)
	_build_sleep_fade_overlay()
	_prepare_exterior_collisions_and_shaders()
	_spawn_buildings_doors_windows_and_zones()
	_spawn_ai_companion_and_door_marker()
	_spawn_mansion_royal_lift()
	_spawn_jinzhou_atmosphere()
	_apply_wuwa_rocks()


func _spawn_ai_companion_and_door_marker() -> void:
	var inode := _interior_roots.get(COMPANION_BUILDING_ID, null) as Node3D
	if inode != null:
		var comp := AiCompanion.new()
		comp.name = "AiCompanion"
		inode.add_child(comp)
		# 2F bedroom futon inside Interior_Village_House_14 (enlarged v25 house-local Godot coords:
		# scaled futon centre x/z = -2.343/-0.406, resting on futon top = 2F floor 3.65 + 0.27).
		comp.position = COMPANION_FUTON_LOCAL
		comp.rotation_degrees.y = -90.0
		comp.setup_player(player)
		comp.add_to_group("ai_companion")
		if not inode.visibility_changed.is_connected(comp.on_interior_visibility_changed):
			inode.visibility_changed.connect(comp.on_interior_visibility_changed)
		comp.on_interior_visibility_changed()
	_spawn_companion_door_marker()


func _spawn_companion_door_marker() -> void:
	var door := _building_doors.get(COMPANION_BUILDING_ID, null) as DoorPortal
	if door == null:
		return
	var marker := Node3D.new()
	marker.name = "CompanionDoorMarker"
	marker.add_to_group("companion_door_marker")
	marker.set_meta("building_id", COMPANION_BUILDING_ID)
	exterior_root.add_child(marker)
	var db := door.global_transform.basis
	var tangent := db.x.normalized()
	var outward := db.z.normalized()
	marker.global_position = (
		door.global_position
		+ tangent * (door.door_width * 0.5 + 0.34)
		+ outward * 0.22
		+ Vector3(0.0, door.door_height * 0.72, 0.0)
	)
	_companion_marker = marker
	_companion_marker_base_y = marker.global_position.y
	var mm := StandardMaterial3D.new()
	mm.resource_name = "CompanionDoorMarker_Gold"
	mm.albedo_color = COMPANION_DOOR_MARKER_COLOR
	mm.roughness = 0.34
	mm.metallic = 0.25
	mm.emission_enabled = true
	mm.emission = Color(1.0, 0.66, 0.26, 1.0)
	mm.emission_energy_multiplier = 2.2
	mm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	var core := MeshInstance3D.new()
	core.name = "WarmGoldOrb"
	var sm := SphereMesh.new()
	sm.radius = 0.065
	sm.height = 0.18
	sm.radial_segments = 12
	sm.rings = 6
	core.mesh = sm
	core.material_override = mm
	core.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	core.visibility_range_end = 32.0
	core.visibility_range_end_margin = 3.0
	marker.add_child(core)
	var halo := MeshInstance3D.new()
	halo.name = "WarmGoldHalo"
	var hm := TorusMesh.new()
	hm.inner_radius = 0.095
	hm.outer_radius = 0.125
	hm.rings = 16
	hm.ring_segments = 6
	halo.mesh = hm
	var hmat := mm.duplicate() as StandardMaterial3D
	hmat.resource_name = "CompanionDoorMarker_Halo"
	hmat.albedo_color = Color(1.0, 0.86, 0.54, 0.88)
	hmat.emission_energy_multiplier = 1.5
	halo.material_override = hmat
	halo.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	halo.visibility_range_end = 32.0
	halo.visibility_range_end_margin = 3.0
	halo.rotation_degrees = Vector3(90.0, 0.0, 0.0)
	marker.add_child(halo)


func _process(delta: float) -> void:
	_update_window_proximity()
	_update_futon_proximity()
	if _companion_marker != null:
		var t := Time.get_ticks_msec() * 0.001
		_companion_marker.global_position.y = _companion_marker_base_y + sin(t * 1.6) * 0.045
		_companion_marker.rotation.y += delta * 0.55


func _get_warm_lantern_mat() -> StandardMaterial3D:
	if _interior_mat_cache.has("warm_lantern"):
		return _interior_mat_cache["warm_lantern"] as StandardMaterial3D
	var lmat := StandardMaterial3D.new()
	lmat.resource_name = "WarmAmberLanternGlow"
	lmat.albedo_color = Color(1.0, 0.72, 0.36, 1.0)
	lmat.roughness = 0.58
	lmat.metallic = 0.0
	lmat.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
	lmat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_OPAQUE_ONLY
	lmat.cull_mode = BaseMaterial3D.CULL_DISABLED
	lmat.emission_enabled = true
	lmat.emission = Color(1.0, 0.56, 0.22, 1.0)
	lmat.emission_energy_multiplier = 2.0
	lmat.set_meta("lantern_tint", Color(1.0, 0.56, 0.22, 1.0))
	lmat.set_meta("short_radius_glow", true)
	_interior_mat_cache["warm_lantern"] = lmat
	return lmat


func _apply_warm_lantern_override(mi: MeshInstance3D) -> void:
	if mi.mesh == null:
		return
	for s_idx in range(mi.mesh.get_surface_count()):
		var sm := mi.get_active_material(s_idx) as BaseMaterial3D
		if sm != null and "lantern_glow" in sm.resource_name.to_lower():
			mi.set_surface_override_material(s_idx, _get_warm_lantern_mat())


func _enhance_solid_material(mi: MeshInstance3D, bounce_energy: float, double_sided: bool = true) -> void:
	if mi.mesh == null:
		return
	for s_idx in range(mi.mesh.get_surface_count()):
		var src_mat := mi.get_active_material(s_idx)
		if not (src_mat is BaseMaterial3D):
			continue
		var bmat := src_mat as BaseMaterial3D
		var rname := bmat.resource_name.to_lower()
		if "lantern_glow" in rname:
			mi.set_surface_override_material(s_idx, _get_warm_lantern_mat())
			continue
		if "seal_rune" in rname or "water" in rname or "leaf" in rname or "bush" in rname:
			continue
		var ckey := "%d_%.3f_%d" % [bmat.get_rid().get_id(), bounce_energy, int(double_sided)]
		var out_mat: StandardMaterial3D
		if _interior_mat_cache.has(ckey):
			out_mat = _interior_mat_cache[ckey] as StandardMaterial3D
		else:
			out_mat = bmat.duplicate() as StandardMaterial3D
			out_mat.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
			out_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_OPAQUE_ONLY
			out_mat.cull_mode = BaseMaterial3D.CULL_DISABLED if double_sided else BaseMaterial3D.CULL_BACK
			out_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
			# v31 unified soft anime architecture palette (Ivory Plaster + Honey Cedar + Indigo Roof)
			out_mat.metallic = minf(out_mat.metallic, 0.06)
			if "plaster" in rname:
				out_mat.albedo_color = Color(0.98, 0.96, 0.92, 1.0)
				out_mat.roughness = 0.92
			elif "wood_dark" in rname:
				out_mat.albedo_color = Color(0.76, 0.62, 0.55, 1.0)
				out_mat.roughness = 0.80
			elif "wood" in rname or "timber" in rname or "floor" in rname:
				out_mat.albedo_color = Color(0.92, 0.80, 0.70, 1.0)
				out_mat.roughness = 0.78
			elif "roof" in rname:
				out_mat.albedo_color = Color(0.68, 0.76, 0.92, 1.0)
				out_mat.roughness = 0.62
			else:
				out_mat.roughness = clampf(maxf(out_mat.roughness, 0.82), 0.76, 0.94)
			if bounce_energy > 0.0:
				out_mat.emission_enabled = true
				out_mat.emission_operator = BaseMaterial3D.EMISSION_OP_ADD
				if out_mat.albedo_texture != null:
					out_mat.emission_texture = out_mat.albedo_texture
					out_mat.emission = Color(1.0, 0.92, 0.80)
				else:
					out_mat.emission = out_mat.albedo_color * Color(1.0, 0.92, 0.80)
				out_mat.emission_energy_multiplier = bounce_energy
			out_mat.set_meta("bounce_energy", bounce_energy)
			_interior_mat_cache[ckey] = out_mat
		mi.set_surface_override_material(s_idx, out_mat)


func _on_hud_lobby_pressed() -> void:
	get_tree().change_scene_to_file("res://scenes/HeroLobby.tscn")


func _is_inside_interior(node: Node, stop_root: Node) -> bool:
	var cur := node.get_parent()
	while cur != null and cur != stop_root:
		if cur.name.begins_with("Interior_"):
			return true
		cur = cur.get_parent()
	return false


func _should_disable_shadows(nm: String) -> bool:
	return (
		"water_ref" in nm
		or "waterfall_ref" in nm
		or "waterfall_foam" in nm
		or "waterfall_mist" in nm
		or "distant" in nm
		or "small_boulder" in nm
		or "q_rock" in nm
		or "q_slab" in nm
		or "clifftop" in nm
		or "bush" in nm
		or "grass" in nm
		or nm == "tavern_frame"
		or "lantern" in nm
		or "shide" in nm
		or "shimenawa" in nm
		or "brass" in nm
		or "planter" in nm
		or "noren" in nm
		or "doorrecess" in nm
		or "portaldoor" in nm
		or "sail" in nm
		or "mast" in nm
		or "runes" in nm
		or nm.begins_with("livehero_")
		or nm.begins_with("livedorm_")
		or nm.begins_with("livetavern_")
		or nm.begins_with("liveshrine_")
		or nm.begins_with("livemansion_")
		or nm.begins_with("livehouse_")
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
		or "bush" in nm
		or "grass" in nm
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


func _get_foliage_shader_mat(mi: MeshInstance3D, is_sakura: bool) -> ShaderMaterial:
	var leaf_tex: Texture2D = _sakura_petal_tex if is_sakura else _green_foliage_tex
	if mi.mesh != null and mi.mesh.get_surface_count() > 0:
		var orig_mat := mi.mesh.surface_get_material(0) as BaseMaterial3D
		if orig_mat != null and orig_mat.albedo_texture != null:
			leaf_tex = orig_mat.albedo_texture
	var cache_key := "%s_%d" % ["sakura" if is_sakura else "green", leaf_tex.get_rid().get_id()]
	if _foliage_mat_cache.has(cache_key):
		return _foliage_mat_cache[cache_key] as ShaderMaterial

	var fmat := ShaderMaterial.new()
	fmat.shader = _foliage_shader
	fmat.set_shader_parameter("leaf_tex", leaf_tex)
	if is_sakura:
		fmat.set_shader_parameter("highlight_col", Color(0.985, 0.785, 0.870))
		fmat.set_shader_parameter("shadow_col", Color(0.765, 0.455, 0.625))
		fmat.set_shader_parameter("rim_strength", 0.18)
	else:
		fmat.set_shader_parameter("highlight_col", Color(0.510, 0.740, 0.275))
		fmat.set_shader_parameter("shadow_col", Color(0.185, 0.380, 0.225))
		fmat.set_shader_parameter("rim_strength", 0.14)
	_foliage_mat_cache[cache_key] = fmat
	return fmat


func _small_prop_visibility_range(nm: String) -> float:
	for token in ["planter", "_brass", "lantern", "small_prop", "street_stall", "street_prop", "jar", "barrel", "crate", "basket", "sign", "stylized_bush", "_bush"]:
		if token in nm:
			return 30.0
	return -1.0


func _prepare_exterior_collisions_and_shaders() -> void:
	var ext_model := exterior_root.get_node_or_null("Zone01Map") as Node3D
	if ext_model == null:
		return

	# Shared lightweight mobile ShaderMaterials
	var cliff_mat := ShaderMaterial.new()
	cliff_mat.shader = _cliff_shader
	cliff_mat.set_shader_parameter("grass_albedo_tex", _grass_meadow_tex)
	cliff_mat.set_shader_parameter("rock_albedo_tex", _cliff_rock_tex)
	cliff_mat.set_shader_parameter("rock_normal_tex", _cliff_rock_nor)

	var ground_grass_mat := ShaderMaterial.new()
	ground_grass_mat.shader = _ground_grass_shader
	ground_grass_mat.set_shader_parameter("grass_albedo_tex", _grass_meadow_tex)
	ground_grass_mat.set_shader_parameter("sand_albedo_tex", _sand_shore_tex)
	ground_grass_mat.set_shader_parameter("rock_albedo_tex", _cliff_rock_tex)
	ground_grass_mat.set_shader_parameter("rock_normal_tex", _cliff_rock_nor)

	var distant_coastal_mat := ShaderMaterial.new()
	distant_coastal_mat.shader = _distant_mtn_shader
	distant_coastal_mat.set_shader_parameter("base_blue", Color(0.49, 0.65, 0.78))
	distant_coastal_mat.set_shader_parameter("shadow_blue", Color(0.37, 0.52, 0.66))
	distant_coastal_mat.set_shader_parameter("height_ref", 75.0)
	distant_coastal_mat.set_shader_parameter("mist_strength", 0.78)

	var distant_far_mat := ShaderMaterial.new()
	distant_far_mat.shader = _distant_mtn_shader
	distant_far_mat.set_shader_parameter("base_blue", Color(0.541, 0.698, 0.808))
	distant_far_mat.set_shader_parameter("shadow_blue", Color(0.45, 0.61, 0.74))
	distant_far_mat.set_shader_parameter("height_ref", 115.0)
	distant_far_mat.set_shader_parameter("mist_strength", 0.88)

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

	# Locate and cull all 5 live interior roots by default (visible = false, processing disabled)
	for b in Zone01BuildingData.BUILDINGS:
		var bid: String = b["id"]
		var inode_name: String = b["interior_node"]
		var inode := ext_model.find_child(inode_name, true, false) as Node3D
		if inode != null:
			_interior_roots[bid] = inode
			inode.visible = false
			inode.process_mode = Node.PROCESS_MODE_DISABLED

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
			for ch in mi.get_children():
				if ch is StaticBody3D:
					var sb := ch as StaticBody3D
					sb.collision_layer = 1 | 8
					sb.add_to_group("stair_colliders")
			continue

		# Mobile FPS: cull small decorative props / lanterns / bushes beyond ~30 m
		var prop_vr := _small_prop_visibility_range(nm)
		if prop_vr > 0.0:
			mi.visibility_range_end = prop_vr
			mi.visibility_range_end_margin = 3.0
			mi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_DISABLED

		# Keep interior meshes inside their Interior_* root for culling; disable shadows on all interior meshes
		if _is_inside_interior(mi, ext_model):
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			_enhance_solid_material(mi, 0.09, true)
			if _needs_collision(nm):
				mi.create_trimesh_collision()
			continue

		if nm.begins_with("village_house_"):
			# Rich dark cedar + warm cream plaster (dial back white bounce washout from 0.14 -> 0.045)
			_enhance_solid_material(mi, 0.045, true)
			if mi.material_override == null and mi.mesh != null and mi.mesh.get_surface_count() == 1:
				var ov_v := mi.get_surface_override_material(0)
				if ov_v != null:
					mi.material_override = ov_v
		elif nm.begins_with("tavern_") or nm.begins_with("mansion_") or nm.begins_with("shrine_"):
			_enhance_solid_material(mi, 0.05, true)
			if mi.material_override == null and mi.mesh != null and mi.mesh.get_surface_count() == 1:
				var ov := mi.get_surface_override_material(0)
				if ov != null:
					mi.material_override = ov
		elif "lantern" in nm:
			_apply_warm_lantern_override(mi)
			if mi.material_override == null and mi.mesh != null and mi.mesh.get_surface_count() == 1:
				var ov_l := mi.get_surface_override_material(0)
				if ov_l != null:
					mi.material_override = ov_l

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
		elif "canopy" in nm or "needles" in nm or "stylized_bush" in nm:
			mi.material_override = _get_foliage_shader_mat(mi, "sakura" in nm)
		elif "cliff_massif" in nm or "seacave_cliffarch" in nm or "small_boulder" in nm:
			mi.material_override = cliff_mat
		elif "terrain_280m" in nm and mi.mesh != null:
			for s_idx in range(mi.mesh.get_surface_count()):
				var smat := mi.mesh.surface_get_material(s_idx)
				if smat != null:
					var sname := smat.resource_name.to_lower()
					if "cliff" in sname or "grass" in sname or "sand" in sname:
						mi.set_surface_override_material(s_idx, ground_grass_mat)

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

	# Convert every repeated mesh group (>= 2 instances) into a single MultiMeshInstance3D to slash draw calls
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
		mmi.visibility_range_end = sample_mi.visibility_range_end
		mmi.visibility_range_end_margin = sample_mi.visibility_range_end_margin
		mmi.visibility_range_fade_mode = sample_mi.visibility_range_fade_mode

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


func _spawn_buildings_doors_windows_and_zones() -> void:
	_ext_doors.clear()
	_building_doors.clear()
	_building_windows.clear()
	_door_near.clear()
	_inside_counts.clear()
	_windows_open.clear()

	for b in Zone01BuildingData.BUILDINGS:
		var bid: String = b["id"]
		_door_near[bid] = false
		_inside_counts[bid] = 0
		_windows_open[bid] = false

		# 1. Proximity physical 3D Door
		var dspec: Dictionary = b["door"]
		var door := DoorPortal.new()
		door.name = "DoorPortal_" + bid
		door.building_id = bid
		door.position = dspec["pos"]
		door.rotation_degrees.y = dspec["rot_y"]
		door.door_width = dspec["w"]
		door.door_height = dspec["h"]
		door.door_style = dspec["style"]
		door.proximity_changed.connect(_on_door_proximity_changed)
		exterior_root.add_child(door)
		_ext_doors.append(door)
		_building_doors[bid] = door

		# 2. Movable opaque WindowShutters (closed by default, openable ONLY inside)
		var wins: Array = []
		var wlist: Array = b["windows"]
		for wi in range(wlist.size()):
			var wspec: Dictionary = wlist[wi]
			var win := WindowShutter.new()
			win.name = "WindowShutter_%s_%02d" % [bid, wi + 1]
			win.building_id = bid
			win.position = wspec["pos"]
			win.rotation_degrees.y = wspec["rot_y"]
			win.window_width = wspec["w"]
			win.window_height = wspec["h"]
			win.window_style = wspec["style"]
			win.window_tapped.connect(_on_window_tapped.bind(win))
			exterior_root.add_child(win)
			wins.append(win)
		_building_windows[bid] = wins

		# 3. Inside-building Area3D footprint so interior stays visible & windows unlock while inside
		var area := Area3D.new()
		area.name = "InsideZone_" + bid
		area.monitoring = true
		area.monitorable = false
		var boxes: Array = b["boxes"]
		for box_spec in boxes:
			var cs := CollisionShape3D.new()
			var bshape := BoxShape3D.new()
			bshape.size = box_spec["size"]
			cs.shape = bshape
			cs.position = box_spec["pos"]
			cs.rotation_degrees.y = box_spec["rot_y"]
			area.add_child(cs)
		area.body_entered.connect(_on_inside_zone_body_entered.bind(bid))
		area.body_exited.connect(_on_inside_zone_body_exited.bind(bid))
		exterior_root.add_child(area)


func _on_door_proximity_changed(bid: String, near: bool) -> void:
	if bid.is_empty():
		return
	_door_near[bid] = near
	_sync_building_state(bid)


func _on_inside_zone_body_entered(body: Node3D, bid: String) -> void:
	if body is PlayerController:
		_inside_counts[bid] = int(_inside_counts.get(bid, 0)) + 1
		_sync_building_state(bid)


func _on_inside_zone_body_exited(body: Node3D, bid: String) -> void:
	if body is PlayerController:
		_inside_counts[bid] = maxi(0, int(_inside_counts.get(bid, 0)) - 1)
		_sync_building_state(bid)


func _on_window_tapped(bid: String, win: WindowShutter = null) -> void:
	if int(_inside_counts.get(bid, 0)) <= 0 or win == null or player == null:
		return
	var ref_pos := player.global_position + Vector3(0.0, 1.0, 0.0)
	if _distance_to_window(win, ref_pos) > WINDOW_PROXIMITY_MAX_DIST:
		return
	win.set_open(not win.is_open())
	_update_window_proximity()


func _on_hud_window_toggle_pressed() -> void:
	var active_bid := get_active_inside_building_id()
	if active_bid.is_empty():
		return
	_update_window_proximity()
	if _near_window != null and _near_window_bid == active_bid:
		_near_window.set_open(not _near_window.is_open())
		_update_window_proximity()


func set_building_windows_open(bid: String, open_flag: bool) -> void:
	# Windows can ONLY be opened while inside that building; closing is always allowed
	if open_flag and int(_inside_counts.get(bid, 0)) <= 0:
		return
	_windows_open[bid] = open_flag
	var wins: Array = _building_windows.get(bid, [])
	for w in wins:
		(w as WindowShutter).set_open(open_flag)
	_update_window_proximity()


func set_building_inside_state(bid: String, inside: bool) -> void:
	_inside_counts[bid] = 1 if inside else 0
	_sync_building_state(bid)


func get_active_inside_building_id() -> String:
	for bid in _inside_counts:
		if int(_inside_counts[bid]) > 0:
			return bid
	return ""


func get_near_window() -> WindowShutter:
	return _near_window


func get_window_proximity_radius() -> float:
	return WINDOW_PROXIMITY_MAX_DIST


func _distance_to_window(win: WindowShutter, from_pos: Vector3) -> float:
	var local_p := win.global_transform.affine_inverse() * from_pos
	var half_span := maxf(0.0, win.window_width * 0.5 - 0.35)
	var clamped := Vector3(
		clampf(local_p.x, -half_span, half_span),
		clampf(local_p.y, 0.0, win.window_height),
		0.0
	)
	return (win.global_transform * clamped).distance_to(from_pos)


func _update_window_proximity() -> void:
	var active_bid := get_active_inside_building_id()
	if active_bid.is_empty() or player == null:
		_near_window = null
		_near_window_bid = ""
		for bid_key in _building_windows:
			for w in _building_windows[bid_key]:
				(w as WindowShutter).set_inside_interactive(false)
		hud.set_window_toggle_visible(false, false)
		return

	var ref_pos := player.global_position + Vector3(0.0, 1.0, 0.0)
	var wins: Array = _building_windows.get(active_bid, [])
	var best_win: WindowShutter = null
	var best_dist := WINDOW_PROXIMITY_MAX_DIST + 0.0001
	for w in wins:
		var ws := w as WindowShutter
		var d := _distance_to_window(ws, ref_pos)
		if d <= WINDOW_PROXIMITY_MAX_DIST and d < best_dist:
			best_dist = d
			best_win = ws

	for bid_key in _building_windows:
		for w in _building_windows[bid_key]:
			var ws := w as WindowShutter
			ws.set_inside_interactive(bid_key == active_bid and ws == best_win)

	_near_window = best_win
	_near_window_bid = active_bid if best_win != null else ""
	if best_win != null:
		hud.set_window_toggle_visible(true, best_win.is_open())
	else:
		hud.set_window_toggle_visible(false, false)


func _refresh_hud_window_button() -> void:
	_update_window_proximity()


func _sync_building_state(bid: String) -> void:
	var near_door: bool = bool(_door_near.get(bid, false))
	var is_inside: bool = int(_inside_counts.get(bid, 0)) > 0
	var inode := _interior_roots.get(bid, null) as Node3D
	var show_interior: bool = near_door or is_inside

	if inode != null:
		inode.visible = show_interior
		inode.process_mode = Node.PROCESS_MODE_INHERIT if show_interior else Node.PROCESS_MODE_DISABLED
		for ch in inode.find_children("*", "Node3D", true, false):
			if ch.has_method("on_interior_visibility_changed"):
				ch.call("on_interior_visibility_changed")

	var wins: Array = _building_windows.get(bid, [])
	for w in wins:
		var ws := w as WindowShutter
		if not show_interior and ws.is_open():
			ws.set_open(false)

	if not show_interior:
		_windows_open[bid] = false
		var door := _building_doors.get(bid, null) as DoorPortal
		if door != null and door.is_open():
			door.set_open(false)

	_update_window_proximity()


func get_building_ids() -> Array:
	return _building_doors.keys()


func get_interior_root(bid: String) -> Node3D:
	return _interior_roots.get(bid, null) as Node3D


func get_building_door(bid: String) -> DoorPortal:
	return _building_doors.get(bid, null) as DoorPortal


func get_building_windows(bid: String) -> Array:
	return _building_windows.get(bid, [])


func _build_sleep_fade_overlay() -> void:
	var layer := CanvasLayer.new()
	layer.name = "SleepFadeLayer"
	layer.layer = 25
	var rect := ColorRect.new()
	rect.name = "SleepFadeRect"
	rect.color = Color(0.02, 0.03, 0.07, 0.0)
	rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	layer.add_child(rect)
	add_child(layer)
	_sleep_fade_rect = rect


func get_futon_world_pos(bid: String) -> Variant:
	if bid.is_empty() or bid == "Cliff_Shrine":
		return null
	var inode := _interior_roots.get(bid, null) as Node3D
	if inode == null:
		return null
	var local_pos := Vector3(-2.343, 3.65, -0.406)
	if bid == "Tavern":
		local_pos = Vector3(3.65, 4.95, -1.45)
	elif bid == "Sect_Council_Hall":
		local_pos = Vector3(5.65, 8.90, -8.35)
	elif FUTON_1F_BUILDINGS.has(bid):
		local_pos = Vector3(2.262, 0.50, -1.044)
	return inode.to_global(local_pos)


func _update_futon_proximity() -> void:
	var active_bid := get_active_inside_building_id()
	if player != null:
		player.set_indoors(not active_bid.is_empty())
	if active_bid.is_empty() or player == null:
		hud.set_sleep_button_visible(false, _is_night)
		return
	var fpos_v: Variant = get_futon_world_pos(active_bid)
	if not (fpos_v is Vector3):
		hud.set_sleep_button_visible(false, _is_night)
		return
	var fpos := fpos_v as Vector3
	var p := player.global_position
	var hdist := Vector2(p.x - fpos.x, p.z - fpos.z).length()
	var near := hdist <= FUTON_SLEEP_MAX_DIST and absf(p.y - fpos.y) <= FUTON_SLEEP_MAX_DY
	hud.set_sleep_button_visible(near, _is_night)


func _on_hud_sleep_pressed() -> void:
	toggle_day_night(false)


func is_night_mode() -> bool:
	return _is_night


func toggle_day_night(instant: bool = false) -> void:
	if _sleep_fading:
		return
	var target_night := not _is_night
	if instant or DisplayServer.get_name() == "headless" or _sleep_fade_rect == null:
		_apply_time_of_day(target_night)
		return
	_sleep_fading = true
	var tw := create_tween()
	tw.tween_property(_sleep_fade_rect, "color:a", 1.0, 0.35).set_trans(Tween.TRANS_SINE)
	tw.tween_callback(func(): _apply_time_of_day(target_night))
	tw.tween_property(_sleep_fade_rect, "color:a", 0.0, 0.45).set_trans(Tween.TRANS_SINE)
	tw.tween_callback(func(): _sleep_fading = false)


func _apply_time_of_day(night: bool) -> void:
	_is_night = night
	if sun != null:
		sun.light_color = Color(0.56, 0.72, 1.0, 1.0) if night else Color(1.0, 0.87, 0.68, 1.0)
		sun.light_energy = 0.62 if night else 1.85
	if world_env != null and world_env.environment != null:
		var env := world_env.environment
		if env.sky != null and env.sky.sky_material is ProceduralSkyMaterial:
			(env.sky.sky_material as ProceduralSkyMaterial).energy_multiplier = 0.16 if night else 1.06
		env.ambient_light_color = Color(0.14, 0.20, 0.40, 1.0) if night else Color(0.38, 0.42, 0.72, 1.0)
		env.ambient_light_energy = 0.34 if night else 0.42
		env.ambient_light_sky_contribution = 0.22 if night else 0.34
		env.tonemap_exposure = 0.86 if night else 0.92
		env.fog_light_color = Color(0.10, 0.14, 0.28, 1.0) if night else Color(0.73, 0.83, 0.91, 1.0)
		env.fog_density = 0.0022 if night else 0.0020
		env.fog_sky_affect = 0.0
		env.adjustment_contrast = 1.12 if night else 1.09
		env.adjustment_saturation = 1.10 if night else 1.06
	_get_warm_lantern_mat().emission_energy_multiplier = 3.2 if night else 2.0
	_update_futon_proximity()


func _spawn_mansion_royal_lift() -> void:
	var mnode := _interior_roots.get("Sect_Council_Hall", null) as Node3D
	if mnode == null:
		return
	var lift := RoyalLift.new()
	lift.name = "MansionRoyalLift"
	mnode.add_child(lift)
	lift.setup(player, Vector2(-89.25, -14.60))


func _spawn_jinzhou_atmosphere() -> void:
	# 1. Drifting pink Sakura Petals (follows player, 1 lightweight GPU draw call!)
	if player != null and _sakura_petal_tex != null:
		var petals := GPUParticles3D.new()
		petals.name = "SakuraPetalsFX"
		petals.amount = 65
		petals.lifetime = 6.5
		petals.preprocess = 2.0
		petals.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var pm := ParticleProcessMaterial.new()
		pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
		pm.emission_box_extents = Vector3(18.0, 8.0, 18.0)
		pm.direction = Vector3(0.65, -0.45, 0.35)
		pm.spread = 32.0
		pm.initial_velocity_min = 0.7
		pm.initial_velocity_max = 1.6
		pm.gravity = Vector3(0.18, -0.35, 0.08)
		pm.scale_min = 0.14
		pm.scale_max = 0.28
		petals.process_material = pm
		var qm := QuadMesh.new()
		qm.size = Vector2(0.28, 0.28)
		var qmat := StandardMaterial3D.new()
		var grad := Gradient.new()
		grad.offsets = PackedFloat32Array([0.0, 0.55, 1.0])
		grad.colors = PackedColorArray([Color(1.0, 0.78, 0.88, 0.95), Color(1.0, 0.68, 0.82, 0.78), Color(1.0, 0.68, 0.82, 0.0)])
		var ptex := GradientTexture2D.new()
		ptex.gradient = grad
		ptex.fill = GradientTexture2D.FILL_RADIAL
		ptex.fill_from = Vector2(0.5, 0.5)
		ptex.fill_to = Vector2(0.5, 0.0)
		ptex.width = 32
		ptex.height = 32
		qmat.albedo_texture = ptex
		qmat.albedo_color = Color(1.0, 0.92, 0.96, 1.0)
		qmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		qmat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
		qmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		qmat.cull_mode = BaseMaterial3D.CULL_DISABLED
		qm.material = qmat
		petals.draw_pass_1 = qm
		petals.position = Vector3(0.0, 6.0, 0.0)
		player.add_child(petals)

	# 2. Soft dreamy Jinzhou mist puffs along waterfall & cliff bases
	var mist_tex := load("res://assets/textures/zone01/tex_mist_puff.png") as Texture2D
	if mist_tex != null:
		var mist_mat := StandardMaterial3D.new()
		mist_mat.albedo_texture = mist_tex
		mist_mat.albedo_color = Color(0.84, 0.91, 0.97, 0.24)
		mist_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mist_mat.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
		mist_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mist_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
		mist_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
		var mist_spots := [
			[Vector3(-34.0, 4.5, -52.0), Vector2(36.0, 14.0)],
			[Vector3(-14.0, 5.5, -62.0), Vector2(44.0, 16.0)],
			[Vector3(18.0, 6.0, -58.0), Vector2(42.0, 15.0)],
			[Vector3(-56.0, 7.0, -44.0), Vector2(38.0, 14.0)],
		]
		var idx := 0
		for sp in mist_spots:
			var mi := MeshInstance3D.new()
			mi.name = "JinzhouMist_%02d" % idx
			var mquad := QuadMesh.new()
			mquad.size = sp[1]
			mquad.material = mist_mat
			mi.mesh = mquad
			mi.position = sp[0]
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			add_child(mi)
			idx += 1


func _load_wuwa_mesh(res_path: String) -> Array:
	if not ResourceLoader.exists(res_path):
		return []
	var sc := load(res_path) as PackedScene
	if sc == null:
		return []
	var inst := sc.instantiate()
	var found := inst.find_children("*", "MeshInstance3D", true, false)
	var out_mesh: Mesh = null
	var out_mat: Material = null
	for n in found:
		var m := n as MeshInstance3D
		if m != null and m.mesh != null:
			out_mesh = m.mesh
			out_mat = m.get_active_material(0)
			break
	inst.queue_free()
	if out_mesh == null:
		return []
	return [out_mesh, out_mat]


func _fit_wuwa_xform(target_aabb: AABB, src_aabb: AABB, yaw_deg: float) -> Transform3D:
	var rot_up := Basis.from_euler(Vector3(PI * 0.5, 0.0, 0.0))
	var r_aabb := Transform3D(rot_up, Vector3.ZERO) * src_aabb
	var sx_raw: float = target_aabb.size.x / maxf(r_aabb.size.x, 0.001)
	var sy_raw: float = target_aabb.size.y / maxf(r_aabb.size.y, 0.001)
	var sz_raw: float = target_aabb.size.z / maxf(r_aabb.size.z, 0.001)
	var avg_xz: float = 0.5 * (sx_raw + sz_raw)
	var sx: float = clampf(sx_raw, avg_xz * 0.78, avg_xz * 1.22)
	var sz: float = clampf(sz_raw, avg_xz * 0.78, avg_xz * 1.22)
	var sy: float = clampf(sy_raw, avg_xz * 0.72, avg_xz * 1.45)
	var basis := Basis.from_euler(Vector3(0.0, deg_to_rad(yaw_deg), 0.0)) * Basis.from_scale(Vector3(sx, sy, sz)) * rot_up
	var final_aabb := Transform3D(basis, Vector3.ZERO) * src_aabb
	var center := target_aabb.get_center()
	var f_center := final_aabb.get_center()
	var origin := Vector3(
		center.x - f_center.x,
		target_aabb.position.y - final_aabb.position.y - 2.6,
		center.z - f_center.z
	)
	return Transform3D(basis, origin)

func _apply_wuwa_rocks() -> void:
	var keys := {
		"outcrop": "res://assets/wuwa_rocks/wuwa_waterfall_cliff.glb",
		"wall": "res://assets/wuwa_rocks/wuwa_cliff_wall.glb",
		"bluff": "res://assets/wuwa_rocks/wuwa_cliff_bluff.glb",
		"waterfall": "res://assets/wuwa_rocks/wuwa_rock_outcrop.glb",
		"twin": "res://assets/wuwa_rocks/wuwa_karst_twin.glb",
		"peak": "res://assets/wuwa_rocks/wuwa_mountain_peak.glb",
		"spire": "res://assets/wuwa_rocks/wuwa_karst_spire.glb",
	}
	var lib: Dictionary = {}
	for k in keys:
		var res := _load_wuwa_mesh(keys[k])
		if res.size() == 2:
			var m := res[0] as Mesh
			var wmat := res[1] as StandardMaterial3D
			if wmat != null:
				wmat = wmat.duplicate()
				wmat.albedo_color = Color(0.76, 0.81, 0.88, 1.0)
				wmat.roughness = 0.94
				wmat.metallic = 0.0
				wmat.cull_mode = BaseMaterial3D.CULL_DISABLED
			lib[k] = {"mesh": m, "mat": wmat if wmat != null else res[1], "aabb": m.get_aabb()}
	if lib.is_empty():
		return

	var root := Node3D.new()
	root.name = "WuWaRocksRoot"
	add_child(root)

	var placed := 0
	var wf_aabb := AABB()
	var has_wf := false

	# Helper closure via local Array of dicts
	var targets: Array = []
	for n in find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi == null or mi.mesh == null or not mi.visible:
			continue
		var nm := mi.name.to_lower()
		if "waterfall_ref" in nm:
			var ga := mi.global_transform * mi.mesh.get_aabb()
			wf_aabb = ga if not has_wf else wf_aabb.merge(ga)
			has_wf = true
			continue
		if "cliff_massif" in nm or "seacave_cliffarch" in nm or "small_boulder" in nm or "distant" in nm:
			targets.append({"node": mi, "nm": nm, "xform": mi.global_transform, "aabb": mi.mesh.get_aabb()})

	for n in find_children("*", "MultiMeshInstance3D", true, false):
		var mmi := n as MultiMeshInstance3D
		if mmi == null or mmi.multimesh == null or mmi.multimesh.mesh == null:
			continue
		var nm := mmi.name.to_lower()
		if "cliff_massif" in nm or "seacave_cliffarch" in nm or "small_boulder" in nm or "distant" in nm:
			var maabb := mmi.multimesh.mesh.get_aabb()
			for i in range(mmi.multimesh.instance_count):
				var ix := mmi.global_transform * mmi.multimesh.get_instance_transform(i)
				targets.append({"node": null, "nm": nm, "xform": ix, "aabb": maabb})
			mmi.visible = false

	for t in targets:
		var nm: String = t["nm"]
		var node_mi = t["node"]
		if node_mi != null:
			node_mi.visible = false
		var gaabb: AABB = t["xform"] * t["aabb"]
		var h: float = gaabb.size.y
		var w: float = gaabb.size.x
		var d: float = gaabb.size.z
		var max_wd: float = maxf(w, d)
		var min_wd: float = maxf(minf(w, d), 0.1)

		var pick := "bluff"
		if "small_boulder" in nm:
			pick = "outcrop"
		elif "distant" in nm:
			pick = "peak"
		elif h / maxf(max_wd, 0.1) > 1.25:
			pick = "spire"
		elif h / maxf(max_wd, 0.1) > 0.90:
			pick = "twin"
		elif max_wd / min_wd > 1.35:
			pick = "wall"
		else:
			pick = "bluff"
		if not lib.has(pick):
			continue

		var entry: Dictionary = lib[pick]
		var wi := MeshInstance3D.new()
		wi.mesh = entry["mesh"]
		if entry["mat"] != null:
			wi.material_override = entry["mat"]
		wi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var yaw: float = float((placed * 73) % 360)
		if pick == "wall":
			yaw = 0.0 if w >= d else 90.0
		wi.global_transform = _fit_wuwa_xform(gaabb, entry["aabb"], yaw)
		root.add_child(wi)
		placed += 1

	if has_wf and lib.has("waterfall"):
		var wf_entry: Dictionary = lib["waterfall"]
		var wfi := MeshInstance3D.new()
		wfi.name = "WuWaWaterfallCliff"
		wfi.mesh = wf_entry["mesh"]
		if wf_entry["mat"] != null:
			wfi.material_override = wf_entry["mat"]
		wfi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var padded := wf_aabb.grow(6.0)
		padded.position.y = -0.5
		padded.position.z -= 4.0
		padded.size.y = wf_aabb.size.y + 4.5
		# Rotate 180 deg Y so the carved waterfall basin faces forward (+Z) toward the bridge
		wfi.global_transform = _fit_wuwa_xform(padded, wf_entry["aabb"], 180.0)
		root.add_child(wfi)
	print("WuWaRocks applied: ", placed, " instances, waterfall=", has_wf)
