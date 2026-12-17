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

	for _i in 4:
		await physics_frame

	var player := scene_inst.get_node_or_null("Player")
	var cam := scene_inst.get_node_or_null("Player/CameraPivot/SpringArm3D/Camera3D") as Camera3D
	var map_node := scene_inst.get_node_or_null("ExteriorWorld/Zone01Map")
	var hud := scene_inst.get_node_or_null("MobileHUD")
	if player == null or cam == null or not cam.current or map_node == null or hud == null:
		push_error("Missing core scene nodes or non-current camera")
		quit(1)
		return

	var mesh_count := map_node.find_children("*", "MeshInstance3D", true, false).size()
	var body_count := map_node.find_children("*", "StaticBody3D", true, false).size()
	print("[EXTERIOR OK] meshes=", mesh_count, " colliders=", body_count, " player_pos=", player.global_position)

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

	# 3. Verify exterior portals (5 exterior doors; Mansion has ONLY 1 exterior entrance)
	var portals := scene_inst.get_node("ExteriorWorld").find_children("*", "DoorPortal", true, false)
	print("[EXTERIOR PORTALS FOUND] ", portals.size())
	if portals.size() != 5:
		push_error("Expected 5 exterior door portals (1 on 3-in-1 Mansion + 4 others), got " + str(portals.size()))
		quit(1)
		return

	for p in portals:
		var portal := p as DoorPortal
		portal.activate(player)
		await process_frame
		await physics_frame
		await physics_frame
		var int_root := scene_inst.get_node("InteriorsRoot")
		var active_int := int_root.get_node_or_null(portal.target_zone_key) as Node3D
		if active_int == null or not active_int.visible:
			push_error("Interior failed to spawn for: " + portal.target_zone_key)
			quit(1)
			return
		var vista := int_root.get_node_or_null("InteriorVistaBackdrop") as Node3D
		if vista == null or not vista.visible:
			push_error("InteriorVistaBackdrop missing or hidden inside: " + portal.target_zone_key)
			quit(1)
			return
		print("[INTERIOR OK] ", portal.target_zone_key, " player_in=", player.global_position)

		# Verify interior does NOT use black BG_COLOR void and has solid floor colliders everywhere
		if wenv.environment.background_mode != Environment.BG_SKY:
			push_error("Interior switched to non-sky background (black void risk): " + portal.target_zone_key)
			quit(1)
			return
		var space: PhysicsDirectSpaceState3D = scene_inst.get_world_3d().direct_space_state
		var floor_checks := {
			"Cliff_Shrine_Interior": [Vector2(-6.5, -5.5), Vector2(6.5, -5.5), Vector2(8.5, 0.0), Vector2(0.0, -7.8), Vector2(-6.5, 5.5)],
			"Sect_Council_Hall": [Vector2(-8.0, -6.5), Vector2(8.0, -6.5), Vector2(10.2, 3.8), Vector2(-10.2, 3.8), Vector2(-8.0, 6.5)],
			"Tavern_Interior": [Vector2(-7.2, -5.8), Vector2(7.2, -5.8), Vector2(9.2, 0.0), Vector2(2.0, -7.8), Vector2(-7.2, 5.8)],
			"Warrior_Dormitory": [Vector2(-6.5, -5.5), Vector2(6.5, -5.5), Vector2(8.5, 2.0), Vector2(-6.5, 5.5)],
			"Hero_Home_Interior": [Vector2(-4.5, -3.8), Vector2(4.5, -3.8), Vector2(0.0, -5.8), Vector2(-4.5, 3.8)],
		}
		if floor_checks.has(portal.target_zone_key):
			for pt in floor_checks[portal.target_zone_key]:
				var q := PhysicsRayQueryParameters3D.create(Vector3(pt.x, 1.5, pt.y), Vector3(pt.x, -2.0, pt.y))
				var hit: Dictionary = space.intersect_ray(q)
				if hit.is_empty():
					push_error("Missing interior floor collision in " + portal.target_zone_key + " at " + str(pt))
					quit(1)
					return

		# Test 3-in-1 connected Mansion internal doors (Dojo Wing & Private Study) from inside Sect_Council_Hall
		if portal.target_zone_key == "Sect_Council_Hall":
			var council_portals := int_root.find_children("*", "DoorPortal", true, false)
			var wing_targets := []
			for cp in council_portals:
				var cdp := cp as DoorPortal
				if cdp.target_zone_key != "EXTERIOR":
					wing_targets.append(cdp)
			if wing_targets.size() < 2:
				push_error("Expected 2 internal wing doors inside Sect_Council_Hall")
				quit(1)
				return
			for wdp in wing_targets:
				var wkey: String = wdp.target_zone_key
				wdp.activate(player)
				await process_frame
				await physics_frame
				await physics_frame
				print("[3-IN-1 WING OK] ", wkey, " player_in=", player.global_position)
				var wing_pts := [Vector2(-6.5, -5.0), Vector2(6.5, -5.0), Vector2(0.0, 5.0)]
				if wkey == "Sect_Private_Study":
					wing_pts = [Vector2(-5.5, -4.5), Vector2(5.5, -4.5), Vector2(7.6, 0.0), Vector2(0.0, 4.5)]
				for pt in wing_pts:
					var wq := PhysicsRayQueryParameters3D.create(Vector3(pt.x, 1.5, pt.y), Vector3(pt.x, -2.0, pt.y))
					var whit: Dictionary = space.intersect_ray(wq)
					if whit.is_empty():
						push_error("Missing interior floor collision in " + wkey + " at " + str(pt))
						quit(1)
						return
				var ret_portals := int_root.find_children("*", "DoorPortal", true, false)
				(ret_portals[0] as DoorPortal).activate(player)
				await process_frame
				await physics_frame
				await physics_frame
				print("[3-IN-1 RETURN TO COUNCIL OK] ", player.global_position)

		var exit_portals := int_root.find_children("*", "DoorPortal", true, false)
		var ext_exit: DoorPortal = null
		for ep in exit_portals:
			if (ep as DoorPortal).target_zone_key == "EXTERIOR":
				ext_exit = ep as DoorPortal
				break
		if ext_exit == null:
			push_error("Missing EXTERIOR exit portal inside " + portal.target_zone_key)
			quit(1)
			return
		ext_exit.activate(player)
		await process_frame
		await process_frame
		if player.global_position.y < 1.0:
			push_error("Player returned too low / void after exiting " + portal.target_zone_key + ": " + str(player.global_position))
			quit(1)
			return
		print("[EXIT OK] ", portal.target_zone_key, " return_pos=", player.global_position)

	print("[ALL CHECKS PASSED]")
	quit(0)
