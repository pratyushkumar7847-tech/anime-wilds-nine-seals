extends Node3D
class_name HeroLobby

const HERO_MODEL_PATH := "res://assets/characters/hero_sakura_player.glb"
const ZONE01_SCENE_PATH := "res://scenes/Zone01_Full.tscn"
const AI_CONFIG_PATH := "user://ai_config.cfg"

var _drag_touch_idx: int = -1
var _mouse_dragging: bool = false
var _spin_velocity: float = 0.0
var _hero_anim: AnimationPlayer = null

@onready var hero_pivot: Node3D = $HeroStage/HeroRotatePivot
@onready var ring_mesh: MeshInstance3D = $HeroStage/GroundRing
@onready var lobby_bgm: AudioStreamPlayer = $LobbyBGM
@onready var ui_layer: CanvasLayer = $LobbyUI
@onready var info_card: PanelContainer = $LobbyUI/Root/LeftCard
@onready var play_btn: Button = $LobbyUI/Root/LeftCard/VBox/ActionRow/PlayButton
@onready var settings_btn: Button = $LobbyUI/Root/LeftCard/VBox/ActionRow/SettingsButton
@onready var right_rail: VBoxContainer = $LobbyUI/Root/RightRail
@onready var settings_modal: PanelContainer = $LobbyUI/Root/SettingsModal
@onready var api_key_1: LineEdit = $LobbyUI/Root/SettingsModal/VBox/Key1Input
@onready var api_key_2: LineEdit = $LobbyUI/Root/SettingsModal/VBox/Key2Input
@onready var save_settings_btn: Button = $LobbyUI/Root/SettingsModal/VBox/ModalButtons/SaveButton
@onready var close_settings_btn: Button = $LobbyUI/Root/SettingsModal/VBox/ModalButtons/CloseButton
@onready var settings_status_lbl: Label = $LobbyUI/Root/SettingsModal/VBox/StatusLabel


func _ready() -> void:
	_setup_hero_showcase()
	_style_lobby_ui()
	_setup_right_rail()
	_load_ai_config()

	if play_btn:
		play_btn.pressed.connect(_on_play_pressed)
	if settings_btn:
		settings_btn.pressed.connect(_on_settings_pressed)
	if save_settings_btn:
		save_settings_btn.pressed.connect(_on_save_settings_pressed)
	if close_settings_btn:
		close_settings_btn.pressed.connect(_on_close_settings_pressed)
	if settings_modal:
		settings_modal.visible = false

	# Optional LobbyBGM slot: silent/no-error when empty
	if lobby_bgm and lobby_bgm.stream != null and not lobby_bgm.playing:
		lobby_bgm.play()


func _setup_hero_showcase() -> void:
	if hero_pivot == null:
		return
	if hero_pivot.get_child_count() == 0:
		var packed := load(HERO_MODEL_PATH) as PackedScene
		if packed:
			var inst := packed.instantiate()
			inst.name = "HeroSakura"
			hero_pivot.add_child(inst)

	for node in hero_pivot.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi:
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	var anim_nodes := hero_pivot.find_children("*", "AnimationPlayer", true, false)
	if not anim_nodes.is_empty():
		_hero_anim = anim_nodes[0] as AnimationPlayer
		if _hero_anim and _hero_anim.has_animation("Idle"):
			var idle_anim := _hero_anim.get_animation("Idle")
			if idle_anim:
				idle_anim.loop_mode = Animation.LOOP_LINEAR
			_hero_anim.play("Idle")


func _style_lobby_ui() -> void:
	if info_card:
		var card_sb := StyleBoxFlat.new()
		card_sb.bg_color = Color(0.05, 0.06, 0.11, 0.62)
		card_sb.set_border_width_all(1)
		card_sb.border_color = Color(1.0, 1.0, 1.0, 0.24)
		card_sb.set_corner_radius_all(14)
		card_sb.content_margin_left = 22.0
		card_sb.content_margin_top = 20.0
		card_sb.content_margin_right = 22.0
		card_sb.content_margin_bottom = 20.0
		info_card.add_theme_stylebox_override("panel", card_sb)

	if play_btn:
		play_btn.focus_mode = Control.FOCUS_NONE
		var play_n := StyleBoxFlat.new()
		play_n.bg_color = Color(0.95, 0.96, 1.0, 0.94)
		play_n.set_border_width_all(1)
		play_n.border_color = Color(1.0, 1.0, 1.0, 1.0)
		play_n.set_corner_radius_all(20)
		var play_p := StyleBoxFlat.new()
		play_p.bg_color = Color(0.78, 0.88, 1.0, 1.0)
		play_p.set_border_width_all(1)
		play_p.border_color = Color(1.0, 1.0, 1.0, 1.0)
		play_p.set_corner_radius_all(20)
		play_btn.add_theme_stylebox_override("normal", play_n)
		play_btn.add_theme_stylebox_override("hover", play_p)
		play_btn.add_theme_stylebox_override("pressed", play_p)
		play_btn.add_theme_color_override("font_color", Color(0.06, 0.08, 0.14, 1.0))
		play_btn.add_theme_color_override("font_hover_color", Color(0.04, 0.06, 0.12, 1.0))
		play_btn.add_theme_color_override("font_pressed_color", Color(0.04, 0.06, 0.12, 1.0))

	if settings_btn:
		_style_glass_pill(settings_btn)

	if settings_modal:
		var mod_sb := StyleBoxFlat.new()
		mod_sb.bg_color = Color(0.04, 0.06, 0.11, 0.84)
		mod_sb.set_border_width_all(1)
		mod_sb.border_color = Color(1.0, 1.0, 1.0, 0.36)
		mod_sb.set_corner_radius_all(16)
		mod_sb.content_margin_left = 24.0
		mod_sb.content_margin_top = 20.0
		mod_sb.content_margin_right = 24.0
		mod_sb.content_margin_bottom = 20.0
		settings_modal.add_theme_stylebox_override("panel", mod_sb)

	for inp in [api_key_1, api_key_2]:
		if inp:
			var inp_sb := StyleBoxFlat.new()
			inp_sb.bg_color = Color(0.08, 0.10, 0.17, 0.78)
			inp_sb.set_border_width_all(1)
			inp_sb.border_color = Color(1.0, 1.0, 1.0, 0.28)
			inp_sb.set_corner_radius_all(8)
			inp_sb.content_margin_left = 10.0
			inp_sb.content_margin_right = 10.0
			inp.add_theme_stylebox_override("normal", inp_sb)
			inp.add_theme_color_override("font_color", Color(0.95, 0.97, 1.0, 1.0))
			inp.add_theme_color_override("font_placeholder_color", Color(0.62, 0.68, 0.80, 0.72))

	if save_settings_btn:
		_style_glass_pill(save_settings_btn)
	if close_settings_btn:
		_style_glass_pill(close_settings_btn)


func _style_glass_pill(btn: Button) -> void:
	btn.focus_mode = Control.FOCUS_NONE
	var sb_n := StyleBoxFlat.new()
	sb_n.bg_color = Color(0.06, 0.08, 0.14, 0.45)
	sb_n.set_border_width_all(1)
	sb_n.border_color = Color(1.0, 1.0, 1.0, 0.45)
	sb_n.set_corner_radius_all(18)
	var sb_p := StyleBoxFlat.new()
	sb_p.bg_color = Color(0.14, 0.18, 0.28, 0.68)
	sb_p.set_border_width_all(1)
	sb_p.border_color = Color(0.84, 0.95, 1.0, 0.90)
	sb_p.set_corner_radius_all(18)
	btn.add_theme_stylebox_override("normal", sb_n)
	btn.add_theme_stylebox_override("hover", sb_p)
	btn.add_theme_stylebox_override("pressed", sb_p)
	btn.add_theme_color_override("font_color", Color(0.96, 0.97, 1.0, 0.95))


func _setup_right_rail() -> void:
	if right_rail == null:
		return
	for ch in right_rail.get_children():
		ch.queue_free()

	var slots := [
		{"name": "HeroSlotActive", "kind": "hero", "active": true, "disabled": false},
		{"name": "LockedSlot1", "kind": "lock", "active": false, "disabled": true},
		{"name": "LockedSlot2", "kind": "lock", "active": false, "disabled": true},
		{"name": "LockedSlot3", "kind": "lock", "active": false, "disabled": true},
	]
	for s in slots:
		var b := WuWaGlassButton.new()
		b.name = s["name"]
		b.icon_kind = s["kind"]
		b.custom_minimum_size = Vector2(52.0, 52.0)
		b.disabled = bool(s["disabled"])
		b.set_active_glow(bool(s["active"]))
		right_rail.add_child(b)


func _process(delta: float) -> void:
	if hero_pivot and absf(_spin_velocity) > 0.001:
		hero_pivot.rotation.y += _spin_velocity * delta
		_spin_velocity = lerpf(_spin_velocity, 0.0, minf(1.0, delta * 6.5))


func _unhandled_input(event: InputEvent) -> void:
	if settings_modal and settings_modal.visible:
		return
	if event is InputEventScreenTouch:
		if event.pressed and _drag_touch_idx == -1:
			_drag_touch_idx = event.index
			_spin_velocity = 0.0
		elif not event.pressed and event.index == _drag_touch_idx:
			_drag_touch_idx = -1
	elif event is InputEventScreenDrag and event.index == _drag_touch_idx:
		if hero_pivot:
			hero_pivot.rotation.y += event.relative.x * 0.011
			_spin_velocity = event.relative.x * 0.35
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		_mouse_dragging = event.pressed
		if _mouse_dragging:
			_spin_velocity = 0.0
	elif event is InputEventMouseMotion and _mouse_dragging:
		if hero_pivot:
			hero_pivot.rotation.y += event.relative.x * 0.011
			_spin_velocity = event.relative.x * 0.35


func _load_ai_config() -> void:
	var cfg := ConfigFile.new()
	var err := cfg.load(AI_CONFIG_PATH)
	if err == OK:
		if api_key_1:
			api_key_1.text = str(cfg.get_value("gemini", "key_1", ""))
		if api_key_2:
			api_key_2.text = str(cfg.get_value("gemini", "key_2", ""))
	else:
		if api_key_1:
			api_key_1.text = ""
		if api_key_2:
			api_key_2.text = ""


func _on_save_settings_pressed() -> void:
	var cfg := ConfigFile.new()
	cfg.set_value("gemini", "key_1", api_key_1.text.strip_edges() if api_key_1 else "")
	cfg.set_value("gemini", "key_2", api_key_2.text.strip_edges() if api_key_2 else "")
	var err := cfg.save(AI_CONFIG_PATH)
	if settings_status_lbl:
		settings_status_lbl.text = "Saved safely to local config." if err == OK else "Save failed."


func _on_settings_pressed() -> void:
	if settings_modal:
		if settings_status_lbl:
			settings_status_lbl.text = ""
		settings_modal.visible = true


func _on_close_settings_pressed() -> void:
	if settings_modal:
		settings_modal.visible = false


func _on_play_pressed() -> void:
	var st := ResourceLoader.load_threaded_get_status(ZONE01_SCENE_PATH)
	if st == ResourceLoader.THREAD_LOAD_LOADED or st == ResourceLoader.THREAD_LOAD_IN_PROGRESS:
		var packed := ResourceLoader.load_threaded_get(ZONE01_SCENE_PATH) as PackedScene
		if packed:
			get_tree().change_scene_to_packed(packed)
			return
	get_tree().change_scene_to_file(ZONE01_SCENE_PATH)


func get_hero_animation_player() -> AnimationPlayer:
	return _hero_anim
