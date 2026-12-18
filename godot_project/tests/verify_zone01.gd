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
		"res://shaders/lobby_hero_breeze.gdshader",
		"res://shaders/hero_dynamic_cloth.gdshader",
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
	var ground_disc := lobby.get_node_or_null("HeroStage/GroundDisc")
	var ground_ring := lobby.get_node_or_null("HeroStage/GroundRing")
	if ground_disc != null or ground_ring != null:
		push_error("HeroLobby must have ZERO ground oval disc or ring under hero feet")
		quit(1)
		return

	var hud_group := lobby.get_node_or_null("LobbyUI/Root/HudGroup") as Control
	var left_nav_rail := lobby.get_node_or_null("LobbyUI/Root/HudGroup/LeftNavRail") as VBoxContainer
	var hero_name_lbl := lobby.get_node_or_null("LobbyUI/Root/HudGroup/LeftInfoBlock/HeaderRow/TitleCol/HeroName") as Label
	var hero_sub_lbl := lobby.get_node_or_null("LobbyUI/Root/HudGroup/LeftInfoBlock/HeaderRow/TitleCol/HeroSubtitle") as Label
	var lv_val_lbl := lobby.get_node_or_null("LobbyUI/Root/HudGroup/LeftInfoBlock/LevelRow/LevelValue") as Label
	var lv_max_lbl := lobby.get_node_or_null("LobbyUI/Root/HudGroup/LeftInfoBlock/LevelRow/LevelMax") as Label
	var stats_box := lobby.get_node_or_null("LobbyUI/Root/HudGroup/LeftInfoBlock/StatsBox") as VBoxContainer
	var roles_row := lobby.get_node_or_null("LobbyUI/Root/HudGroup/LeftInfoBlock/RolesSection/RolesRow") as HBoxContainer
	var play_btn := lobby.get_node_or_null("LobbyUI/Root/HudGroup/ActionRow/PlayButton") as Button
	var settings_btn := lobby.get_node_or_null("LobbyUI/Root/HudGroup/ActionRow/SettingsButton") as Button
	var settings_modal := lobby.get_node_or_null("LobbyUI/Root/SettingsModal") as PanelContainer
	var key1 := lobby.get_node_or_null("LobbyUI/Root/SettingsModal/VBox/Key1Input") as LineEdit
	var key2 := lobby.get_node_or_null("LobbyUI/Root/SettingsModal/VBox/Key2Input") as LineEdit
	var close_btn := lobby.get_node_or_null("LobbyUI/Root/SettingsModal/VBox/ModalButtons/CloseButton") as Button
	var right_rail := lobby.get_node_or_null("LobbyUI/Root/HudGroup/RightRail") as VBoxContainer
	var reset_angle_btn := lobby.get_node_or_null("LobbyUI/Root/BottomRightControls/ResetAngleButton") as Button
	var hide_ui_btn := lobby.get_node_or_null("LobbyUI/Root/BottomRightControls/HideUIButton") as Button

	if lobby_cam == null or not lobby_cam.current or absf(lobby_cam.fov - 30.0) > 0.1 or lobby_bgm == null or lobby_anim == null:
		push_error("HeroLobby missing LobbyCamera (fov 30), LobbyBGM, or hero AnimationPlayer")
		quit(1)
		return
	if not lobby_anim.has_animation("LobbyPose"):
		push_error("Hero AnimationPlayer missing LobbyPose animation (has: " + str(lobby_anim.get_animation_list()) + ")")
		quit(1)
		return
	if hud_group == null or left_nav_rail == null or hero_name_lbl == null or hero_sub_lbl == null or lv_val_lbl == null or lv_max_lbl == null or stats_box == null or roles_row == null:
		push_error("HeroLobby missing HudGroup or LeftInfoBlock nodes")
		quit(1)
		return
	if play_btn == null or settings_btn == null or settings_modal == null or key1 == null or key2 == null or close_btn == null or right_rail == null or reset_angle_btn == null or hide_ui_btn == null:
		push_error("HeroLobby UI missing required PLAY / Settings / RightRail / BottomRightControls nodes")
		quit(1)
		return

	if left_nav_rail.get_child_count() != 6:
		push_error("HeroLobby LeftNavRail must have 6 icons, got " + str(left_nav_rail.get_child_count()))
		quit(1)
		return
	if roles_row.get_child_count() != 4:
		push_error("HeroLobby RolesRow must have 4 monochrome role icons, got " + str(roles_row.get_child_count()))
		quit(1)
		return
	if hero_name_lbl.text != "Raiden" or hero_sub_lbl.text != "Electro":
		push_error("Expected HeroName 'Raiden' / 'Electro', got: " + hero_name_lbl.text + " / " + hero_sub_lbl.text)
		quit(1)
		return
	var lv_full := (lv_val_lbl.text + lv_max_lbl.text).strip_edges()
	if lv_full != "Lv. 90/90":
		push_error("Expected level text 'Lv. 90/90', got: " + lv_full)
		quit(1)
		return
	var stat_texts: Array[String] = []
	for lbl in stats_box.find_children("*", "Label", true, false):
		stat_texts.append((lbl as Label).text)
	for req_stat in ["HP", "16505", "ATK", "2177", "DEF", "1399", "Energy Regen", "100.0%", "Crit. Rate", "79.7%", "Crit. DMG", "283.2%"]:
		if not (req_stat in stat_texts):
			push_error("LeftInfoBlock StatsBox missing stat/value: " + req_stat)
			quit(1)
			return
	if play_btn.text != "PLAY" or settings_btn.tooltip_text != "Settings":
		push_error("Unexpected PLAY/Settings button config")
		quit(1)
		return

	if right_rail.get_child_count() != 5:
		push_error("HeroLobby RightRail must have 5 slots (01-05), got " + str(right_rail.get_child_count()))
		quit(1)
		return
	var slot_01 := right_rail.get_child(0) as Button
	var slot_02 := right_rail.get_child(1) as Button
	var slot_03 := right_rail.get_child(2) as Button
	var slot_04 := right_rail.get_child(3) as Button
	var slot_05 := right_rail.get_child(4) as Button
	var portrait_tex := slot_01.call("get_portrait_texture") as Texture2D
	var p02_tex := slot_02.call("get_portrait_texture") as Texture2D
	var p03_tex := slot_03.call("get_portrait_texture") as Texture2D
	if portrait_tex == null or not ("hero_sakura_portrait.png" in portrait_tex.resource_path):
		push_error("RightRail slot 01 missing hero_sakura_portrait.png texture")
		quit(1)
		return
	if p02_tex == null or not ("hero_slot02_portrait.png" in p02_tex.resource_path) or slot_02.disabled:
		push_error("RightRail slot 02 must be unlocked with hero_slot02_portrait.png")
		quit(1)
		return
	if p03_tex == null or not ("hero_slot03_portrait.png" in p03_tex.resource_path) or slot_03.disabled:
		push_error("RightRail slot 03 must be unlocked with hero_slot03_portrait.png")
		quit(1)
		return
	if not slot_04.disabled or not slot_05.disabled:
		push_error("RightRail slots 04-05 must stay locked")
		quit(1)
		return
	for s_i in range(5):
		var expected_idx := "0%d" % (s_i + 1)
		if str(right_rail.get_child(s_i).get("slot_index")) != expected_idx:
			push_error("RightRail slot %d missing index %s" % [s_i, expected_idx])
			quit(1)
			return

	# Verify Hide UI eye button toggles lobby UI visibility cleanly
	hide_ui_btn.pressed.emit()
	await create_timer(0.32).timeout
	if not lobby.is_ui_hidden() or hud_group.visible:
		push_error("HideUIButton failed to hide lobby HudGroup (hidden=%s visible=%s)" % [lobby.is_ui_hidden(), hud_group.visible])
		quit(1)
		return
	hide_ui_btn.pressed.emit()
	await create_timer(0.32).timeout
	if lobby.is_ui_hidden() or not hud_group.visible:
		push_error("HideUIButton failed to restore lobby HudGroup (hidden=%s visible=%s)" % [lobby.is_ui_hidden(), hud_group.visible])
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

	# Verify 11 secondary physics chains, HeroClothPhysics & hero_dynamic_cloth.gdshader in HeroLobby
	var hero_stage := lobby.get_node_or_null("HeroStage/HeroRotatePivot") as Node3D
	var lobby_skel_nodes := hero_stage.find_children("*", "Skeleton3D", true, false)
	if lobby_skel_nodes.is_empty():
		push_error("HeroLobby missing Skeleton3D")
		quit(1)
		return
	var lobby_cloth := lobby_skel_nodes[0]
	var cloth_script := load("res://scripts/hero_cloth_physics.gd") as Script
	if lobby_cloth.get_script() != cloth_script or int(lobby_cloth.call("get_chain_count")) != 11 or int(lobby_cloth.call("get_secondary_bone_count")) != 29:
		push_error("HeroLobby Skeleton3D missing HeroClothPhysics with 11 chains / 29 secondary bones")
		quit(1)
		return
	for node in hero_stage.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi and mi.mesh:
			for si in range(mi.mesh.get_surface_count()):
				var fmt: int = mi.mesh.surface_get_format(si)
				if (fmt & Mesh.ARRAY_FLAG_USE_8_BONE_WEIGHTS) != 0:
					push_error("HeroLobby mesh surface exceeds 4 bone weights/vertex (USE_8_BONE_WEIGHTS set)")
					quit(1)
					return
				var sm := mi.get_active_material(si) as ShaderMaterial
				if sm == null or sm.shader == null or not ("hero_dynamic_cloth.gdshader" in sm.shader.resource_path):
					push_error("HeroLobby hero mesh missing hero_dynamic_cloth.gdshader")
					quit(1)
					return
	# Spin lobby hero briefly and verify Verlet cloth physics & live 01-03 hero switching
	hero_stage.rotation.y += 0.9
	for _s in 6:
		await process_frame
		hero_stage.rotation.y += 0.25
	var saved_yaw: float = hero_stage.rotation.y

	var game_state := root.get_node_or_null("GameState")
	if game_state == null:
		push_error("GameState autoload missing at /root/GameState")
		quit(1)
		return

	# Switch to Slot 02 (Kira) preserving 360 drag rotation & LobbyPose
	slot_02.pressed.emit()
	await process_frame
	if int(game_state.get("selected_hero_id")) != 1 or not bool(slot_02.get("active_slot")) or bool(slot_01.get("active_slot")):
		push_error("Slot 02 click failed to update GameState & active gold ring")
		quit(1)
		return
	if hero_name_lbl.text != "Kira" or hero_sub_lbl.text != "Fusion" or absf(hero_stage.rotation.y - saved_yaw) > 0.01:
		push_error("Slot 02 switch failed header/rotation check: name=%s rot=%.3f" % [hero_name_lbl.text, hero_stage.rotation.y])
		quit(1)
		return
	var anim_02 := lobby.get_hero_animation_player()
	if anim_02 == null or anim_02.current_animation != "LobbyPose" or hero_stage.get_node_or_null("HeroSlot02") == null:
		push_error("Slot 02 switch missing HeroSlot02 model or LobbyPose")
		quit(1)
		return

	# Switch to Slot 03 (Ren) preserving 360 drag rotation & LobbyPose
	slot_03.pressed.emit()
	await process_frame
	if int(game_state.get("selected_hero_id")) != 2 or not bool(slot_03.get("active_slot")) or bool(slot_02.get("active_slot")):
		push_error("Slot 03 click failed to update GameState & active gold ring")
		quit(1)
		return
	if hero_name_lbl.text != "Ren" or hero_sub_lbl.text != "Havoc" or absf(hero_stage.rotation.y - saved_yaw) > 0.01:
		push_error("Slot 03 switch failed header/rotation check: name=%s rot=%.3f" % [hero_name_lbl.text, hero_stage.rotation.y])
		quit(1)
		return
	var anim_03 := lobby.get_hero_animation_player()
	if anim_03 == null or anim_03.current_animation != "LobbyPose" or hero_stage.get_node_or_null("HeroSlot03") == null:
		push_error("Slot 03 switch missing HeroSlot03 model or LobbyPose")
		quit(1)
		return

	# Switch back to Slot 02 before PLAY to verify selected hero spawns live in Zone01_Full
	slot_02.pressed.emit()
	await process_frame
	lobby.call("_on_reset_angle_pressed")
	await process_frame
	print("[LOBBY OK] hero_01_to_03_switch=verified active=", hero_name_lbl.text, " anim=", lobby.get_hero_animation_player().current_animation, " cloth_chains=11 cloth_bones=29 portraits=3/3 nav=6 rail_slots=5")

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
	var required_anims := ["Idle", "Walk", "Run", "Jump", "Sit", "Climb", "ClimbDown", "ClimbIdle"]
	for aname in required_anims:
		if not anim_player.has_animation(aname):
			push_error("AnimationPlayer missing required animation: " + aname + " (has: " + str(anim_player.get_animation_list()) + ")")
			quit(1)
			return

	# Verify HeroClothPhysics (11 chains / 29 bones), <=4 bone weights, and hero_dynamic_cloth.gdshader in Zone01_Full
	var zone_cloth := player.get_cloth_physics()
	var zone_cloth_script := load("res://scripts/hero_cloth_physics.gd") as Script
	if zone_cloth == null or zone_cloth.get_script() != zone_cloth_script or int(zone_cloth.call("get_chain_count")) != 11 or int(zone_cloth.call("get_secondary_bone_count")) != 29:
		push_error("Zone01_Full Player Skeleton3D missing HeroClothPhysics with 11 chains / 29 secondary bones")
		quit(1)
		return
	var required_sec_bones := [
		"HairBack_L_1", "HairBack_L_2", "HairBack_L_3",
		"HairBack_C_1", "HairBack_C_2", "HairBack_C_3",
		"HairBack_R_1", "HairBack_R_2", "HairBack_R_3",
		"HairSide_L_1", "HairSide_L_2", "HairSide_R_1", "HairSide_R_2",
		"Sleeve_L_1", "Sleeve_L_2", "Sleeve_R_1", "Sleeve_R_2",
		"SkirtFront_1", "SkirtFront_2", "SkirtFront_3",
		"SkirtBack_1", "SkirtBack_2", "SkirtBack_3",
		"SkirtLeft_1", "SkirtLeft_2", "SkirtLeft_3",
		"SkirtRight_1", "SkirtRight_2", "SkirtRight_3",
	]
	for bname in required_sec_bones:
		if zone_cloth.find_bone(bname) < 0:
			push_error("Hero Skeleton3D missing secondary physics bone: " + bname)
			quit(1)
			return
	for node in hero_meshes:
		var mi := node as MeshInstance3D
		for si in range(mi.mesh.get_surface_count()):
			if (mi.mesh.surface_get_format(si) & Mesh.ARRAY_FLAG_USE_8_BONE_WEIGHTS) != 0:
				push_error("Zone01 hero mesh exceeds 4 bone weights/vertex")
				quit(1)
				return
			var sm := mi.get_active_material(si) as ShaderMaterial
			if sm == null or sm.shader == null or not ("hero_dynamic_cloth.gdshader" in sm.shader.resource_path):
				push_error("Zone01 hero mesh missing hero_dynamic_cloth.gdshader")
				quit(1)
				return

	print("[HERO OK] meshes=", hero_meshes.size(), " min_y=", snappedf(hero_min_y, 0.001), " height=", snappedf(hero_height, 0.001), " chains=11 bones=48 max_inf<=4 anims=", anim_player.get_animation_list())

	# Verify all 3 hero GLBs (01 Raiden, 02 Kira, 03 Ren) spawn cleanly on PlayerController
	for test_hid in [2, 0, 1]:
		game_state.call("set_selected_hero_id", test_hid)
		player.call("_setup_character_visual")
		await process_frame
		var hdata: Dictionary = game_state.call("get_selected_hero_data")
		var expected_node := str(hdata["node_name"])
		if visual_root.get_node_or_null(expected_node) == null:
			push_error("PlayerController failed to spawn hero id=%d node=%s" % [test_hid, expected_node])
			quit(1)
			return
		var h_skel := player.get_cloth_physics()
		var h_anim := player.get_animation_player()
		if h_skel == null or int(h_skel.call("get_chain_count")) != 11 or int(h_skel.call("get_secondary_bone_count")) != 29:
			push_error("Hero id=%d missing HeroClothPhysics 11 chains / 29 bones" % test_hid)
			quit(1)
			return
		for req_an in required_anims:
			if h_anim == null or not h_anim.has_animation(req_an):
				push_error("Hero id=%d missing animation %s" % [test_hid, req_an])
				quit(1)
				return
		var expected_drape := 1.0 if test_hid == 2 else 0.0
		for hnode in visual_root.find_children("*", "MeshInstance3D", true, false):
			var hmi := hnode as MeshInstance3D
			if hmi and hmi.mesh:
				if hmi.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
					push_error("Hero id=%d mesh cast_shadow must be OFF" % test_hid)
					quit(1)
					return
				for hsi in range(hmi.mesh.get_surface_count()):
					if (hmi.mesh.surface_get_format(hsi) & Mesh.ARRAY_FLAG_USE_8_BONE_WEIGHTS) != 0:
						push_error("Hero id=%d mesh exceeds 4 bone weights/vertex" % test_hid)
						quit(1)
						return
					var hsm := hmi.get_active_material(hsi) as ShaderMaterial
					if hsm == null or absf(float(hsm.get_shader_parameter("u_ponytail_drape")) - expected_drape) > 0.01:
						push_error("Hero id=%d unexpected u_ponytail_drape=%s" % [test_hid, str(hsm.get_shader_parameter("u_ponytail_drape") if hsm else null)])
						quit(1)
						return
	anim_player = player.get_animation_player()
	print("[ALL 3 HEROES OK] hero_sakura_player.glb + hero_slot02.glb + hero_slot03.glb verified on PlayerController")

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

	# Verify context-sensitive ClimbStairsButton & Electrolux Royal Stair-Climb Mode on Grand Mansion Stairs
	var climb_btn := hud.get_node_or_null("TouchLayer/ClimbStairsButton") as WuWaGlassButton
	if climb_btn == null or climb_btn.visible:
		push_error("ClimbStairsButton must exist on MobileHUD and stay hidden away from stairs")
		quit(1)
		return
	var saved_pos := player.global_position
	var saved_vel := player.velocity
	player.global_position = Vector3(-53.5, 3.15, -8.0)
	player.velocity = Vector3.ZERO
	for _f in 10:
		await physics_frame
	if not player.is_near_stair() or not climb_btn.visible:
		push_error("ClimbStairsButton did not appear when near/on Grand Mansion Stairs (near=%s vis=%s)" % [player.is_near_stair(), climb_btn.visible])
		quit(1)
		return
	climb_btn.pressed.emit()
	await physics_frame
	if not player.is_stair_climbing() or not climb_btn.active_glow or not climb_btn.gold_ring:
		push_error("ClimbStairsButton failed to activate Stair-Climb Mode with gold ring")
		quit(1)
		return
	var climb_start_y := player.global_position.y
	var cam_pivot := player.get_node_or_null("CameraPivot") as Node3D
	var prev_cam_y := cam_pivot.global_position.y
	var max_cam_dy_jump := 0.0
	player.set_touch_move(Vector2(0.0, -0.95))
	for _f in 20:
		await physics_frame
		var cam_dy := absf(cam_pivot.global_position.y - prev_cam_y)
		if cam_dy > max_cam_dy_jump:
			max_cam_dy_jump = cam_dy
		prev_cam_y = cam_pivot.global_position.y
	await process_frame
	if player.global_position.y <= climb_start_y + 0.05 or anim_player.current_animation != "Climb":
		push_error("Stair ascent failed: dy=%.3f anim=%s" % [player.global_position.y - climb_start_y, anim_player.current_animation])
		quit(1)
		return
	if max_cam_dy_jump > 0.08:
		push_error("Camera Y jittered excessively during stair climb: max_cam_dy=%.4f" % max_cam_dy_jump)
		quit(1)
		return
	# Verify _visual_y_offset smooth damping logic
	player.set("_visual_y_offset", -0.20)
	player.call("_apply_visual_glide", 0.05)
	var decayed_y: float = float(player.call("get_visual_y_offset"))
	if decayed_y >= 0.0 or decayed_y <= -0.19 or absf(visual_root.position.y - decayed_y) > 0.001:
		push_error("_visual_y_offset exponential decay check failed: val=%.4f vis_y=%.4f" % [decayed_y, visual_root.position.y])
		quit(1)
		return
	player.set("_visual_y_offset", 0.0)
	visual_root.position.y = 0.0
	player.set_touch_move(Vector2.ZERO)
	for _f in 6:
		await physics_frame
		if player.is_on_floor():
			break
	var idle_pos := player.global_position
	for _f in 8:
		await physics_frame
	await process_frame
	if player.velocity.length() > 0.05 or player.global_position.distance_to(idle_pos) > 0.005 or anim_player.current_animation != "ClimbIdle":
		push_error("Stair ClimbIdle / zero-slip failed: vel=%.3f slip=%.3f anim=%s" % [player.velocity.length(), player.global_position.distance_to(idle_pos), anim_player.current_animation])
		quit(1)
		return
	player.set_touch_move(Vector2(0.0, 0.95))
	for _f in 8:
		await physics_frame
	await process_frame
	if anim_player.current_animation != "ClimbDown":
		push_error("Stair ClimbDown failed: anim=" + anim_player.current_animation)
		quit(1)
		return
	player.set_touch_move(Vector2.ZERO)
	climb_btn.pressed.emit()
	await physics_frame
	if player.is_stair_climbing():
		push_error("Tapping ClimbStairsButton again failed to exit Stair-Climb Mode")
		quit(1)
		return
	player.global_position = saved_pos
	player.velocity = saved_vel
	for _f in 4:
		await physics_frame
	print("[STAIRS OK] ClimbStairsButton + Climb/ClimbDown/ClimbIdle verified")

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

	# 3. Verify all 19 enterable buildings start with hidden interiors (visible == false), closed doors, closed windows
	var bids: Array = scene_inst.call("get_building_ids")
	if bids.size() != 19:
		push_error("Expected 19 enterable buildings, got " + str(bids.size()))
		quit(1)
		return

	var building_centers := {}
	var building_meta := {}
	for bdict in Zone01BuildingData.BUILDINGS:
		var bid_k: String = str(bdict["id"])
		var b_boxes: Array = bdict["boxes"]
		var d_pos: Vector3 = bdict["door"]["pos"]
		var b_c: Vector3 = Vector3(b_boxes[0]["pos"].x, d_pos.y, b_boxes[0]["pos"].z)
		building_centers[bid_k] = b_c
		building_meta[bid_k] = bdict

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

		# 3b. Simulate walking inside -> interior stays visible, WindowButton stays hidden across room (>2.2m), appears ONLY within <=2.2m of a specific window
		if float(scene_inst.call("get_window_proximity_radius")) > 2.201:
			push_error("Window proximity radius must be <= 2.2m, got " + str(scene_inst.call("get_window_proximity_radius")))
			quit(1)
			return
		scene_inst.call("set_building_inside_state", bid, true)
		door._on_prox_exited(player)
		await physics_frame
		await process_frame
		if not inode.visible:
			push_error("Interior unexpectedly hid while player inside " + bid)
			quit(1)
			return
		if win_btn.visible:
			push_error("WindowButton must NOT appear from across the room (> 2.2m) inside " + bid)
			quit(1)
			return

		var w0: WindowShutter = wins[0] as WindowShutter
		var win_inward := (-w0.global_transform.basis.z).normalized()
		var win_floor_y := w0.global_position.y - 0.72
		# Stand 1.1m beside w0 (within <= 2.2m)
		player.global_position = Vector3(w0.global_position.x, win_floor_y, w0.global_position.z) + win_inward * 1.1
		await physics_frame
		await process_frame
		if not win_btn.visible or hud.is_windows_open_state() or win_btn.tooltip_text != "Open Window" or scene_inst.call("get_near_window") != w0:
			push_error("WindowButton failed to show 'Open Window' beside window in " + bid + " (vis=%s tip=%s)" % [win_btn.visible, win_btn.tooltip_text])
			quit(1)
			return
		win_btn.pressed.emit()
		await physics_frame
		await process_frame
		if not w0.is_open() or not hud.is_windows_open_state() or win_btn.tooltip_text != "Close Window":
			push_error("WindowButton failed to open specific window & switch prompt to 'Close Window' in " + bid)
			quit(1)
			return
		for wi in range(1, wins.size()):
			var wk := wins[wi] as WindowShutter
			if wk.global_position.distance_to(w0.global_position) > 3.5 and wk.is_open():
				push_error("WindowButton unexpectedly opened distant window across room in " + bid)
				quit(1)
				return
		# Step across the room to building center (> 2.2m from ALL windows) -> WindowButton hides
		player.global_position = building_centers[bid]
		await physics_frame
		await process_frame
		if win_btn.visible or scene_inst.call("get_near_window") != null:
			push_error("WindowButton stayed visible across the room (> 2.2m) in " + bid)
			quit(1)
			return
		player.global_position = start_pos
		for _pf in 3:
			await physics_frame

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
		print("[BUILDING OK] ", bid, " windows=", wins.size(), " -> 2.2m window trigger & culled/door lifecycle verified")

	# 4. Verify solid live-interior floor colliders inside ALL 19 enterable buildings + Dojo wing + 2F floors!
	var space: PhysicsDirectSpaceState3D = scene_inst.get_world_3d().direct_space_state
	for bid in bids:
		var cpos: Vector3 = building_centers[bid]
		var fq := PhysicsRayQueryParameters3D.create(cpos + Vector3(0.0, 1.5, 0.0), cpos + Vector3(0.0, -1.2, 0.0))
		var fhit: Dictionary = space.intersect_ray(fq)
		if fhit.is_empty():
			push_error("Missing live interior 1F floor collision in " + bid + " at " + str(cpos))
			quit(1)
			return
		if bid == "Sect_Council_Hall" and absf(fhit.position.y - 12.64) > 0.08:
			push_error("Sect_Council_Hall floor/tatami height mismatch (buried deck?): hit_y=" + str(fhit.position.y))
			quit(1)
			return
		# Verify 2F floor collision on every 2-story village house (box size.y > 5.0)
		var b_sz: Vector3 = building_meta[bid]["boxes"][0]["size"]
		if not (bid in ["Cliff_Shrine", "Sect_Council_Hall", "Tavern"]) and b_sz.y > 5.0:
			var sc_est: float = float(building_meta[bid]["door"]["h"]) / 2.50
			var f2_y: float = cpos.y + 3.15 * sc_est
			var f2_pt := Vector3(cpos.x, f2_y, cpos.z)
			var f2q := PhysicsRayQueryParameters3D.create(f2_pt + Vector3(0.0, 1.2, 0.0), f2_pt + Vector3(0.0, -0.8, 0.0))
			var f2hit: Dictionary = space.intersect_ray(f2q)
			if f2hit.is_empty() or absf(f2hit.position.y - f2_y) > 0.25:
				push_error("Missing 2F floor collision in %s at y=%.2f (hit=%s)" % [bid, f2_y, str(f2hit)])
				quit(1)
				return
		print("[LIVE INTERIOR FLOOR OK] ", bid, " 1F hit_y=", fhit.position.y)

	# Dojo wing floor + King's House 2F + Tavern 2F floor & stair RampCol checks
	var extra_floor_checks := {
		"Mansion_Dojo_Wing": Vector3(-95.0, 12.10, 3.5),
		"Sect_Council_Hall_2F_East": Vector3(-92.5, 18.40, -12.5),
		"Sect_Council_Hall_2F_Walkway": Vector3(-89.2, 18.40, -6.4),
		"Sect_Council_Hall_2F_Balcony": Vector3(-87.8, 18.40, -9.5),
		"Tavern_2F_Room": Vector3(-25.0, 6.60, -18.0),
		"Tavern_2F_Landing": Vector3(-24.3, 6.60, -11.65),
	}
	for ename in extra_floor_checks:
		var ept: Vector3 = extra_floor_checks[ename]
		var eq := PhysicsRayQueryParameters3D.create(ept + Vector3(0.0, 1.2, 0.0), ept + Vector3(0.0, -0.8, 0.0))
		var ehit: Dictionary = space.intersect_ray(eq)
		if ehit.is_empty() or absf(ehit.position.y - ept.y) > 0.25:
			push_error("Missing floor collision in %s at %s (hit=%s)" % [ename, str(ept), str(ehit)])
			quit(1)
			return
		print("[2F/WING FLOOR OK] ", ename, " hit_y=", ehit.position.y)

	# Verify reachable 2F stair RampCols (layer 8) & clear 2F stair landing entrances in King's House & Tavern
	var stair_2f_probes := {
		"Sect_Council_Hall_Flight1": Vector3(-89.02, 14.02, -3.80),
		"Sect_Council_Hall_Flight2": Vector3(-93.80, 16.92, -3.80),
		"Tavern_Flight1": Vector3(-28.35, 3.38, -12.55),
		"Tavern_Flight2": Vector3(-25.82, 5.55, -11.65),
	}
	for sname in stair_2f_probes:
		var spt: Vector3 = stair_2f_probes[sname]
		var sq := PhysicsRayQueryParameters3D.create(spt + Vector3(0.0, 1.8, 0.0), spt + Vector3(0.0, -1.8, 0.0), 8)
		var shit: Dictionary = space.intersect_ray(sq)
		if shit.is_empty():
			push_error("Missing walkable 2F stair RampCol (layer 8) for " + sname + " at " + str(spt))
			quit(1)
			return
		print("[2F STAIR RAMP OK] ", sname, " hit_y=", shit.position.y)

	# Verify 2F stair landing exits & 2F balcony doorways have zero blocking railings/walls
	var upper_passages := [
		["Sect_Council_Hall_2F_Landing_Exit", Vector3(-95.35, 18.40, -3.80), Vector3(-96.35, 18.40, -3.80), [-0.4, 0.0, 0.4], true],
		["Sect_Council_Hall_2F_Balcony_Door", Vector3(-89.0, 18.40, -9.5), Vector3(-87.85, 18.40, -9.5), [-0.6, 0.0, 0.6], true],
		["Tavern_2F_Landing_Exit", Vector3(-25.3, 6.60, -11.65), Vector3(-23.6, 6.60, -11.65), [-0.4, 0.0, 0.4], false],
		["Tavern_2F_Balcony_Door", Vector3(-22.0, 6.60, -16.5), Vector3(-20.4, 6.60, -16.5), [-0.5, 0.0, 0.5], true],
	]
	for up_spec in upper_passages:
		var uname: String = str(up_spec[0])
		var u_from: Vector3 = up_spec[1]
		var u_to: Vector3 = up_spec[2]
		var offsets: Array = up_spec[3]
		var off_along_z: bool = bool(up_spec[4])
		for off_v in offsets:
			var o: float = float(off_v)
			var ovec := Vector3(0.0, 0.0, o) if off_along_z else Vector3(o, 0.0, 0.0)
			for h_v in [0.35, 0.85, 1.35, 1.85]:
				var h_off: float = float(h_v)
				var pq := PhysicsRayQueryParameters3D.create(u_from + ovec + Vector3(0.0, h_off, 0.0), u_to + ovec + Vector3(0.0, h_off, 0.0))
				pq.exclude = [player.get_rid()]
				var phit: Dictionary = space.intersect_ray(pq)
				if not phit.is_empty():
					push_error("Blocked upper passage %s at off=%.2f h=%.2f hit=%s pos=%s" % [uname, o, h_off, str(phit.collider), str(phit.position)])
					quit(1)
					return
		print("[2F PASSAGE CLEAR OK] ", uname)

	# 5. Verify unobstructed walk-through physics corridors (ground to >=2.15m) for ALL 19 building doorways + Mansion -> Dojo passage
	for bid in bids:
		var door: DoorPortal = scene_inst.call("get_building_door", bid)
		door._on_prox_entered(player)
		await physics_frame
		await physics_frame
		var d_in: Vector3 = (-door.global_transform.basis.z).normalized()
		var d_tan: Vector3 = door.global_transform.basis.x.normalized()
		for u_v in [-0.50, 0.0, 0.50]:
			var u: float = float(u_v)
			for h_v in [0.25, 0.50, 0.78, 1.05, 1.45, 1.85, 2.15]:
				var h_off: float = float(h_v)
				var p_from: Vector3 = door.global_position + d_tan * u + Vector3(0.0, h_off, 0.0) - d_in * 1.1
				var p_to: Vector3 = door.global_position + d_tan * u + Vector3(0.0, h_off, 0.0) + d_in * 1.1
				var dq := PhysicsRayQueryParameters3D.create(p_from, p_to)
				dq.exclude = [player.get_rid()]
				var dhit: Dictionary = space.intersect_ray(dq)
				if not dhit.is_empty():
					push_error("Blocked doorway collider in %s at u=%.2f h=%.2f hit=%s pos=%s" % [bid, u, h_off, str(dhit.collider), str(dhit.position)])
					quit(1)
					return
		door._on_prox_exited(player)
		await physics_frame
		print("[DOORWAY CLEAR OK] ", bid)

	# Verify Mansion Council Hall -> Dojo Wing doorway passage is unobstructed (zero blocking bars at ANY height!)
	scene_inst.call("set_building_inside_state", "Sect_Council_Hall", true)
	await physics_frame
	for dx_v in [-1.0, -0.5, 0.0, 0.5, 1.0]:
		var dx_off: float = float(dx_v)
		for h_v in [0.25, 0.40, 0.55, 0.76, 1.05, 1.45, 1.85, 2.15]:
			var h_off: float = float(h_v)
			var m_from := Vector3(-94.2 + dx_off, 12.60 + h_off, -2.5)
			var m_to := Vector3(-94.2 + dx_off, 12.60 + h_off, 2.2)
			var mq := PhysicsRayQueryParameters3D.create(m_from, m_to)
			mq.exclude = [player.get_rid()]
			var mhit: Dictionary = space.intersect_ray(mq)
			if not mhit.is_empty():
				push_error("Blocked Mansion->Dojo passage at x=%.2f h=%.2f hit=%s pos=%s" % [-94.2 + dx_off, h_off, str(mhit.collider), str(mhit.position)])
				quit(1)
				return
	scene_inst.call("set_building_inside_state", "Sect_Council_Hall", false)
	await physics_frame
	print("[DOJO PASSAGE CLEAR OK] Sect_Council_Hall -> Mansion_Dojo_Wing unobstructed")

	# Verify solid opaque double-sided interior materials in Tavern, Sect_Council_Hall & Village Houses
	for check_bid in ["Tavern", "Sect_Council_Hall", "Hero_Home", "Warrior_Dormitory", "Village_House_05"]:
		var inode: Node3D = scene_inst.call("get_interior_root", check_bid)
		for node in inode.find_children("*", "MeshInstance3D", true, false):
			var mi := node as MeshInstance3D
			if mi and mi.mesh:
				for si in range(mi.mesh.get_surface_count()):
					var mat := mi.get_active_material(si) as BaseMaterial3D
					if mat != null:
						if mat.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED:
							push_error("Interior %s mesh %s has non-opaque transparency=%d" % [check_bid, mi.name, mat.transparency])
							quit(1)
							return
						if mat.cull_mode != BaseMaterial3D.CULL_DISABLED:
							push_error("Interior %s mesh %s must be double-sided (CULL_DISABLED)" % [check_bid, mi.name])
							quit(1)
							return
	print("[INTERIOR MATERIALS OK] Tavern, Sect_Council_Hall & Village Houses solid opaque double-sided verified")

	# 6. Verify AI Companion sleeping on Village_House_14 2F bedroom futon, UI, gating & immersion
	var comp_interior: Node3D = scene_inst.call("get_interior_root", "Village_House_14")
	var companion_script := load("res://scripts/ai_companion.gd") as Script
	var companion: Node3D = null
	if comp_interior != null and companion_script != null:
		for node in comp_interior.find_children("*", "Node3D", true, false):
			if node.get_script() == companion_script:
				companion = node as Node3D
				break
	if companion == null:
		push_error("Village_House_14 interior missing AiCompanion node (must spawn indoors on 2F)")
		quit(1)
		return
	if not comp_interior.is_ancestor_of(companion):
		push_error("AiCompanion must live under Village_House_14 interior root, not outdoors")
		quit(1)
		return
	var comp_pos: Vector3 = companion.global_position
	# Parent house transform: pos (32.5, 10.5, -72.5), yaw -15 deg, scale 0.90; enlarged futon local (-2.343, 3.92, -0.406).
	if comp_pos.y < 13.85 or Vector2(comp_pos.x - 30.56, comp_pos.z + 73.40).length() > 1.0:
		push_error("AiCompanion not on Village_House_14 2F futon: pos=" + str(comp_pos))
		quit(1)
		return
	if comp_interior.visible:
		push_error("Village_House_14 interior should start culled/hidden until approached or entered")
		quit(1)
		return
	var comp_marker := scene_inst.find_child("CompanionDoorMarker", true, false) as Node3D
	if comp_marker == null:
		push_error("CompanionDoorMarker missing outside Village_House_14 front door")
		quit(1)
		return
	var comp_anim := companion.call("get_animation_player") as AnimationPlayer
	if comp_anim == null:
		push_error("AiCompanion model missing AnimationPlayer")
		quit(1)
		return
	for anim_name in ["Sleep", "WakeUp", "Idle", "Walk", "LookHands"]:
		if not comp_anim.has_animation(anim_name):
			push_error("AiCompanion animation missing: " + anim_name)
			quit(1)
			return
	if str(companion.call("get_state_name")) != "asleep" or comp_anim.current_animation != "Sleep":
		push_error("AiCompanion must start asleep in Sleep loop (state=%s anim=%s)" % [str(companion.call("get_state_name")), comp_anim.current_animation])
		quit(1)
		return
	for ui_name in ["TalkButton", "ChatBar", "LatestReplyLabel", "PersonaBadge", "InputField", "SendButton", "MuteButton", "MicButton", "DistanceTag"]:
		if companion.find_child(ui_name, true, false) == null:
			push_error("AiCompanion UI missing node: " + ui_name)
			quit(1)
			return
	var comp_prompt := str(companion.call("get_system_prompt"))
	if bool(companion.call("contains_immersion_breach", comp_prompt)):
		push_error("AiCompanion system prompt contains a fourth-wall term")
		quit(1)
		return
	if bool(companion.call("contains_immersion_breach", str(companion.call("_fallback_reply")))):
		push_error("AiCompanion fallback dialogue contains a fourth-wall term")
		quit(1)
		return
	companion.call("speak_text", "Hello")
	companion.call("set_persona", "sharp")
	if str(companion.call("get_persona")) != "sharp":
		push_error("AiCompanion dual persona switch failed")
		quit(1)
		return
	companion.call("set_persona", "soft")
	if not bool(companion.call("has_valid_api_key")):
		scene_inst.call("set_building_inside_state", "Village_House_14", true)
		player.global_position = comp_pos + Vector3(0.0, -0.25, 0.9)
		await physics_frame
		await process_frame
		await process_frame
		var talk_btn := companion.find_child("TalkButton", true, false) as Button
		if talk_btn == null or not talk_btn.visible:
			push_error("AiCompanion Talk button should show only when near her")
			quit(1)
			return
		talk_btn.pressed.emit()
		await process_frame
		var wake_hint := companion.find_child("WakeHintLabel", true, false) as Label
		if wake_hint == null or not wake_hint.visible or wake_hint.text != "Connect an API key in Settings to wake her":
			push_error("AiCompanion no-key wake hint mismatch")
			quit(1)
			return
		if str(companion.call("get_state_name")) != "asleep" or comp_anim.current_animation != "Sleep":
			push_error("AiCompanion woke without a configured API key")
			quit(1)
			return
		scene_inst.call("set_building_inside_state", "Village_House_14", false)
		player.global_position = start_pos
		await physics_frame
		await process_frame
		if comp_interior.visible and not companion.is_visible_in_tree():
			push_error("AiCompanion visibility out of sync with Village_House_14 interior")
			quit(1)
			return
	print("[AI COMPANION OK] loc=Village_House_14_2F_Futon pos=", comp_pos, " anims=5 start=Sleep UI=9 dual_persona=ok")

	# v26 checks: outline shader, lighting/color polish, companion cel/sleep, player futon Day/Night
	if load("res://shaders/hero_outline.gdshader") == null:
		push_error("hero_outline.gdshader failed to load")
		quit(1)
		return
	if wenv == null or wenv.environment == null or absf(wenv.environment.tonemap_exposure - 1.00) > 0.05 or wenv.environment.fog_sky_affect != 0.0:
		push_error("v26 WorldEnvironment lighting polish mismatch")
		quit(1)
		return
	var comp_cel_ok := false
	for cn in companion.find_children("*", "MeshInstance3D", true, false):
		var cmi := cn as MeshInstance3D
		if cmi != null and cmi.mesh != null:
			for si in range(cmi.mesh.get_surface_count()):
				var cm := cmi.get_surface_override_material(si) as ShaderMaterial
				if cm != null and cm.shader != null and cm.next_pass != null:
					comp_cel_ok = true
	if not comp_cel_ok or companion.find_child("SleepButton", true, false) == null:
		push_error("v26 AiCompanion cel shader/outline or SleepButton missing")
		quit(1)
		return
	companion.call("put_to_sleep")
	var hh_futon: Variant = scene_inst.call("get_futon_world_pos", "Hero_Home")
	if not (hh_futon is Vector3):
		push_error("v26 Hero_Home futon position missing")
		quit(1)
		return
	scene_inst.call("set_building_inside_state", "Hero_Home", true)
	player.global_position = (hh_futon as Vector3) + Vector3(0.0, 0.1, 0.5)
	await physics_frame
	await process_frame
	var hud_sleep_btn := hud.call("get_sleep_button") as Button
	if hud_sleep_btn == null or not hud_sleep_btn.visible:
		push_error("v26 player SleepButton not visible near Hero_Home futon")
		quit(1)
		return
	scene_inst.call("toggle_day_night", true)
	if not bool(scene_inst.call("is_night_mode")) or wenv.environment.fog_sky_affect != 0.0:
		push_error("v26 Night mode toggle failed")
		quit(1)
		return
	scene_inst.call("toggle_day_night", true)
	if bool(scene_inst.call("is_night_mode")):
		push_error("v26 Day mode restore failed")
		quit(1)
		return
	scene_inst.call("set_building_inside_state", "Hero_Home", false)
	player.global_position = start_pos
	print("[V26 OK] cel+outline+resleep+futon_day_night+lighting_polish")

	print("[ALL CHECKS PASSED]")
	quit(0)
