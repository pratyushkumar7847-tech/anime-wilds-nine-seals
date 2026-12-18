class_name RoyalLift
extends Node3D

# Luxury Royal Palace Lift inside Sect_Council_Hall (King's Mansion)
const FLOOR_1_Y := 12.60
const FLOOR_2_Y := 18.40
const RIDE_DURATION := 2.8
const BOARD_DELAY := 1.0
const PLAT_W := 1.74  # along Godot X (Blender Y)
const PLAT_D := 1.94  # along Godot Z (Blender X)

var _player: CharacterBody3D = null
var _cabin: AnimatableBody3D = null
var _status_lbl: Label3D = null
var _floor_idx: int = 0        # 0 = 1F, 1 = 2F
var _moving: bool = false
var _player_riding: bool = false
var _move_t: float = 0.0
var _start_y: float = FLOOR_1_Y
var _target_y: float = FLOOR_1_Y
var _board_timer: float = 0.0
var _wait_for_exit: bool = false
var _shaft_center_xz: Vector2 = Vector2(-89.25, -14.60)


func setup(player_ref: CharacterBody3D, center_xz: Vector2 = Vector2(-89.25, -14.60)) -> void:
	_player = player_ref
	_shaft_center_xz = center_xz
	global_position = Vector3(center_xz.x, FLOOR_1_Y, center_xz.y)
	_build_visuals()


func _make_mat(col: Color, rough: float = 0.45, metal: float = 0.0, emit: Color = Color.BLACK, emit_e: float = 0.0) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.roughness = rough
	m.metallic = metal
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
	if emit_e > 0.0:
		m.emission_enabled = true
		m.emission = emit
		m.emission_energy_multiplier = emit_e
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	return m


func _add_box(parent: Node3D, pos: Vector3, sz: Vector3, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = sz
	mi.mesh = bm
	mi.material_override = mat
	mi.position = pos
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mi)
	return mi


func _build_visuals() -> void:
	var mat_wood := _make_mat(Color(0.24, 0.13, 0.07), 0.52)
	var mat_cedar := _make_mat(Color(0.36, 0.21, 0.12), 0.48)
	var mat_red := _make_mat(Color(0.64, 0.11, 0.11), 0.38)
	var mat_carpet := _make_mat(Color(0.54, 0.08, 0.10), 0.78)
	var mat_bronze := _make_mat(Color(0.28, 0.22, 0.14), 0.36, 0.55)
	var mat_gold := _make_mat(Color(0.84, 0.66, 0.22), 0.28, 0.62)
	var mat_glow := _make_mat(Color(1.0, 0.90, 0.58), 0.2, 0.0, Color(1.0, 0.78, 0.38), 1.9)

	var shaft_h := FLOOR_2_Y - FLOOR_1_Y  # 5.80m

	# --- 1F & 2F Static Royal Shaft Framing ---
	# 4 sleek dark-bronze guide tracks with thin gold inlay (1F to 2F archway top)
	var rail_h := shaft_h + 2.85
	for sx in [-PLAT_W * 0.5 - 0.06, PLAT_W * 0.5 + 0.06]:
		for sz in [-PLAT_D * 0.5 - 0.06, PLAT_D * 0.5 + 0.06]:
			_add_box(self, Vector3(sx, rail_h * 0.5, sz), Vector3(0.08, rail_h, 0.08), mat_bronze)
			_add_box(self, Vector3(sx, rail_h * 0.5, sz), Vector3(0.095, rail_h, 0.025), mat_gold)

	# 1F floor threshold frame (carved dark wood + gold bevel)
	for sx in [-PLAT_W * 0.5 - 0.06, PLAT_W * 0.5 + 0.06]:
		_add_box(self, Vector3(sx, 0.015, 0.0), Vector3(0.11, 0.03, PLAT_D + 0.24), mat_wood)
	for sz in [-PLAT_D * 0.5 - 0.06, PLAT_D * 0.5 + 0.06]:
		_add_box(self, Vector3(0.0, 0.015, sz), Vector3(PLAT_W + 0.24, 0.03, 0.11), mat_wood)

	# 2F Royal Archway / Crown Enclosure (so 2F looks like a grand palace elevator lobby!)
	var y2 := shaft_h
	# 2F shaft collar trim
	for sx in [-PLAT_W * 0.5 - 0.06, PLAT_W * 0.5 + 0.06]:
		_add_box(self, Vector3(sx, y2 - 0.02, 0.0), Vector3(0.14, 0.14, PLAT_D + 0.26), mat_wood)
		_add_box(self, Vector3(sx, y2 + 0.055, 0.0), Vector3(0.10, 0.02, PLAT_D + 0.22), mat_gold)
	for sz in [-PLAT_D * 0.5 - 0.06, PLAT_D * 0.5 + 0.06]:
		_add_box(self, Vector3(0.0, y2 - 0.02, sz), Vector3(PLAT_W + 0.26, 0.14, 0.14), mat_wood)
		_add_box(self, Vector3(0.0, y2 + 0.055, sz), Vector3(PLAT_W + 0.22, 0.02, 0.10), mat_gold)
	# 2F overhead palace archway beams + gold crest at Y = y2 + 2.70
	for sx in [-PLAT_W * 0.5 - 0.06, PLAT_W * 0.5 + 0.06]:
		_add_box(self, Vector3(sx, y2 + 2.72, 0.0), Vector3(0.14, 0.18, PLAT_D + 0.34), mat_red)
		_add_box(self, Vector3(sx, y2 + 2.84, 0.0), Vector3(0.18, 0.08, PLAT_D + 0.42), mat_wood)
	for sz in [-PLAT_D * 0.5 - 0.06, PLAT_D * 0.5 + 0.06]:
		_add_box(self, Vector3(0.0, y2 + 2.72, sz), Vector3(PLAT_W + 0.34, 0.18, 0.14), mat_red)
		_add_box(self, Vector3(0.0, y2 + 2.84, sz), Vector3(PLAT_W + 0.42, 0.08, 0.18), mat_wood)
	_add_box(self, Vector3(0.0, y2 + 2.74, PLAT_D * 0.5 + 0.08), Vector3(0.56, 0.24, 0.06), mat_gold)

	# --- Moving Royal Lift Cabin ---
	_cabin = AnimatableBody3D.new()
	_cabin.name = "RoyalLiftCabin"
	_cabin.sync_to_physics = true
	_cabin.collision_layer = 1
	_cabin.collision_mask = 0
	add_child(_cabin)

	# Solid platform collider (top flush at local Y = 0.0)
	var col_shape := CollisionShape3D.new()
	var box_sh := BoxShape3D.new()
	box_sh.size = Vector3(PLAT_W, 0.18, PLAT_D)
	col_shape.shape = box_sh
	col_shape.position = Vector3(0.0, -0.09, 0.0)
	_cabin.add_child(col_shape)

	# Double-deck carved platform + royal crimson carpet + gold border inlay
	_add_box(_cabin, Vector3(0.0, -0.10, 0.0), Vector3(PLAT_W + 0.04, 0.14, PLAT_D + 0.04), mat_wood)
	_add_box(_cabin, Vector3(0.0, -0.02, 0.0), Vector3(PLAT_W, 0.04, PLAT_D), mat_cedar)
	_add_box(_cabin, Vector3(0.0, -0.025, 0.0), Vector3(PLAT_W + 0.06, 0.035, PLAT_D + 0.06), mat_gold)
	_add_box(_cabin, Vector3(0.0, 0.005, 0.0), Vector3(PLAT_W - 0.26, 0.012, PLAT_D - 0.26), mat_carpet)
	# Gold carpet border strips
	_add_box(_cabin, Vector3(0.0, 0.008, -(PLAT_D - 0.28) * 0.5), Vector3(PLAT_W - 0.26, 0.012, 0.04), mat_gold)
	_add_box(_cabin, Vector3(0.0, 0.008, (PLAT_D - 0.28) * 0.5), Vector3(PLAT_W - 0.26, 0.012, 0.04), mat_gold)
	_add_box(_cabin, Vector3(-(PLAT_W - 0.28) * 0.5, 0.008, 0.0), Vector3(0.04, 0.012, PLAT_D - 0.26), mat_gold)
	_add_box(_cabin, Vector3((PLAT_W - 0.28) * 0.5, 0.008, 0.0), Vector3(0.04, 0.012, PLAT_D - 0.26), mat_gold)

	# 4 ornate crimson-lacquer palace pillars with gold bases & capitals (2.46m headroom)
	var ch := 2.46
	for sx in [-PLAT_W * 0.46, PLAT_W * 0.46]:
		for sz in [-PLAT_D * 0.46, PLAT_D * 0.46]:
			_add_box(_cabin, Vector3(sx, ch * 0.5, sz), Vector3(0.095, ch, 0.095), mat_red)
			_add_box(_cabin, Vector3(sx, 0.10, sz), Vector3(0.14, 0.20, 0.14), mat_gold)
			_add_box(_cabin, Vector3(sx, ch - 0.10, sz), Vector3(0.14, 0.18, 0.14), mat_gold)

	# Carved palace balustrades on wall-facing sides ONLY (South +X and East -Z); North & West stay wide open!
	# South (+X) balustrade
	_add_box(_cabin, Vector3(PLAT_W * 0.46, 0.30, 0.0), Vector3(0.05, 0.46, PLAT_D - 0.18), mat_wood)
	_add_box(_cabin, Vector3(PLAT_W * 0.46, 0.88, 0.0), Vector3(0.08, 0.07, PLAT_D - 0.10), mat_red)
	_add_box(_cabin, Vector3(PLAT_W * 0.46, 0.92, 0.0), Vector3(0.09, 0.025, PLAT_D - 0.08), mat_gold)
	for bz in [-0.56, -0.28, 0.0, 0.28, 0.56]:
		_add_box(_cabin, Vector3(PLAT_W * 0.46, 0.68, bz), Vector3(0.04, 0.36, 0.04), mat_gold)
	# East (-Z) balustrade
	_add_box(_cabin, Vector3(0.0, 0.30, -PLAT_D * 0.46), Vector3(PLAT_W - 0.18, 0.46, 0.05), mat_wood)
	_add_box(_cabin, Vector3(0.0, 0.88, -PLAT_D * 0.46), Vector3(PLAT_W - 0.10, 0.07, 0.08), mat_red)
	_add_box(_cabin, Vector3(0.0, 0.92, -PLAT_D * 0.46), Vector3(PLAT_W - 0.08, 0.025, 0.09), mat_gold)
	for bx in [-0.50, -0.25, 0.0, 0.25, 0.50]:
		_add_box(_cabin, Vector3(bx, 0.68, -PLAT_D * 0.46), Vector3(0.04, 0.36, 0.04), mat_gold)

	# Tiered Japanese Palace Pagoda Canopy Roof on top of cabin
	_add_box(_cabin, Vector3(0.0, ch + 0.03, 0.0), Vector3(PLAT_W + 0.12, 0.09, PLAT_D + 0.12), mat_red)
	_add_box(_cabin, Vector3(0.0, ch + 0.11, 0.0), Vector3(PLAT_W + 0.02, 0.08, PLAT_D + 0.02), mat_wood)
	_add_box(_cabin, Vector3(0.0, ch + 0.19, 0.0), Vector3(PLAT_W - 0.34, 0.09, PLAT_D - 0.34), mat_cedar)
	_add_box(_cabin, Vector3(0.0, ch + 0.26, 0.0), Vector3(PLAT_W - 0.72, 0.08, PLAT_D - 0.72), mat_gold)

	# 4 framed warm paper lanterns nestled cleanly in upper corners under canopy
	for lx in [-PLAT_W * 0.34, PLAT_W * 0.34]:
		for lz in [-PLAT_D * 0.34, PLAT_D * 0.34]:
			_add_box(_cabin, Vector3(lx, ch - 0.13, lz), Vector3(0.14, 0.18, 0.14), mat_glow)
			_add_box(_cabin, Vector3(lx, ch - 0.03, lz), Vector3(0.17, 0.035, 0.17), mat_wood)
			_add_box(_cabin, Vector3(lx, ch - 0.23, lz), Vector3(0.17, 0.035, 0.17), mat_wood)

	# Clean royal status plaque mounted neatly on the open West canopy fascia
	_status_lbl = Label3D.new()
	_status_lbl.text = "👑 रॉयल लिफ्ट • 1F"
	_status_lbl.position = Vector3(0.0, ch + 0.03, PLAT_D * 0.5 + 0.09)
	_status_lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_status_lbl.font_size = 32
	_status_lbl.pixel_size = 0.0042
	_status_lbl.modulate = Color(1.0, 0.92, 0.52)
	_status_lbl.outline_size = 9
	_cabin.add_child(_status_lbl)


func _start_move(to_floor: int, carry_player: bool) -> void:
	_floor_idx = to_floor
	_start_y = _cabin.global_position.y
	_target_y = FLOOR_2_Y if to_floor == 1 else FLOOR_1_Y
	_move_t = 0.0
	_moving = true
	_player_riding = carry_player
	_board_timer = 0.0
	if _player_riding and _player != null:
		# Gently pull player inside safe inner margin so capsule never snags on 2F floor rim!
		var c := _cabin.global_position
		_player.global_position.x = clampf(_player.global_position.x, c.x - PLAT_W * 0.34, c.x + PLAT_W * 0.34)
		_player.global_position.z = clampf(_player.global_position.z, c.z - PLAT_D * 0.34, c.z + PLAT_D * 0.34)
		_player.global_position.y = c.y + 0.02
		_player.velocity.y = 0.0
	if _status_lbl != null:
		_status_lbl.text = "▲ 2F जा रहे हैं..." if to_floor == 1 else "▼ 1F जा रहे हैं..."


func _physics_process(delta: float) -> void:
	if _cabin == null or _player == null or not is_visible_in_tree():
		return

	if _moving:
		_move_t = minf(1.0, _move_t + delta / RIDE_DURATION)
		var smooth := _move_t * _move_t * (3.0 - 2.0 * _move_t)
		var next_y := lerpf(_start_y, _target_y, smooth)
		_cabin.global_position.y = next_y
		if _player_riding:
			# Lock player cleanly to cabin Y + safe XZ margin during the entire ride (never left behind on 2F!)
			var c := _cabin.global_position
			_player.global_position.x = clampf(_player.global_position.x, c.x - PLAT_W * 0.36, c.x + PLAT_W * 0.36)
			_player.global_position.z = clampf(_player.global_position.z, c.z - PLAT_D * 0.36, c.z + PLAT_D * 0.36)
			_player.global_position.y = next_y + 0.02
			_player.velocity.y = 0.0
		if _move_t >= 1.0:
			_moving = false
			_player_riding = false
			_wait_for_exit = true
			if _status_lbl != null:
				_status_lbl.text = "👑 रॉयल लिफ्ट • 2F" if _floor_idx == 1 else "👑 रॉयल लिफ्ट • 1F"
		return

	var on_plat := _is_player_on_platform(0.65)
	if _wait_for_exit:
		if not on_plat:
			_wait_for_exit = false
		return

	if on_plat:
		_board_timer += delta
		if _status_lbl != null:
			_status_lbl.text = "▲ ऊपर जा रहे हैं..." if _floor_idx == 0 else "▼ नीचे जा रहे हैं..."
		if _board_timer >= BOARD_DELAY:
			_start_move(1 - _floor_idx, true)
		return
	else:
		_board_timer = 0.0

	# Auto-call when standing right outside the shaft on the OTHER floor
	var pxz := Vector2(_player.global_position.x, _player.global_position.z)
	var dist := pxz.distance_to(_shaft_center_xz)
	if dist > 1.05 and dist < 2.8:
		var py := _player.global_position.y
		if _floor_idx == 1 and absf(py - FLOOR_1_Y) < 1.2:
			_start_move(0, false)
			if _status_lbl != null:
				_status_lbl.text = "▼ लिफ्ट आ रही है..."
		elif _floor_idx == 0 and absf(py - FLOOR_2_Y) < 1.2:
			_start_move(1, false)
			if _status_lbl != null:
				_status_lbl.text = "▲ लिफ्ट आ रही है..."


func _is_player_on_platform(y_tol: float) -> bool:
	var p := _player.global_position
	var c := _cabin.global_position
	return (
		absf(p.x - c.x) <= PLAT_W * 0.50
		and absf(p.z - c.z) <= PLAT_D * 0.50
		and absf(p.y - c.y) <= y_tol
	)
