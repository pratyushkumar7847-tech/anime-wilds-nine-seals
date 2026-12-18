extends Node3D
class_name WindowShutter

signal window_tapped(building_id: String)

@export var window_width: float = 2.0
@export var window_height: float = 1.4
@export var window_style: String = "shoji"
@export var building_id: String = ""

var _is_open: bool = false
var _inside_enabled: bool = false
var _tween: Tween = null
var _left_leaf: Node3D = null
var _right_leaf: Node3D = null
var _tap_area: Area3D = null

var _tex_wood_dark: Texture2D = preload("res://assets/textures/zone01/tex_wood_dark.png")
var _tex_wood_warm: Texture2D = preload("res://assets/textures/zone01/tex_wood_warm.png")
var _tex_shoji: Texture2D = preload("res://assets/textures/zone01/tex_shoji_paper.png")

static var _shared_mats: Dictionary = {}


func _ready() -> void:
	_build_shutter_assembly()
	_build_tap_area()


func _get_shared_mat(key: String, tex: Texture2D, rough: float = 0.80, emit_strength: float = 0.0) -> StandardMaterial3D:
	if _shared_mats.has(key):
		return _shared_mats[key] as StandardMaterial3D
	var mat := StandardMaterial3D.new()
	mat.albedo_texture = tex
	mat.roughness = rough
	mat.metallic = 0.0
	# Shoji/wood shutters are always opaque double-sided panels (never see-through)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
	mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_OPAQUE_ONLY
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	if emit_strength > 0.0:
		mat.emission_enabled = true
		mat.emission = Color(0.96, 0.88, 0.72)
		mat.emission_energy_multiplier = emit_strength
	_shared_mats[key] = mat
	return mat


func _build_shutter_assembly() -> void:
	var frame_mat := _get_shared_mat("frame", _tex_wood_dark, 0.82)
	var panel_mat := _get_shared_mat("shoji_opaque", _tex_shoji, 0.86, 0.08) if window_style == "shoji" else _get_shared_mat("wood", _tex_wood_warm, 0.78)

	var hw := window_width * 0.5
	var leaf_w := hw

	# Thin perimeter sill & lintel frame (cast_shadow = OFF for Android FPS)
	var sill := MeshInstance3D.new()
	var sm := BoxMesh.new()
	sm.size = Vector3(window_width + 0.14, 0.07, 0.24)
	sill.mesh = sm
	sill.material_override = frame_mat
	sill.position = Vector3(0.0, 0.02, 0.0)
	sill.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(sill)

	var lintel := MeshInstance3D.new()
	var lm := BoxMesh.new()
	lm.size = Vector3(window_width + 0.14, 0.07, 0.24)
	lintel.mesh = lm
	lintel.material_override = frame_mat
	lintel.position = Vector3(0.0, window_height - 0.02, 0.0)
	lintel.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(lintel)

	# Hinged opaque shutter leaves swinging outward (+Z) when opened inside
	_left_leaf = Node3D.new()
	_left_leaf.position = Vector3(-hw, 0.0, 0.04)
	add_child(_left_leaf)
	_populate_leaf(_left_leaf, leaf_w, window_height, +leaf_w * 0.5, frame_mat, panel_mat)

	_right_leaf = Node3D.new()
	_right_leaf.position = Vector3(+hw, 0.0, 0.04)
	add_child(_right_leaf)
	_populate_leaf(_right_leaf, leaf_w, window_height, -leaf_w * 0.5, frame_mat, panel_mat)


func _populate_leaf(pivot: Node3D, w: float, h: float, offset_x: float, frame_mat: Material, panel_mat: Material) -> void:
	# Opaque shoji/wooden panel leaf (blocks seeing inside from outside when closed)
	var panel := MeshInstance3D.new()
	var pm := BoxMesh.new()
	pm.size = Vector3(w, h - 0.06, 0.05)
	panel.mesh = pm
	panel.material_override = panel_mat
	panel.position = Vector3(offset_x, h * 0.5, 0.0)
	panel.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	pivot.add_child(panel)

	for sx in [-w * 0.46, w * 0.46]:
		var stile := MeshInstance3D.new()
		var stm := BoxMesh.new()
		stm.size = Vector3(0.06, h - 0.04, 0.07)
		stile.mesh = stm
		stile.material_override = frame_mat
		stile.position = Vector3(offset_x + sx, h * 0.5, 0.0)
		stile.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		pivot.add_child(stile)

	var rail := MeshInstance3D.new()
	var rm := BoxMesh.new()
	rm.size = Vector3(w - 0.04, 0.05, 0.07)
	rail.mesh = rm
	rail.material_override = frame_mat
	rail.position = Vector3(offset_x, h * 0.5, 0.0)
	rail.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	pivot.add_child(rail)


func _build_tap_area() -> void:
	_tap_area = Area3D.new()
	_tap_area.monitoring = false
	_tap_area.monitorable = false
	_tap_area.input_ray_pickable = false
	var tcol := CollisionShape3D.new()
	var tbox := BoxShape3D.new()
	tbox.size = Vector3(window_width, window_height, 0.45)
	tcol.shape = tbox
	tcol.position = Vector3(0.0, window_height * 0.5, 0.0)
	_tap_area.add_child(tcol)
	_tap_area.input_event.connect(_on_window_tapped)
	add_child(_tap_area)


func set_inside_interactive(enabled: bool) -> void:
	_inside_enabled = enabled
	if _tap_area != null:
		_tap_area.input_ray_pickable = enabled


func _on_window_tapped(_cam: Node, event: InputEvent, _pos: Vector3, _norm: Vector3, _shape_idx: int) -> void:
	if not _inside_enabled:
		return
	if (event is InputEventMouseButton and event.pressed) or (event is InputEventScreenTouch and event.pressed):
		window_tapped.emit(building_id)


func is_open() -> bool:
	return _is_open


func set_open(open_flag: bool) -> void:
	if _is_open == open_flag:
		return
	_is_open = open_flag
	if _tween != null and _tween.is_running():
		_tween.kill()
	_tween = create_tween().set_parallel(true).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	var left_rad := deg_to_rad(-86.0) if open_flag else 0.0
	var right_rad := deg_to_rad(86.0) if open_flag else 0.0
	_tween.tween_property(_left_leaf, "rotation:y", left_rad, 0.42)
	_tween.tween_property(_right_leaf, "rotation:y", right_rad, 0.42)


func force_reset_closed() -> void:
	_is_open = false
	if _tween != null and _tween.is_running():
		_tween.kill()
	if _left_leaf:
		_left_leaf.rotation.y = 0.0
	if _right_leaf:
		_right_leaf.rotation.y = 0.0
