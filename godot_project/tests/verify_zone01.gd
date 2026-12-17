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
	var omni_count := scene_inst.find_children("*", "OmniLight3D", true, false).size()
	print("[EXTERIOR OK] meshes=", mesh_count, " multimeshes=", mm_count, " colliders=", body_count, " omnilights=", omni_count, " player_pos=", player.global_position)
	if omni_count > 0:
		push_error("Expected 0 dynamic OmniLight3Ds for mobile FPS, got " + str(omni_count))
		quit(1)
		return

	# 2a. Verify playable hero_sakura_player.glb visual mesh, height (~1.98m), ground alignment, shadow off, and 5 animations
	var visual_root := player.get_node_or_null("VisualRoot") as Node3D
	if visual_root == null or visual_root.get_child_count() == 0:
		push_error("Player/VisualRoot missing hero character model")
		quit(1)
		return
	var hero_meshes := visual_root.find_children("*", "MeshInstance3D", true, false)
	if hero_meshes.is_empty():
		push_error("No MeshInstance3D found under Player/VisualRoot")
		quit(1)
		return
	var hero_min_y := INF
	var hero_max_y := -INF
	var vr_inv: Transform3D = visual_root.global_transform.affine_inverse()
	for node in hero_meshes:
		var mi := node as MeshInstance3D
		if mi.mesh == null:
			push_error("Hero MeshInstance3D has null mesh: " + mi.name)
			quit(1)
			return
		if mi.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
			push_error("Hero MeshInstance3D should disable shadow casting for mobile FPS: " + mi.name)
			quit(1)
			return
		var local_xform: Transform3D = vr_inv * mi.global_transform
		var aabb: AABB = local_xform * mi.mesh.get_aabb()
		hero_min_y = minf(hero_min_y, aabb.position.y)
		hero_max_y = maxf(hero_max_y, aabb.position.y + aabb.size.y)
	var hero_height := hero_max_y - hero_min_y
	if hero_height < 1.90 or hero_height > 2.06 or absf(hero_min_y) > 0.08:
		push_error("Unexpected hero dimensions in VisualRoot: min_y=" + str(hero_min_y) + " height=" + str(hero_height))
		quit(1)
		return

	var anim_nodes := visual_root.find_children("*", "AnimationPlayer", true, false)
	if anim_nodes.is_empty():
		push_error("No AnimationPlayer found under Player/VisualRoot")
		quit(1)
		return
	var anim_player := anim_nodes[0] as AnimationPlayer
	var required_anims := ["Idle", "Walk", "Run", "Jump", "Sit"]
	for aname in required_anims:
		if not anim_player.has_animation(aname):
			push_error("AnimationPlayer missing required animation: " + aname + " (has: " + str(anim_player.get_animation_list()) + ")")
			quit(1)
			return
	print("[HERO OK] meshes=", hero_meshes.size(), " min_y=", snappedf(hero_min_y, 0.001), " height=", snappedf(hero_height, 0.001), " anims=", anim_player.get_animation_list())

	# Verify no "ENTER" prompt button exists on HUD, and verify SitButton toggle
	if hud.get_node_or_null("TouchLayer/InteractButton") != null:
		push_error("Legacy InteractButton ENTER prompt still exists on MobileHUD")
		quit(1)
		return

	var sit_btn := hud.get_node_or_null("TouchLayer/SitButton") as Button
	if sit_btn == null or sit_btn.text != "Sit":
		push_error("SitButton missing or wrong initial text on MobileHUD")
		quit(1)
		return
	sit_btn.pressed.emit()
	await physics_frame
	if not player.is_sitting or sit_btn.text != "Stand":
		push_error("SitButton failed to toggle Sit state")
		quit(1)
		return
	sit_btn.pressed.emit()
	await physics_frame
	if player.is_sitting or sit_btn.text != "Sit":
		push_error("SitButton failed to toggle back to Stand state")
		quit(1)
		return

	var win_btn := hud.get_node_or_null("TouchLayer/WindowButton") as Button
	if win_btn == null or win_btn.visible:
		push_error("WindowButton must exist on MobileHUD and stay hidden when outside")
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

	# 3. Verify all 5 enterable buildings start with hidden interiors (visible == false), closed doors, closed windows
	var bids: Array = scene_inst.get_building_ids()
	if bids.size() != 5:
		push_error("Expected 5 enterable buildings, got " + str(bids.size()))
		quit(1)
		return

	var start_pos: Vector3 = player.global_position
	for bid in bids:
		var inode: Node3D = scene_inst.get_interior_root(bid)
		var door: DoorPortal = scene_inst.get_building_door(bid)
		var wins: Array = scene_inst.get_building_windows(bid)
		if inode == null or inode.visible or inode.process_mode != Node.PROCESS_MODE_DISABLED:
			push_error("Interior must start hidden and disabled for " + bid)
			quit(1)
			return
		if door == null or door.is_open() or door.is_blocker_disabled():
			push_error("Door must start closed with blocker active for " + bid)
			quit(1)
			return
		if wins.is_empty():
			push_error("Expected openable windows for " + bid)
			quit(1)
			return
		for w in wins:
			if (w as WindowShutter).is_open():
				push_error("Window must start closed for " + bid)
				quit(1)
				return

		# 3a. Simulate door proximity enter -> door opens, collider disabled, interior revealed, NO teleport/world hide
		door._on_prox_entered(player)
		await physics_frame
		await physics_frame
		if not door.is_open() or not door.is_blocker_disabled() or not inode.visible:
			push_error("Door proximity failed to open door & reveal interior for " + bid)
			quit(1)
			return
		if not ext_world.visible or player.global_position.distance_to(start_pos) > 0.5:
			push_error("Door unexpectedly hid ExteriorWorld or teleported player for " + bid)
			quit(1)
			return
		if win_btn.visible:
			push_error("WindowButton must stay hidden while only at exterior door proximity for " + bid)
			quit(1)
			return

		# 3b. Simulate walking inside -> interior stays visible, HUD WindowButton appears, toggle opens/closes windows
		scene_inst.set_building_inside_state(bid, true)
		door._on_prox_exited(player)
		await physics_frame
		if not inode.visible:
			push_error("Interior unexpectedly hid while player inside " + bid)
			quit(1)
			return
		if not win_btn.visible or win_btn.text != "Open Window":
			push_error("WindowButton did not appear as 'Open Window' inside " + bid)
			quit(1)
			return
		win_btn.pressed.emit()
		await physics_frame
		for w in wins:
			if not (w as WindowShutter).is_open():
				push_error("WindowButton failed to open windows inside " + bid)
				quit(1)
				return
		if win_btn.text != "Close Window":
			push_error("WindowButton text did not switch to 'Close Window' in " + bid)
			quit(1)
			return

		# 3c. Simulate exiting outside -> door closes, windows close, HUD button hides, interior culls back to visible=false
		scene_inst.set_building_inside_state(bid, false)
		await physics_frame
		await physics_frame
		if inode.visible or inode.process_mode != Node.PROCESS_MODE_DISABLED:
			push_error("Interior failed to re-hide on exit for " + bid)
			quit(1)
			return
		if door.is_open() or win_btn.visible:
			push_error("Door or WindowButton failed to close/hide on exit for " + bid)
			quit(1)
			return
		for w in wins:
			if (w as WindowShutter).is_open():
				push_error("Windows failed to auto-close on exit for " + bid)
				quit(1)
				return
		print("[BUILDING OK] ", bid, " windows=", wins.size(), " -> culled/door/window lifecycle verified")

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
