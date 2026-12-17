extends SceneTree

func _initialize() -> void:
	# 1. Force compile all .gdshader files
	for spath in [
		"res://shaders/anime_ocean.gdshader",
		"res://shaders/waterfall.gdshader",
		"res://shaders/waterfall_foam.gdshader",
		"res://shaders/anime_cliff_triplanar.gdshader",
		"res://shaders/anime_ground_grass.gdshader",
		"res://shaders/anime_distant_mountain.gdshader",
		"res://shaders/anime_foliage.gdshader",
		"res://shaders/cosmic_lobby_sky.gdshader",
	]:
		var sh := load(spath) as Shader
		if sh == null:
			push_error("Failed to load shader: " + spath)
			quit(1)
			return
		sh.get_shader_uniform_list()
		print("[SHADER OK] ", spath)

	# 2. Verify Main -> Starlight Loading Screen -> 3D Hero Lobby -> Zone 01 flow
	var main_packed := load("res://scenes/Main.tscn") as PackedScene
	if main_packed == null:
		push_error("Failed to load Main.tscn")
		quit(1)
		return
	var main_inst := main_packed.instantiate()
	root.add_child(main_inst)
	current_scene = main_inst
	await process_frame
	await process_frame

	var loading_screen := main_inst.get_node_or_null("LoadingScreen") as LoadingScreen
	var lobby := main_inst.get_node_or_null("HeroLobby") as HeroLobby
	if loading_screen == null or lobby == null:
		push_error("Main.tscn missing LoadingScreen or HeroLobby")
		quit(1)
		return

	var splash_rect := loading_screen.get_node_or_null("Root/SplashImage") as TextureRect
	var hairline_bar := loading_screen.get_node_or_null("Root/BottomBarContainer/HairlineBar") as Control
	var status_lbl := loading_screen.get_node_or_null("Root/BottomBarContainer/StatusLabel") as Label
	var skip_btn := loading_screen.get_node_or_null("Root/SkipButton") as Button
	if splash_rect == null or splash_rect.texture == null or hairline_bar == null or status_lbl == null or skip_btn == null:
		push_error("LoadingScreen missing splash texture, hairline bar, status label, or SKIP pill")
		quit(1)
		return
	if not ("Sakura Harbour" in status_lbl.text):
		push_error("Unexpected LoadingScreen status label: " + status_lbl.text)
		quit(1)
		return
	print("[LOADING OK] splash=", splash_rect.texture.resource_path, " status=", status_lbl.text)

	# Verify zero Zone01 terrain nodes exist in tree while in Lobby
	if not main_inst.find_children("*Terrain_280m*", "Node", true, false).is_empty():
		push_error("Zone01 terrain should NOT be instantiated in the SceneTree while in Lobby")
		quit(1)
		return

	# Skip loading and verify smooth transition to HeroLobby
	skip_btn.pressed.emit()
	for _i in 45:
		await process_frame

	var lobby_cam := lobby.get_node_or_null("LobbyCamera") as Camera3D
	var lobby_bgm := lobby.get_node_or_null("LobbyBGM") as AudioStreamPlayer
	var lobby_anim := lobby.get_hero_animation_player()
	var play_btn := lobby.get_node_or_null("LobbyUI/Root/LeftCard/VBox/ActionRow/PlayButton") as Button
	var settings_btn := lobby.get_node_or_null("LobbyUI/Root/LeftCard/VBox/ActionRow/SettingsButton") as Button
	var settings_modal := lobby.get_node_or_null("LobbyUI/Root/SettingsModal") as PanelContainer
	var key1 := lobby.get_node_or_null("LobbyUI/Root/SettingsModal/VBox/Key1Input") as LineEdit
	var key2 := lobby.get_node_or_null("LobbyUI/Root/SettingsModal/VBox/Key2Input") as LineEdit
	var close_btn := lobby.get_node_or_null("LobbyUI/Root/SettingsModal/VBox/ModalButtons/CloseButton") as Button
	var right_rail := lobby.get_node_or_null("LobbyUI/Root/RightRail") as VBoxContainer

	if lobby_cam == null or not lobby_cam.current or lobby_bgm == null or lobby_anim == null:
		push_error("HeroLobby missing LobbyCamera, LobbyBGM, or hero AnimationPlayer")
		quit(1)
		return
	if play_btn == null or settings_btn == null or settings_modal == null or key1 == null or key2 == null or close_btn == null or right_rail == null:
		push_error("HeroLobby UI missing required PLAY / Settings / RightRail nodes")
		quit(1)
		return
	if right_rail.get_child_count() < 2:
		push_error("HeroLobby RightRail missing circular glass icons")
		quit(1)
		return

	settings_btn.pressed.emit()
	await process_frame
	if not settings_modal.visible:
		push_error("SettingsModal failed to open when Settings pressed")
		quit(1)
		return
	if not key1.text.is_empty() or not key2.text.is_empty():
		push_error("API Key input fields must start empty (zero hardcoded keys)")
		quit(1)
		return
	close_btn.pressed.emit()
	await process_frame
	print("[LOBBY OK] hero_anim=", lobby_anim.current_animation, " rail_icons=", right_rail.get_child_count(), " settings_modal=verified")

	# Click PLAY and verify transition into Zone01_Full.tscn
	play_btn.pressed.emit()
	var scene_inst: Node3D = null
	for _w in 180:
		await process_frame
		if current_scene != null and current_scene.name == "Zone01_Full":
			scene_inst = current_scene as Node3D
			break
	if scene_inst == null:
		push_error("PLAY button failed to transition into Zone01_Full.tscn")
		quit(1)
		return

	for _i in 16:
		await physics_frame
	await process_frame

	var ext_world := scene_inst.get_node_or_null("ExteriorWorld") as Node3D
	var player := scene_inst.get_node_or_null("Player") as PlayerController
	var cam := scene_inst.get_node_or_null("Player/CameraPivot/SpringArm3D/Camera3D") as Camera3D
	var map_node := scene_inst.get_node_or_null("ExteriorWorld/Zone01Map")
	var hud := scene_inst.get_node_or_null("MobileHUD") as MobileHUD
	if ext_world == null or not ext_world.visible or player == null or cam == null or not cam.current or map_node == null or hud == null:
		push_error("Missing core scene nodes, hidden ExteriorWorld, or non-current camera")
		quit(1)
		return

	if absf(player.walk_speed - 4.0) > 0.01 or absf(player.sprint_speed - 7.6) > 0.01:
		push_error("Expected natural speeds walk=4.0 sprint=7.6, got walk=" + str(player.walk_speed) + " sprint=" + str(player.sprint_speed))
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

	# 2a. Verify playable hero_sakura_player.glb visual mesh, height (~1.98m), ground alignment, shadow off, and all 6 animations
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
	var required_anims := ["Idle", "Walk", "Run", "Jump", "Sit", "Climb"]
	for aname in required_anims:
		if not anim_player.has_animation(aname):
			push_error("AnimationPlayer missing required animation: " + aname + " (has: " + str(anim_player.get_animation_list()) + ")")
			quit(1)
			return
	print("[HERO OK] meshes=", hero_meshes.size(), " min_y=", snappedf(hero_min_y, 0.001), " height=", snappedf(hero_height, 0.001), " anims=", anim_player.get_animation_list())

	# Verify WuWa glass HUD buttons & SitButton toggle & LobbyButton
	if hud.get_node_or_null("TouchLayer/InteractButton") != null:
		push_error("Legacy InteractButton ENTER prompt still exists on MobileHUD")
		quit(1)
		return

	var sit_btn := hud.get_node_or_null("TouchLayer/SitButton") as WuWaGlassButton
	var lobby_btn := hud.get_node_or_null("TouchLayer/LobbyButton") as Button
	if sit_btn == null or lobby_btn == null:
		push_error("SitButton or LobbyButton missing on MobileHUD")
		quit(1)
		return
	sit_btn.pressed.emit()
	await physics_frame
	if not player.is_sitting or not sit_btn.active_glow:
		push_error("SitButton failed to toggle Sit state")
		quit(1)
		return
	sit_btn.pressed.emit()
	await physics_frame
	if player.is_sitting or sit_btn.active_glow:
		push_error("SitButton failed to toggle back to Stand state")
		quit(1)
		return

	var win_btn := hud.get_node_or_null("TouchLayer/WindowButton") as WuWaGlassButton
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
	var bids: Array = scene_inst.call("get_building_ids")
	if bids.size() != 5:
		push_error("Expected 5 enterable buildings, got " + str(bids.size()))
		quit(1)
		return

	var start_pos: Vector3 = player.global_position
	for bid in bids:
		var inode: Node3D = scene_inst.call("get_interior_root", bid)
		var door: DoorPortal = scene_inst.call("get_building_door", bid)
		var wins: Array = scene_inst.call("get_building_windows", bid)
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
		scene_inst.call("set_building_inside_state", bid, true)
		door._on_prox_exited(player)
		await physics_frame
		if not inode.visible:
			push_error("Interior unexpectedly hid while player inside " + bid)
			quit(1)
			return
		if not win_btn.visible or hud.is_windows_open_state():
			push_error("WindowButton did not appear closed inside " + bid)
			quit(1)
			return
		win_btn.pressed.emit()
		await physics_frame
		for w in wins:
			if not (w as WindowShutter).is_open():
				push_error("WindowButton failed to open windows inside " + bid)
				quit(1)
				return
		if not hud.is_windows_open_state():
			push_error("WindowButton state did not switch to open in " + bid)
			quit(1)
			return

		# 3c. Simulate exiting outside -> door closes, windows close, HUD button hides, interior culls back to visible=false
		scene_inst.call("set_building_inside_state", bid, false)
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
