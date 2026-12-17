extends SceneTree

func _initialize() -> void:
	# 1. Force compile all .gdshader files
	for spath in [
		"res://shaders/anime_ocean.gdshader",
		"res://shaders/waterfall.gdshader",
		"res://shaders/waterfall_foam.gdshader",
		"res://shaders/anime_cliff_triplanar.gdshader",
		"res://shaders/anime_distant_mountain.gdshader",
		"res://shaders/anime_foliage.gdshader",
	]:
		var sh := load(spath) as Shader
		if sh == null:
			push_error("Failed to load shader: " + spath)
			quit(1)
			return
		sh.get_shader_uniform_list()
		print("[SHADER OK] ", spath)

	# 2. Load and instantiate Zone01_Full.tscn
	var packed := load("res://scenes/Zone01_Full.tscn") as PackedScene
	if packed == null:
		push_error("Failed to load Zone01_Full.tscn")
		quit(1)
		return
	var scene_inst := packed.instantiate() as Node3D
	root.add_child(scene_inst)

	for _i in 16:
		await physics_frame
	await process_frame

	var ext_world := scene_inst.get_node_or_null("ExteriorWorld") as Node3D
	var player := scene_inst.get_node_or_null("Player")
	var cam := scene_inst.get_node_or_null("Player/CameraPivot/SpringArm3D/Camera3D") as Camera3D
	var map_node := scene_inst.get_node_or_null("ExteriorWorld/Zone01Map")
	var hud := scene_inst.get_node_or_null("MobileHUD")
	if ext_world == null or not ext_world.visible or player == null or cam == null or not cam.current or map_node == null or hud == null:
		push_error("Missing core scene nodes, hidden ExteriorWorld, or non-current camera")
		quit(1)
		return

	var mesh_count := map_node.find_children("*", "MeshInstance3D", true, false).size()
	var mm_count := map_node.find_children("*", "MultiMeshInstance3D", true, false).size()
	var body_count := map_node.find_children("*", "StaticBody3D", true, false).size()
	print("[EXTERIOR OK] meshes=", mesh_count, " multimeshes=", mm_count, " colliders=", body_count, " player_pos=", player.global_position)

	# Verify no "ENTER" prompt button exists on HUD
	if hud.get_node_or_null("TouchLayer/InteractButton") != null:
		push_error("Legacy InteractButton ENTER prompt still exists on MobileHUD")
		quit(1)
		return

	# 2b. Verify Poly Haven cloud sky & fog_sky_affect
	var wenv := scene_inst.get_node_or_null("WorldEnvironment") as WorldEnvironment
	if wenv == null or wenv.environment == null or wenv.environment.background_mode != Environment.BG_SKY:
		push_error("Exterior WorldEnvironment missing BG_SKY")
		quit(1)
		return
	var psky := wenv.environment.sky.sky_material as PanoramaSkyMaterial
	if psky == null or psky.panorama == null:
		push_error("PanoramaSkyMaterial panorama texture is null")
		quit(1)
		return
	if wenv.environment.fog_sky_affect > 0.01:
		push_error("fog_sky_affect must be 0.0 so fog does not obscure sky clouds")
		quit(1)
		return
	print("[SKY OK] panorama=", psky.panorama.resource_path, " fog_sky_affect=", wenv.environment.fog_sky_affect)

	# 3. Verify 5 seamless walk-in doors open/close smoothly WITHOUT hiding ExteriorWorld or teleporting
	var doors := ext_world.find_children("*", "DoorPortal", true, false)
	print("[WALK-IN DOORS FOUND] ", doors.size())
	if doors.size() != 5:
		push_error("Expected 5 walk-in DoorPortals, got " + str(doors.size()))
		quit(1)
		return

	var start_pos: Vector3 = player.global_position
	for d in doors:
		var door := d as DoorPortal
		door.set_open(true)
		await physics_frame
		await physics_frame
		if not door.is_open() or not door.is_blocker_disabled():
			push_error("Walk-in door failed to open & disable blocker at " + str(door.position))
			quit(1)
			return
		if not ext_world.visible or player.global_position.distance_to(start_pos) > 0.5:
			push_error("Door unexpectedly hid ExteriorWorld or teleported player! start=" + str(start_pos) + " now=" + str(player.global_position))
			quit(1)
			return
		door.set_open(false)
		await physics_frame

	# 4. Verify solid live-interior floor colliders inside all 5 enterable buildings + Dojo wing in live world coords
	var space: PhysicsDirectSpaceState3D = scene_inst.get_world_3d().direct_space_state
	var live_floor_checks := {
		"Hero_Home": Vector3(-25.0, 2.15, 10.5),
		"Warrior_Dormitory": Vector3(-51.0, 3.03, -28.0),
		"Tea_House_Tavern": Vector3(-25.0, 2.25, -16.5),
		"Cliff_Shrine": Vector3(33.42, 7.80, -12.88),
		"Sect_Council_Hall": Vector3(-92.5, 12.60, -9.5),
		"Mansion_Dojo_Wing": Vector3(-95.0, 12.10, 3.5),
	}
	for bname in live_floor_checks:
		var pt: Vector3 = live_floor_checks[bname]
		var q := PhysicsRayQueryParameters3D.create(pt + Vector3(0.0, 1.5, 0.0), pt + Vector3(0.0, -1.2, 0.0))
		var hit: Dictionary = space.intersect_ray(q)
		if hit.is_empty():
			push_error("Missing live interior floor collision in " + bname + " at " + str(pt))
			quit(1)
			return
		print("[LIVE INTERIOR FLOOR OK] ", bname, " hit_y=", hit.position.y)

	print("[ALL CHECKS PASSED]")
	quit(0)
