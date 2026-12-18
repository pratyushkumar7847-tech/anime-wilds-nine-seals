class_name RoyalLift
extends Node3D

# Royal Palace Lift inside Sect_Council_Hall (King's Mansion)
const FLOOR_1_Y := 12.60
const FLOOR_2_Y := 18.40
const RIDE_DURATION := 2.6
const BOARD_DELAY := 0.65
const PLAT_W := 1.72
const PLAT_D := 1.92

var _player: CharacterBody3D = null
var _cabin: AnimatableBody3D = null
var _status_lbl: Label3D = null
var _floor_idx: int = 0
var _moving: bool = false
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
	var mat_wood := _make_mat(Color(0.26, 0.14, 0.08), 0.55)
	var mat_red := _make_mat(Color(0.68, 0.12, 0.12), 0.40)
	var mat_gold := _make_mat(Color(0.88, 0.70, 0.22), 0.28, 0.65)
	var mat_glow := _make_mat(Color(1.0, 0.90, 0.55), 0.2, 0.0, Color(1.0, 0.78, 0.35), 2.2)

	var rail_h := (FLOOR_2_Y - FLOOR_1_Y) + 2.8
	for sx in [-PLAT_W * 0.5 - 0.05, PLAT_W * 0.5 + 0.05]:
		for sz in [-PLAT_D * 0.5 - 0.05, PLAT_D * 0.5 + 0.05]:
			_add_box(self, Vector3(sx, rail_h * 0.5, sz), Vector3(0.055, rail_h, 0.055), mat_gold)

	_cabin = AnimatableBody3D.new()
	_cabin.name = "RoyalLiftCabin"
	_cabin.sync_to_physics = true
	_cabin.collision_layer = 1
	_cabin.collision_mask = 0
	add_child(_cabin)

	var col_shape := CollisionShape3D.new()
	var box_sh := BoxShape3D.new()
	box_sh.size = Vector3(PLAT_W, 0.16, PLAT_D)
	col_shape.shape = box_sh
	col_shape.position = Vector3(0.0, -0.08, 0.0)
	_cabin.add_child(col_shape)

	_add_box(_cabin, Vector3(0.0, -0.08, 0.0), Vector3(PLAT_W, 0.14, PLAT_D), mat_wood)
	_add_box(_cabin, Vector3(0.0, 0.004, 0.0), Vector3(PLAT_W - 0.24, 0.012, PLAT_D - 0.24), mat_red)
	_add_box(_cabin, Vector3(0.0, -0.005, 0.0), Vector3(PLAT_W + 0.03, 0.04, PLAT_D + 0.03), mat_gold)

	var ch := 2.42
	for sx in [-PLAT_W * 0.46, PLAT_W * 0.46]:
		for sz in [-PLAT_D * 0.46, PLAT_D * 0.46]:
			_add_box(_cabin, Vector3(sx, ch * 0.5, sz), Vector3(0.09, ch, 0.09), mat_red)
			_add_box(_cabin, Vector3(sx, 0.08, sz), Vector3(0.13, 0.16, 0.13), mat_gold)
			_add_box(_cabin, Vector3(sx, ch - 0.08, sz), Vector3(0.13, 0.16, 0.13), mat_gold)
	_add_box(_cabin, Vector3(0.0, ch + 0.04, 0.0), Vector3(PLAT_W + 0.10, 0.10, PLAT_D + 0.10), mat_wood)
	_add_box(_cabin, Vector3(0.0, ch + 0.10, 0.0), Vector3(PLAT_W - 0.10, 0.06, PLAT_D - 0.10), mat_gold)

	_add_box(_cabin, Vector3(PLAT_W * 0.46, 0.86, 0.0), Vector3(0.06, 0.07, PLAT_D - 0.12), mat_gold)
	_add_box(_cabin, Vector3(0.0, 0.86, -PLAT_D * 0.46), Vector3(PLAT_W - 0.12, 0.07, 0.06), mat_gold)

	for lz in [-0.52, 0.52]:
		_add_box(_cabin, Vector3(0.0, ch - 0.20, lz), Vector3(0.16, 0.24, 0.16), mat_glow)

	_status_lbl = Label3D.new()
	_status_lbl.text = "रॉयल लिफ्ट • 1F (अंदर आओ)"
	_status_lbl.position = Vector3(0.0, 2.15, PLAT_D * 0.48)
	_status_lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_status_lbl.font_size = 34
	_status_lbl.pixel_size = 0.0045
	_status_lbl.modulate = Color(1.0, 0.90, 0.45)
	_status_lbl.outline_size = 8
	_cabin.add_child(_status_lbl)


func _start_move(to_floor: int) -> void:
	_floor_idx = to_floor
	_start_y = _cabin.global_position.y
	_target_y = FLOOR_2_Y if to_floor == 1 else FLOOR_1_Y
	_move_t = 0.0
	_moving = true
	_board_timer = 0.0
	if _status_lbl != null:
		_status_lbl.text = "▲ 2F जा रहे हैं..." if to_floor == 1 else "▼ 1F जा रहे हैं..."


func _physics_process(delta: float) -> void:
	if _cabin == null or _player == null or not is_visible_in_tree():
		return

	if _moving:
		_move_t = minf(1.0, _move_t + delta / RIDE_DURATION)
		var smooth := _move_t * _move_t * (3.0 - 2.0 * _move_t)
		var next_y := lerpf(_start_y, _target_y, smooth)
		var dy := next_y - _cabin.global_position.y
		_cabin.global_position.y = next_y
		if _is_player_on_platform(0.65):
			_player.global_position.y += dy
		if _move_t >= 1.0:
			_moving = false
			_wait_for_exit = true
			if _status_lbl != null:
				_status_lbl.text = "रॉयल लिफ्ट • 2F" if _floor_idx == 1 else "रॉयल लिफ्ट • 1F"
		return

	var on_plat := _is_player_on_platform(0.45)
	if _wait_for_exit:
		if not on_plat:
			_wait_for_exit = false
		return

	if on_plat:
		_board_timer += delta
		if _status_lbl != null:
			_status_lbl.text = "▲ ऊपर जा रहे हैं..." if _floor_idx == 0 else "▼ नीचे जा रहे हैं..."
		if _board_timer >= BOARD_DELAY:
			_start_move(1 - _floor_idx)
		return
	else:
		_board_timer = 0.0

	var pxz := Vector2(_player.global_position.x, _player.global_position.z)
	if pxz.distance_to(_shaft_center_xz) < 2.6:
		var py := _player.global_position.y
		if _floor_idx == 1 and absf(py - FLOOR_1_Y) < 1.2:
			_start_move(0)
			if _status_lbl != null:
				_status_lbl.text = "▼ लिफ्ट आ रही है..."
		elif _floor_idx == 0 and absf(py - FLOOR_2_Y) < 1.2:
			_start_move(1)
			if _status_lbl != null:
				_status_lbl.text = "▲ लिफ्ट आ रही है..."


func _is_player_on_platform(y_tol: float) -> bool:
	var p := _player.global_position
	var c := _cabin.global_position
	return (
		absf(p.x - c.x) <= PLAT_W * 0.48
		and absf(p.z - c.z) <= PLAT_D * 0.48
		and absf(p.y - c.y) <= y_tol
	)
