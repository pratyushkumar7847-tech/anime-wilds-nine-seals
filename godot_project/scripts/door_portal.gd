extends Node3D
class_name DoorPortal

signal triggered(portal: DoorPortal)

@export var target_zone_key: String = "Cliff_Shrine_Interior"
@export var prompt_text: String = "Cliff Shrine"
@export var return_position: Vector3 = Vector3.ZERO
@export var return_yaw: float = 0.0
@export var door_width: float = 2.4
@export var door_height: float = 2.6
@export var door_style: String = "shoji"  # "shoji" (sliding) or "wood" (hinged swing)
@export var is_exit_portal: bool = false

var _is_open: bool = false
var _tween: Tween = null
var _left_leaf: Node3D = null
var _right_leaf: Node3D = null
var _blocker_shape: CollisionShape3D = null
var _prox_area: Area3D = null
var _enter_area: Area3D = null

var _tex_wood_dark: Texture2D = preload("res://assets/textures/zone01/tex_wood_dark.png")
var _tex_wood_warm: Texture2D = preload("res://assets/textures/zone01/tex_wood_warm.png")
var _tex_shoji: Texture2D = preload("res://assets/textures/zone01/tex_shoji_paper.png")
var _tex_gold: Texture2D = preload("res://assets/textures/zone01/tex_gold_trim.png")

static var _shared_mats: Dictionary = {}


func _ready() -> void:
	_build_3d_door_assembly()
	_build_trigger_areas()


func _get_shared_mat(key: String, tex: Texture2D, rough: float = 0.78, metal: float = 0.0, emit_strength: float = 0.0) -> StandardMaterial3D:
	if _shared_mats.has(key):
		return _shared_mats[key] as StandardMaterial3D
	var mat := StandardMaterial3D.new()
	mat.albedo_texture = tex
	mat.roughness = rough
	mat.metallic = metal
	if emit_strength > 0.0:
		mat.emission_enabled = true
		mat.emission = Color(0.98, 0.90, 0.72)
		mat.emission_energy_multiplier = emit_strength
	_shared_mats[key] = mat
	return mat


func _build_3d_door_assembly() -> void:
	var frame_mat := _get_shared_mat("frame", _tex_wood_dark, 0.80)
	var gold_mat := _get_shared_mat("gold", _tex_gold, 0.32, 0.78)
	var panel_mat := _get_shared_mat("shoji", _tex_shoji, 0.84, 0.0, 0.14) if door_style == "shoji" else _get_shared_mat("wood", _tex_wood_warm, 0.75)

	var hw := door_width * 0.5
	var post_w := 0.14
	var leaf_w := (door_width - post_w * 0.4) * 0.5

	# Cedar door jambs & lintel
	for side in [-1.0, 1.0]:
		var jamb := MeshInstance3D.new()
		var jm := BoxMesh.new()
		jm.size = Vector3(post_w, door_height + 0.10, 0.22)
		jamb.mesh = jm
		jamb.material_override = frame_mat
		jamb.position = Vector3(side * hw, door_height * 0.5, 0.0)
		add_child(jamb)

	var lintel := MeshInstance3D.new()
	var lm := BoxMesh.new()
	lm.size = Vector3(door_width + post_w * 2.0, 0.18, 0.26)
	lintel.mesh = lm
	lintel.material_override = frame_mat
	lintel.position = Vector3(0.0, door_height + 0.06, 0.0)
	add_child(lintel)

	# Low non-blocking threshold strip
	var sill := MeshInstance3D.new()
	var sm := BoxMesh.new()
	sm.size = Vector3(door_width, 0.03, 0.20)
	sill.mesh = sm
	sill.material_override = frame_mat
	sill.position = Vector3(0.0, 0.015, 0.0)
	add_child(sill)

	# Left & Right Door Leaf Pivots (for hinged or sliding animation)
	_left_leaf = Node3D.new()
	_right_leaf = Node3D.new()
	add_child(_left_leaf)
	add_child(_right_leaf)

	if door_style == "wood":
		_left_leaf.position = Vector3(-hw + post_w * 0.45, 0.0, 0.0)
		_right_leaf.position = Vector3(hw - post_w * 0.45, 0.0, 0.0)
		_populate_door_leaf(_left_leaf, leaf_w, door_height, +leaf_w * 0.5, frame_mat, panel_mat, gold_mat, +1.0)
		_populate_door_leaf(_right_leaf, leaf_w, door_height, -leaf_w * 0.5, frame_mat, panel_mat, gold_mat, -1.0)
	else:
		_left_leaf.position = Vector3(-leaf_w * 0.5, 0.0, 0.02)
		_right_leaf.position = Vector3(leaf_w * 0.5, 0.0, -0.02)
		_populate_door_leaf(_left_leaf, leaf_w, door_height, 0.0, frame_mat, panel_mat, gold_mat, +1.0)
		_populate_door_leaf(_right_leaf, leaf_w, door_height, 0.0, frame_mat, panel_mat, gold_mat, -1.0)

	# Closed door physical blocker (disabled as soon as doors slide/swing open)
	var blocker := StaticBody3D.new()
	_blocker_shape = CollisionShape3D.new()
	var bshape := BoxShape3D.new()
	bshape.size = Vector3(door_width, door_height, 0.16)
	_blocker_shape.shape = bshape
	_blocker_shape.position = Vector3(0.0, door_height * 0.5, 0.0)
	blocker.add_child(_blocker_shape)
	add_child(blocker)


func _populate_door_leaf(
	pivot: Node3D, w: float, h: float, offset_x: float,
	frame_mat: Material, panel_mat: Material, gold_mat: Material, inner_sign: float
) -> void:
	var panel := MeshInstance3D.new()
	var pm := BoxMesh.new()
	pm.size = Vector3(w, h - 0.06, 0.06)
	panel.mesh = pm
	panel.material_override = panel_mat
	panel.position = Vector3(offset_x, h * 0.5, 0.0)
	pivot.add_child(panel)

	# Perimeter stiles & bottom kickboard
	for sx in [-w * 0.46, w * 0.46]:
		var stile := MeshInstance3D.new()
		var stm := BoxMesh.new()
		stm.size = Vector3(0.08, h - 0.04, 0.08)
		stile.mesh = stm
		stile.material_override = frame_mat
		stile.position = Vector3(offset_x + sx, h * 0.5, 0.0)
		pivot.add_child(stile)

	var kick := MeshInstance3D.new()
	var km := BoxMesh.new()
	km.size = Vector3(w, 0.52, 0.085)
	kick.mesh = km
	kick.material_override = frame_mat
	kick.position = Vector3(offset_x, 0.28, 0.0)
	pivot.add_child(kick)

	# 3D Kumiko lattice mullions on shoji doors, or raised panel rail on wood doors
	if door_style == "shoji":
		for mx in [-w * 0.16, w * 0.16]:
			var muntin := MeshInstance3D.new()
			var mm := BoxMesh.new()
			mm.size = Vector3(0.035, h * 0.72, 0.07)
			muntin.mesh = mm
			muntin.material_override = frame_mat
			muntin.position = Vector3(offset_x + mx, h * 0.56, 0.0)
			pivot.add_child(muntin)
		for mz in [0.95, 1.40, 1.85]:
			if mz < h - 0.16:
				var rail := MeshInstance3D.new()
				var rm := BoxMesh.new()
				rm.size = Vector3(w - 0.08, 0.035, 0.07)
				rail.mesh = rm
				rail.material_override = frame_mat
				rail.position = Vector3(offset_x, mz, 0.0)
				pivot.add_child(rail)
	else:
		var mid_rail := MeshInstance3D.new()
		var mrm := BoxMesh.new()
		mrm.size = Vector3(w - 0.06, 0.11, 0.09)
		mid_rail.mesh = mrm
		mid_rail.material_override = frame_mat
		mid_rail.position = Vector3(offset_x, h * 0.52, 0.0)
		pivot.add_child(mid_rail)

	# Brass/gold door pull handle
	var handle := MeshInstance3D.new()
	var hm := BoxMesh.new()
	hm.size = Vector3(0.09, 0.18, 0.12)
	handle.mesh = hm
	handle.material_override = gold_mat
	handle.position = Vector3(offset_x + inner_sign * (w * 0.34), 1.05, 0.0)
	pivot.add_child(handle)


func _build_trigger_areas() -> void:
	# 1. Outer proximity sensor: smoothly animates doors open as player walks up
	_prox_area = Area3D.new()
	_prox_area.monitoring = true
	_prox_area.monitorable = false
	var pcol := CollisionShape3D.new()
	var psphere := SphereShape3D.new()
	psphere.radius = 4.2
	pcol.shape = psphere
	pcol.position = Vector3(0.0, 1.0, 0.4)
	_prox_area.add_child(pcol)
	_prox_area.body_entered.connect(_on_prox_entered)
	_prox_area.body_exited.connect(_on_prox_exited)
	add_child(_prox_area)

	# 2. Inner walk-through threshold trigger: physically walking through the open door transitions inside
	_enter_area = Area3D.new()
	_enter_area.monitoring = true
	_enter_area.monitorable = false
	var ecol := CollisionShape3D.new()
	var ebox := BoxShape3D.new()
	ebox.size = Vector3(door_width * 0.80, door_height * 0.85, 0.80)
	ecol.shape = ebox
	ecol.position = Vector3(0.0, door_height * 0.42, -0.45)
	_enter_area.add_child(ecol)
	_enter_area.body_entered.connect(_on_walk_through)
	add_child(_enter_area)


func _on_prox_entered(body: Node3D) -> void:
	if body is PlayerController:
		_set_open(true)
		body.set_nearby_portal(self)
		var hud := get_tree().get_first_node_in_group("mobile_hud") as MobileHUD
		if hud:
			var label := prompt_text if is_exit_portal else ("Enter " + prompt_text)
			hud.show_interact_prompt(true, label)


func _on_prox_exited(body: Node3D) -> void:
	if body is PlayerController:
		_set_open(false)
		body.set_nearby_portal(null)
		var hud := get_tree().get_first_node_in_group("mobile_hud") as MobileHUD
		if hud:
			hud.show_interact_prompt(false)


func _on_walk_through(body: Node3D) -> void:
	if body is PlayerController:
		if body.has_method("can_use_portal") and not body.can_use_portal():
			return
		activate(body)


func _set_open(open_flag: bool) -> void:
	if _is_open == open_flag:
		return
	_is_open = open_flag
	if _blocker_shape != null:
		_blocker_shape.set_deferred("disabled", open_flag)

	if _tween != null and _tween.is_running():
		_tween.kill()
	_tween = create_tween().set_parallel(true).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)

	if door_style == "wood":
		var target_rad := deg_to_rad(-86.0) if open_flag else 0.0
		_tween.tween_property(_left_leaf, "rotation:y", target_rad, 0.48)
		_tween.tween_property(_right_leaf, "rotation:y", -target_rad, 0.48)
	else:
		var leaf_w := (door_width - 0.14 * 0.4) * 0.5
		var slide := leaf_w * 0.88 if open_flag else 0.0
		_tween.tween_property(_left_leaf, "position:x", -leaf_w * 0.5 - slide, 0.42)
		_tween.tween_property(_right_leaf, "position:x", leaf_w * 0.5 + slide, 0.42)


func force_reset_closed() -> void:
	_is_open = false
	if _tween != null and _tween.is_running():
		_tween.kill()
	if _blocker_shape != null:
		_blocker_shape.disabled = false
	if door_style == "wood":
		if _left_leaf: _left_leaf.rotation.y = 0.0
		if _right_leaf: _right_leaf.rotation.y = 0.0
	else:
		var leaf_w := (door_width - 0.14 * 0.4) * 0.5
		if _left_leaf: _left_leaf.position.x = -leaf_w * 0.5
		if _right_leaf: _right_leaf.position.x = leaf_w * 0.5


func activate(player: Node3D) -> void:
	if player is PlayerController:
		if player.has_method("set_nearby_portal"):
			player.set_nearby_portal(null)
		var hud := get_tree().get_first_node_in_group("mobile_hud") as MobileHUD
		if hud:
			hud.show_interact_prompt(false)
		triggered.emit(self)
