extends SceneTree

func _initialize() -> void:
	# 1. Force compile all .gdshader files
	for spath in ["res://shaders/anime_ocean.gdshader", "res://shaders/waterfall.gdshader"]:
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
	var scene_inst := packed.instantiate()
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

	# 3. Smoke-test entering and exiting every 3D DoorPortal (and verify no void-fall on exit)
	var portals := scene_inst.get_node("ExteriorWorld").find_children("*", "DoorPortal", true, false)
	print("[PORTALS FOUND] ", portals.size())
	if portals.size() < 6:
		push_error("Expected 6 exterior door portals")
		quit(1)
		return

	for p in portals:
		var portal := p as DoorPortal
		portal.activate(player)
		await process_frame
		await process_frame
		var int_children := scene_inst.get_node("InteriorsRoot").get_child_count()
		if int_children != 1:
			push_error("Interior failed to spawn for: " + portal.target_zone_key)
			quit(1)
			return
		print("[INTERIOR OK] ", portal.target_zone_key, " player_in=", player.global_position)
		var exit_portals := scene_inst.get_node("InteriorsRoot").find_children("*", "DoorPortal", true, false)
		if exit_portals.size() < 1:
			push_error("Missing exit portal inside " + portal.target_zone_key)
			quit(1)
			return
		(exit_portals[0] as DoorPortal).activate(player)
		await process_frame
		await process_frame
		if player.global_position.y < 1.0:
			push_error("Player returned too low / void after exiting " + portal.target_zone_key + ": " + str(player.global_position))
			quit(1)
			return
		print("[EXIT OK] ", portal.target_zone_key, " return_pos=", player.global_position)

	print("[ALL CHECKS PASSED]")
	quit(0)
