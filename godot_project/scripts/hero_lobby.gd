extends Node3D
class_name HeroLobby

const HERO_NAME := "Raiden"
const HERO_SUBTITLE := "Sakura • Electro"
const HERO_MODEL_PATH := "res://assets/characters/hero_sakura_player.glb"
const HERO_PORTRAIT_PATH := "res://assets/ui/hero_sakura_portrait.png"
const BREEZE_SHADER_PATH := "res://shaders/lobby_hero_breeze.gdshader"
const ZONE01_SCENE_PATH := "res://scenes/Zone01_Full.tscn"
const AI_CONFIG_PATH := "user://ai_config.cfg"

const COL_PRIMARY := Color(0.949, 0.957, 0.973, 1.0)     # #F2F4F8
const COL_MUTED := Color(0.714, 0.745, 0.820, 1.0)       # #B6BED1
const COL_SILVER := Color(0.616, 0.651, 0.729, 1.0)      # #9DA6BA
const COL_DIM := Color(0.557, 0.592, 0.675, 1.0)         # #8E97AC
const COL_HIGHLIGHT := Color(0.863, 0.894, 1.0, 1.0)     # #DCE4FF
const COL_ACCENT := Color(0.902, 0.722, 1.0, 1.0)        # #E6B8FF
const COL_PEARL_STAR := Color(0.969, 0.945, 0.875, 1.0)  # #F7F1DF

const TAB_ROWS := {
	"Overview": [
		["HP", "16,505"],
		["ATK", "2,177"],
		["DEF", "1,399"],
		["Energy Regen", "100.0%"],
		["Crit. Rate", "79.7%"],
		["Crit. DMG", "283.2%"],
	],
	"Weapon": [
		["Weapon", "Engulfing Sakura"],
		["Level", "Lv. 90 / 90"],
		["Base ATK", "587"],
		["Energy Regen", "55.1%"],
		["Syntonize", "Rank 1"],
		["Passive", "Nine Seals Edge"],
	],
	"Skills": [
		["Normal ATK", "Sakura Iaido"],
		["Resonance Skill", "Thunder Petals"],
		["Liberation", "Nine Seals Slash"],
		["Forte Circuit", "Crescent Bloom"],
		["Intro Skill", "Violet Flash"],
		["Outro Skill", "Storm Gale"],
	],
	"Echo": [
		["Main Echo", "Crownless Sakura"],
		["Sonata Effect", "Void Thunder 5pc"],
		["Cost", "4 • Electro"],
		["Main Stat", "Crit. DMG +44.0%"],
		["Bonus", "Electro DMG +30.0%"],
		["Substats", "CR / CD / ER"],
	],
}

var _drag_touch_idx: int = -1
var _mouse_dragging: bool = false
var _press_drag_dist: float = 0.0
var _spin_velocity: float = 0.0
var _hero_anim: AnimationPlayer = null
var _active_tab: String = "Overview"
var _ui_hidden: bool = false
var _audio_muted: bool = false
var _nav_buttons: Dictionary = {}
var _ui_tween: Tween = null
var _angle_tween: Tween = null

@onready var hero_pivot: Node3D = $HeroStage/HeroRotatePivot
@onready var lobby_bgm: AudioStreamPlayer = $LobbyBGM
@onready var ui_layer: CanvasLayer = $LobbyUI
@onready var hud_group: Control = $LobbyUI/Root/HudGroup
@onready var back_chevron_btn: Button = $LobbyUI/Root/HudGroup/TopLeftBar/BackChevron
@onready var overview_title_lbl: Label = $LobbyUI/Root/HudGroup/TopLeftBar/OverviewTitle
@onready var left_nav_rail: VBoxContainer = $LobbyUI/Root/HudGroup/LeftNavRail
@onready var element_badge: Control = $LobbyUI/Root/HudGroup/LeftInfoBlock/HeaderRow/ElementBadge
@onready var hero_name_lbl: Label = $LobbyUI/Root/HudGroup/LeftInfoBlock/HeaderRow/TitleCol/HeroName
@onready var hero_sub_lbl: Label = $LobbyUI/Root/HudGroup/LeftInfoBlock/HeaderRow/TitleCol/HeroSubtitle
@onready var rarity_stars: Control = $LobbyUI/Root/HudGroup/LeftInfoBlock/RarityStars
@onready var stats_box: VBoxContainer = $LobbyUI/Root/HudGroup/LeftInfoBlock/StatsBox
@onready var roles_row: HBoxContainer = $LobbyUI/Root/HudGroup/LeftInfoBlock/RolesSection/RolesRow
@onready var play_btn: Button = $LobbyUI/Root/HudGroup/LeftInfoBlock/ActionRow/PlayButton
@onready var settings_btn: Button = $LobbyUI/Root/HudGroup/LeftInfoBlock/ActionRow/SettingsButton
@onready var right_rail: VBoxContainer = $LobbyUI/Root/HudGroup/RightRail
@onready var spark_icon: Control = $LobbyUI/Root/HudGroup/TopRightControls/SparkIcon
@onready var audio_btn: Button = $LobbyUI/Root/HudGroup/TopRightControls/AudioButton
@onready var reset_angle_btn: Button = $LobbyUI/Root/BottomRightControls/ResetAngleButton
@onready var hide_ui_btn: Button = $LobbyUI/Root/BottomRightControls/HideUIButton
@onready var settings_modal: PanelContainer = $LobbyUI/Root/SettingsModal
@onready var api_key_1: LineEdit = $LobbyUI/Root/SettingsModal/VBox/Key1Input
@onready var api_key_2: LineEdit = $LobbyUI/Root/SettingsModal/VBox/Key2Input
@onready var save_settings_btn: Button = $LobbyUI/Root/SettingsModal/VBox/ModalButtons/SaveButton
@onready var close_settings_btn: Button = $LobbyUI/Root/SettingsModal/VBox/ModalButtons/CloseButton
@onready var settings_status_lbl: Label = $LobbyUI/Root/SettingsModal/VBox/StatusLabel


class SakuraBadgeControl extends Control:
	func _draw() -> void:
		var rect := Rect2(Vector2(1.0, 1.0), size - Vector2(2.0, 2.0))
		draw_rect(rect, Color(0.11, 0.086, 0.21, 0.62), true)
		draw_rect(rect, Color(0.902, 0.722, 1.0, 0.48), false, 1.2)
		var c := size * 0.5
		var r_outer := minf(size.x, size.y) * 0.31
		for i in range(5):
			var ang := -PI * 0.5 + float(i) * (TAU / 5.0)
			var dir := Vector2(cos(ang), sin(ang))
			var ortho := Vector2(-dir.y, dir.x)
			var tip := c + dir * r_outer
			var base := c + dir * (r_outer * 0.24)
			var left := c + dir * (r_outer * 0.68) - ortho * (r_outer * 0.28)
			var right := c + dir * (r_outer * 0.68) + ortho * (r_outer * 0.28)
			draw_colored_polygon(
				PackedVector2Array([base, left, tip, right]),
				Color(0.949, 0.920, 1.0, 0.92)
			)
		draw_circle(c, r_outer * 0.22, Color(0.902, 0.722, 1.0, 1.0))
		draw_circle(c, r_outer * 0.10, Color(1.0, 1.0, 1.0, 1.0))


class DiamondStarsControl extends Control:
	func _draw() -> void:
		var cy := size.y * 0.5
		var r := 6.0
		var inner := 2.0
		for i in range(5):
			var cx := 8.0 + float(i) * 19.0
			var c := Vector2(cx, cy)
			var pts := PackedVector2Array([
				c + Vector2(0.0, -r),
				c + Vector2(inner, -inner),
				c + Vector2(r, 0.0),
				c + Vector2(inner, inner),
				c + Vector2(0.0, r),
				c + Vector2(-inner, inner),
				c + Vector2(-r, 0.0),
				c + Vector2(-inner, -inner),
			])
			draw_colored_polygon(pts, Color(0.969, 0.945, 0.875, 0.96))


class NavRailButton extends Button:
	var nav_key: String = "Overview"
	var active: bool = false:
		set(v):
			active = v
			queue_redraw()

	func _ready() -> void:
		flat = true
		text = ""
		focus_mode = Control.FOCUS_NONE
		var empty := StyleBoxEmpty.new()
		for st in ["normal", "hover", "pressed", "disabled", "focus"]:
			add_theme_stylebox_override(st, empty)
		mouse_entered.connect(queue_redraw)
		mouse_exited.connect(queue_redraw)

	func _draw() -> void:
		var c := size * 0.5 + Vector2(2.0, 0.0)
		var alpha := 0.98 if active else (0.76 if is_hovered() else 0.50)
		var col := Color(0.949, 0.957, 0.973, alpha)
		var s := 9.0

		if active:
			# Crisp left pill indicator dot
			draw_circle(Vector2(4.0, c.y), 2.5, Color(0.949, 0.957, 0.973, 0.95))
			draw_line(Vector2(4.0, c.y - 6.0), Vector2(4.0, c.y + 6.0), Color(0.863, 0.894, 1.0, 0.85), 2.2, true)

		match nav_key:
			"Overview":
				# Minimalist 4-point resonator emblem
				draw_polyline(PackedVector2Array([
					c + Vector2(0, -s),
					c + Vector2(s * 0.34, -s * 0.34),
					c + Vector2(s, 0),
					c + Vector2(s * 0.34, s * 0.34),
					c + Vector2(0, s),
					c + Vector2(-s * 0.34, s * 0.34),
					c + Vector2(-s, 0),
					c + Vector2(-s * 0.34, -s * 0.34),
					c + Vector2(0, -s),
				]), col, 1.6, true)
				draw_circle(c, 2.0, col)
			"Weapon":
				# Minimalist katana blade + guard
				draw_line(c + Vector2(-s * 0.72, s * 0.72), c + Vector2(s * 0.78, -s * 0.78), col, 1.7, true)
				draw_line(c + Vector2(-s * 0.52, s * 0.14), c + Vector2(-s * 0.14, s * 0.52), col, 1.8, true)
			"Skills":
				# Minimalist triple resonance arc / sakura wave
				draw_arc(c + Vector2(0.0, 2.0), s * 0.78, PI * 1.15, PI * 1.85, 20, col, 1.6, true)
				draw_arc(c + Vector2(0.0, 3.0), s * 0.48, PI * 1.10, PI * 1.90, 16, col, 1.6, true)
				draw_circle(c + Vector2(0.0, 3.0), 2.0, col)
			"Echo":
				# Minimalist concentric echo diamond
				draw_arc(c, s * 0.78, 0.0, TAU, 24, col, 1.5, true)
				draw_polyline(PackedVector2Array([
					c + Vector2(0, -s * 0.42),
					c + Vector2(s * 0.42, 0),
					c + Vector2(0, s * 0.42),
					c + Vector2(-s * 0.42, 0),
					c + Vector2(0, -s * 0.42),
				]), col, 1.5, true)


class LobbyRosterSlot extends Button:
	var slot_index: String = "01"
	var portrait_tex: Texture2D = null
	var active_slot: bool = false

	func _ready() -> void:
		flat = true
		text = ""
		focus_mode = Control.FOCUS_NONE
		var empty := StyleBoxEmpty.new()
		for st in ["normal", "hover", "pressed", "disabled", "focus"]:
			add_theme_stylebox_override(st, empty)
		mouse_entered.connect(queue_redraw)
		mouse_exited.connect(queue_redraw)

	func get_portrait_texture() -> Texture2D:
		return portrait_tex

	func _draw() -> void:
		var c := size * 0.5
		var r := minf(size.x, size.y) * 0.5 - 3.0
		if r <= 4.0:
			return

		if active_slot:
			draw_arc(c, r + 2.4, 0.0, TAU, 48, Color(0.863, 0.894, 1.0, 0.34), 2.8, true)
			# Tiny active side pip on left edge
			draw_circle(Vector2(1.5, c.y), 2.0, Color(0.969, 0.945, 0.875, 0.95))

		if portrait_tex != null:
			# Clip portrait image cleanly inside a 48-segment anti-aliased circle
			var pts := PackedVector2Array()
			var cols := PackedColorArray()
			var uvs := PackedVector2Array()
			var segs := 48
			for i in range(segs):
				var ang := float(i) * TAU / float(segs)
				var dir := Vector2(cos(ang), sin(ang))
				pts.append(c + dir * (r - 0.5))
				cols.append(Color.WHITE)
				uvs.append(Vector2(0.5 + 0.5 * dir.x, 0.5 + 0.5 * dir.y))
			draw_polygon(pts, cols, uvs, portrait_tex)
		else:
			draw_circle(c, r, Color(0.05, 0.07, 0.13, 0.42))
			# Subtle minimalist lock/plus icon
			var dcol := Color(0.714, 0.745, 0.820, 0.46)
			var s := r * 0.38
			var body := Rect2(c + Vector2(-s * 0.65, -s * 0.08), Vector2(s * 1.30, s * 0.98))
			draw_rect(body, dcol, false, 1.4)
			draw_arc(c + Vector2(0.0, -s * 0.10), s * 0.42, PI, TAU, 16, dcol, 1.4, true)

		var ring_col := Color(0.95, 0.96, 1.0, 0.94) if active_slot else Color(1.0, 1.0, 1.0, 0.28)
		draw_arc(c, r, 0.0, TAU, 48, ring_col, 1.8 if active_slot else 1.2, true)

		# Tiny crisp slot index label ("01" .. "04") at top-left
		var font := ThemeDB.fallback_font
		if font:
			var label_pos := Vector2(1.0, 10.0)
			var idx_col := Color(0.969, 0.945, 0.875, 0.96) if active_slot else Color(0.714, 0.745, 0.820, 0.68)
			draw_string(font, label_pos + Vector2(1.0, 1.0), slot_index, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(0.04, 0.05, 0.10, 0.85))
			draw_string(font, label_pos, slot_index, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, idx_col)


class LobbyGlyphButton extends Button:
	var glyph: String = "eye"
	var toggled_state: bool = false:
		set(v):
			toggled_state = v
			queue_redraw()
	var glass_circle: bool = true

	func _ready() -> void:
		flat = true
		text = ""
		focus_mode = Control.FOCUS_NONE
		var empty := StyleBoxEmpty.new()
		for st in ["normal", "hover", "pressed", "disabled", "focus"]:
			add_theme_stylebox_override(st, empty)
		mouse_entered.connect(queue_redraw)
		mouse_exited.connect(queue_redraw)

	func _draw() -> void:
		var c := size * 0.5
		var r := minf(size.x, size.y) * 0.5 - 2.0
		var hover := is_hovered()
		if glass_circle:
			draw_circle(c, r, Color(0.05, 0.07, 0.13, 0.52 if hover else 0.36))
			draw_arc(c, r, 0.0, TAU, 36, Color(1.0, 1.0, 1.0, 0.55 if hover else 0.32), 1.2, true)

		var col := Color(0.949, 0.957, 0.973, 0.95 if hover else 0.78)
		var s := r * 0.48
		match glyph:
			"chevron":
				draw_polyline(PackedVector2Array([
					c + Vector2(3.5, -6.5),
					c + Vector2(-3.0, 0.0),
					c + Vector2(3.5, 6.5),
				]), col, 1.8, true)
			"audio":
				# Minimal speaker + sound waves
				draw_colored_polygon(PackedVector2Array([
					c + Vector2(-6.0, -3.0),
					c + Vector2(-2.5, -3.0),
					c + Vector2(1.5, -6.5),
					c + Vector2(1.5, 6.5),
					c + Vector2(-2.5, 3.0),
					c + Vector2(-6.0, 3.0),
				]), col)
				if toggled_state:
					draw_line(c + Vector2(4.0, -3.5), c + Vector2(8.0, 3.5), Color(0.95, 0.55, 0.65, 0.9), 1.6, true)
					draw_line(c + Vector2(8.0, -3.5), c + Vector2(4.0, 3.5), Color(0.95, 0.55, 0.65, 0.9), 1.6, true)
				else:
					draw_arc(c + Vector2(2.0, 0.0), 4.2, -0.7, 0.7, 10, col, 1.4, true)
					draw_arc(c + Vector2(2.0, 0.0), 7.2, -0.75, 0.75, 12, col, 1.4, true)
			"eye":
				# Minimalist eye outline + iris
				draw_arc(c + Vector2(0.0, 5.2), s * 1.18, PI * 1.24, PI * 1.76, 18, col, 1.5, true)
				draw_arc(c + Vector2(0.0, -5.2), s * 1.18, PI * 0.24, PI * 0.76, 18, col, 1.5, true)
				draw_circle(c, 2.3, col)
				if toggled_state:
					draw_line(c + Vector2(-s * 0.75, s * 0.65), c + Vector2(s * 0.75, -s * 0.65), col, 1.6, true)
			"reset":
				# Minimalist circular reset arrow
				draw_arc(c, s * 0.74, -PI * 0.75, PI * 0.85, 24, col, 1.5, true)
				var tip := c + Vector2(cos(-PI * 0.75), sin(-PI * 0.75)) * (s * 0.74)
				draw_polyline(PackedVector2Array([
					tip + Vector2(-0.5, 4.2),
					tip,
					tip + Vector2(4.2, 0.8),
				]), col, 1.5, true)


class SparkGlyphControl extends Control:
	func _draw() -> void:
		var c := size * 0.5
		var r := 6.5
		var inner := 2.0
		var pts := PackedVector2Array([
			c + Vector2(0.0, -r),
			c + Vector2(inner, -inner),
			c + Vector2(r, 0.0),
			c + Vector2(inner, inner),
			c + Vector2(0.0, r),
			c + Vector2(-inner, inner),
			c + Vector2(-r, 0.0),
			c + Vector2(-inner, -inner),
		])
		draw_colored_polygon(pts, Color(0.949, 0.957, 0.973, 0.70))


func _ready() -> void:
	_setup_hero_showcase()
	_setup_custom_widgets()
	_style_lobby_ui()
	_setup_left_nav_rail()
	_setup_right_rail()
	_populate_stats("Overview")
	_populate_roles()
	_load_ai_config()

	if play_btn:
		play_btn.pressed.connect(_on_play_pressed)
	if settings_btn:
		settings_btn.pressed.connect(_on_settings_pressed)
	if save_settings_btn:
		save_settings_btn.pressed.connect(_on_save_settings_pressed)
	if close_settings_btn:
		close_settings_btn.pressed.connect(_on_close_settings_pressed)
	if back_chevron_btn:
		back_chevron_btn.pressed.connect(func(): _switch_tab("Overview"))
	if audio_btn:
		audio_btn.pressed.connect(_on_audio_toggled)
	if reset_angle_btn:
		reset_angle_btn.pressed.connect(_on_reset_angle_pressed)
	if hide_ui_btn:
		hide_ui_btn.pressed.connect(_on_hide_ui_pressed)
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

	var breeze_sh := load(BREEZE_SHADER_PATH) as Shader
	for node in hero_pivot.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi == null:
			continue
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if breeze_sh and mi.mesh:
			for s_idx in range(mi.mesh.get_surface_count()):
				var src_mat := mi.get_active_material(s_idx)
				if src_mat is BaseMaterial3D:
					var bmat := src_mat as BaseMaterial3D
					var smat := ShaderMaterial.new()
					smat.shader = breeze_sh
					smat.set_shader_parameter("albedo_color", bmat.albedo_color)
					smat.set_shader_parameter("has_albedo_tex", bmat.albedo_texture != null)
					if bmat.albedo_texture:
						smat.set_shader_parameter("albedo_tex", bmat.albedo_texture)
					var has_norm := bmat.normal_enabled and bmat.normal_texture != null
					smat.set_shader_parameter("has_normal_tex", has_norm)
					if has_norm:
						smat.set_shader_parameter("normal_tex", bmat.normal_texture)
						smat.set_shader_parameter("normal_scale", bmat.normal_scale)
					var has_orm := bmat.roughness_texture != null
					smat.set_shader_parameter("has_orm_tex", has_orm)
					if has_orm:
						smat.set_shader_parameter("orm_tex", bmat.roughness_texture)
					mi.set_surface_override_material(s_idx, smat)

	var anim_nodes := hero_pivot.find_children("*", "AnimationPlayer", true, false)
	if not anim_nodes.is_empty():
		_hero_anim = anim_nodes[0] as AnimationPlayer
		if _hero_anim:
			var target_clip := "LobbyPose" if _hero_anim.has_animation("LobbyPose") else "Idle"
			if _hero_anim.has_animation(target_clip):
				var clip := _hero_anim.get_animation(target_clip)
				if clip:
					clip.loop_mode = Animation.LOOP_LINEAR
				_hero_anim.play(target_clip)


func _setup_custom_widgets() -> void:
	if hero_name_lbl:
		hero_name_lbl.text = HERO_NAME
	if hero_sub_lbl:
		hero_sub_lbl.text = HERO_SUBTITLE
	if element_badge:
		element_badge.set_script(SakuraBadgeControl)
		element_badge.queue_redraw()
	if rarity_stars:
		rarity_stars.set_script(DiamondStarsControl)
		rarity_stars.queue_redraw()
	if spark_icon:
		spark_icon.set_script(SparkGlyphControl)
		spark_icon.queue_redraw()

	if back_chevron_btn:
		back_chevron_btn.set_script(LobbyGlyphButton)
		back_chevron_btn.set("glyph", "chevron")
		back_chevron_btn.set("glass_circle", false)
		back_chevron_btn.queue_redraw()

	if audio_btn:
		audio_btn.set_script(LobbyGlyphButton)
		audio_btn.set("glyph", "audio")
		audio_btn.set("glass_circle", false)
		audio_btn.queue_redraw()

	if reset_angle_btn:
		reset_angle_btn.set_script(LobbyGlyphButton)
		reset_angle_btn.set("glyph", "reset")
		reset_angle_btn.set("glass_circle", true)
		reset_angle_btn.queue_redraw()

	if hide_ui_btn:
		hide_ui_btn.set_script(LobbyGlyphButton)
		hide_ui_btn.set("glyph", "eye")
		hide_ui_btn.set("glass_circle", true)
		hide_ui_btn.queue_redraw()


func _style_lobby_ui() -> void:
	if play_btn:
		play_btn.focus_mode = Control.FOCUS_NONE
		var play_n := StyleBoxFlat.new()
		play_n.bg_color = Color(0.953, 0.961, 0.988, 0.90)
		play_n.set_border_width_all(1)
		play_n.border_color = Color(1.0, 1.0, 1.0, 0.96)
		play_n.set_corner_radius_all(21)
		var play_p := StyleBoxFlat.new()
		play_p.bg_color = Color(0.863, 0.894, 1.0, 0.98)
		play_p.set_border_width_all(1)
		play_p.border_color = Color(1.0, 1.0, 1.0, 1.0)
		play_p.set_corner_radius_all(21)
		play_btn.add_theme_stylebox_override("normal", play_n)
		play_btn.add_theme_stylebox_override("hover", play_p)
		play_btn.add_theme_stylebox_override("pressed", play_p)
		var dark_txt := Color(0.043, 0.055, 0.102, 1.0)  # #0B0E1A
		play_btn.add_theme_color_override("font_color", dark_txt)
		play_btn.add_theme_color_override("font_hover_color", dark_txt)
		play_btn.add_theme_color_override("font_pressed_color", dark_txt)

	if settings_btn:
		_style_glass_pill(settings_btn)

	if settings_modal:
		var mod_sb := StyleBoxFlat.new()
		mod_sb.bg_color = Color(0.04, 0.06, 0.11, 0.88)
		mod_sb.set_border_width_all(1)
		mod_sb.border_color = Color(1.0, 1.0, 1.0, 0.34)
		mod_sb.set_corner_radius_all(14)
		mod_sb.content_margin_left = 24.0
		mod_sb.content_margin_top = 20.0
		mod_sb.content_margin_right = 24.0
		mod_sb.content_margin_bottom = 20.0
		settings_modal.add_theme_stylebox_override("panel", mod_sb)

	for inp in [api_key_1, api_key_2]:
		if inp:
			var inp_sb := StyleBoxFlat.new()
			inp_sb.bg_color = Color(0.08, 0.10, 0.17, 0.80)
			inp_sb.set_border_width_all(1)
			inp_sb.border_color = Color(1.0, 1.0, 1.0, 0.28)
			inp_sb.set_corner_radius_all(8)
			inp_sb.content_margin_left = 10.0
			inp_sb.content_margin_right = 10.0
			inp.add_theme_stylebox_override("normal", inp_sb)
			inp.add_theme_color_override("font_color", COL_PRIMARY)
			inp.add_theme_color_override("font_placeholder_color", Color(0.62, 0.68, 0.80, 0.72))

	if save_settings_btn:
		_style_glass_pill(save_settings_btn)
	if close_settings_btn:
		_style_glass_pill(close_settings_btn)


func _style_glass_pill(btn: Button) -> void:
	btn.focus_mode = Control.FOCUS_NONE
	var sb_n := StyleBoxFlat.new()
	sb_n.bg_color = Color(0.06, 0.08, 0.14, 0.35)
	sb_n.set_border_width_all(1)
	sb_n.border_color = Color(1.0, 1.0, 1.0, 0.35)
	sb_n.set_corner_radius_all(21)
	var sb_p := StyleBoxFlat.new()
	sb_p.bg_color = Color(0.14, 0.18, 0.28, 0.60)
	sb_p.set_border_width_all(1)
	sb_p.border_color = Color(0.863, 0.894, 1.0, 0.85)
	sb_p.set_corner_radius_all(21)
	btn.add_theme_stylebox_override("normal", sb_n)
	btn.add_theme_stylebox_override("hover", sb_p)
	btn.add_theme_stylebox_override("pressed", sb_p)
	btn.add_theme_color_override("font_color", COL_PRIMARY)


func _setup_left_nav_rail() -> void:
	if left_nav_rail == null:
		return
	for ch in left_nav_rail.get_children():
		ch.queue_free()
	_nav_buttons.clear()

	for tab_name in ["Overview", "Weapon", "Skills", "Echo"]:
		var nb := NavRailButton.new()
		nb.name = "Nav" + tab_name
		nb.nav_key = tab_name
		nb.active = (tab_name == _active_tab)
		nb.custom_minimum_size = Vector2(38.0, 42.0)
		nb.pressed.connect(_switch_tab.bind(tab_name))
		left_nav_rail.add_child(nb)
		_nav_buttons[tab_name] = nb


func _switch_tab(tab_name: String) -> void:
	if _active_tab == tab_name:
		return
	_active_tab = tab_name
	if overview_title_lbl:
		overview_title_lbl.text = tab_name
	for k in _nav_buttons:
		var nb := _nav_buttons[k] as NavRailButton
		if nb:
			nb.active = (k == tab_name)
	_populate_stats(tab_name)
	if stats_box:
		stats_box.modulate.a = 0.0
		var tw := create_tween()
		tw.tween_property(stats_box, "modulate:a", 1.0, 0.18).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)


func _populate_stats(tab_name: String) -> void:
	if stats_box == null:
		return
	for ch in stats_box.get_children():
		ch.queue_free()

	var rows: Array = TAB_ROWS.get(tab_name, TAB_ROWS["Overview"])
	for idx in range(rows.size()):
		var pair: Array = rows[idx]
		var row_panel := PanelContainer.new()
		row_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var sb := StyleBoxFlat.new()
		sb.bg_color = Color(0.051, 0.067, 0.125, 0.30 if idx % 2 == 0 else 0.0)  # #0D1120 at 0.30
		sb.set_border_width_all(0)
		sb.set_corner_radius_all(3)
		sb.content_margin_left = 8.0
		sb.content_margin_right = 8.0
		sb.content_margin_top = 4.0
		sb.content_margin_bottom = 4.0
		row_panel.add_theme_stylebox_override("panel", sb)

		var hbox := HBoxContainer.new()
		hbox.mouse_filter = Control.MOUSE_FILTER_IGNORE
		row_panel.add_child(hbox)

		var key_lbl := Label.new()
		key_lbl.text = str(pair[0])
		key_lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		key_lbl.add_theme_font_size_override("font_size", 13)
		key_lbl.add_theme_color_override("font_color", COL_MUTED)
		hbox.add_child(key_lbl)

		var val_lbl := Label.new()
		val_lbl.text = str(pair[1])
		val_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		val_lbl.add_theme_font_size_override("font_size", 14)
		val_lbl.add_theme_color_override("font_color", COL_PRIMARY)
		hbox.add_child(val_lbl)

		stats_box.add_child(row_panel)


func _populate_roles() -> void:
	if roles_row == null:
		return
	for ch in roles_row.get_children():
		ch.queue_free()

	for role_txt in ["Main DPS", "Swift Blade"]:
		var pill := PanelContainer.new()
		pill.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var sb := StyleBoxFlat.new()
		sb.bg_color = Color(0.08, 0.10, 0.18, 0.55)
		sb.set_border_width_all(1)
		sb.border_color = Color(1.0, 1.0, 1.0, 0.20)
		sb.set_corner_radius_all(10)
		sb.content_margin_left = 10.0
		sb.content_margin_right = 10.0
		sb.content_margin_top = 3.0
		sb.content_margin_bottom = 3.0
		pill.add_theme_stylebox_override("panel", sb)

		var lbl := Label.new()
		lbl.text = role_txt
		lbl.add_theme_font_size_override("font_size", 12)
		lbl.add_theme_color_override("font_color", COL_HIGHLIGHT)
		pill.add_child(lbl)
		roles_row.add_child(pill)


func _setup_right_rail() -> void:
	if right_rail == null:
		return
	for ch in right_rail.get_children():
		ch.queue_free()

	var portrait_tex := load(HERO_PORTRAIT_PATH) as Texture2D
	var slots := [
		{"name": "HeroSlot01", "idx": "01", "active": true, "disabled": false, "tex": portrait_tex},
		{"name": "HeroSlot02", "idx": "02", "active": false, "disabled": true, "tex": null},
		{"name": "HeroSlot03", "idx": "03", "active": false, "disabled": true, "tex": null},
		{"name": "HeroSlot04", "idx": "04", "active": false, "disabled": true, "tex": null},
	]
	for s in slots:
		var slot := LobbyRosterSlot.new()
		slot.name = s["name"]
		slot.slot_index = s["idx"]
		slot.active_slot = bool(s["active"])
		slot.portrait_tex = s["tex"]
		slot.custom_minimum_size = Vector2(52.0, 52.0)
		slot.disabled = bool(s["disabled"])
		right_rail.add_child(slot)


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
			_press_drag_dist = 0.0
			_spin_velocity = 0.0
		elif not event.pressed and event.index == _drag_touch_idx:
			_drag_touch_idx = -1
			if _ui_hidden and _press_drag_dist < 10.0:
				_set_ui_hidden(false)
	elif event is InputEventScreenDrag and event.index == _drag_touch_idx:
		_press_drag_dist += event.relative.length()
		if hero_pivot:
			hero_pivot.rotation.y += event.relative.x * 0.011
			_spin_velocity = event.relative.x * 0.35
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if event.pressed:
			_mouse_dragging = true
			_press_drag_dist = 0.0
			_spin_velocity = 0.0
		else:
			if _mouse_dragging and _ui_hidden and _press_drag_dist < 10.0:
				_set_ui_hidden(false)
			_mouse_dragging = false
	elif event is InputEventMouseMotion and _mouse_dragging:
		_press_drag_dist += event.relative.length()
		if hero_pivot:
			hero_pivot.rotation.y += event.relative.x * 0.011
			_spin_velocity = event.relative.x * 0.35


func _on_hide_ui_pressed() -> void:
	_set_ui_hidden(not _ui_hidden)


func _set_ui_hidden(hidden: bool) -> void:
	_ui_hidden = hidden
	if _ui_tween and _ui_tween.is_valid():
		_ui_tween.kill()
	if hide_ui_btn:
		hide_ui_btn.set("toggled_state", hidden)
		hide_ui_btn.modulate.a = 0.35 if hidden else 1.0
	if reset_angle_btn:
		reset_angle_btn.visible = not hidden

	if hud_group:
		_ui_tween = create_tween()
		if hidden:
			_ui_tween.tween_property(hud_group, "modulate:a", 0.0, 0.20).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
			_ui_tween.tween_callback(func():
				if _ui_hidden and hud_group:
					hud_group.visible = false
			)
		else:
			hud_group.visible = true
			_ui_tween.tween_property(hud_group, "modulate:a", 1.0, 0.20).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)


func _on_reset_angle_pressed() -> void:
	if hero_pivot == null:
		return
	_spin_velocity = 0.0
	if _angle_tween and _angle_tween.is_valid():
		_angle_tween.kill()
	var wrapped := wrapf(hero_pivot.rotation.y, -PI, PI)
	hero_pivot.rotation.y = wrapped
	_angle_tween = create_tween()
	_angle_tween.tween_property(hero_pivot, "rotation:y", 0.0, 0.42).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)


func _on_audio_toggled() -> void:
	_audio_muted = not _audio_muted
	if audio_btn:
		audio_btn.set("toggled_state", _audio_muted)
	if lobby_bgm:
		lobby_bgm.volume_db = -80.0 if _audio_muted else 0.0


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


func is_ui_hidden() -> bool:
	return _ui_hidden
