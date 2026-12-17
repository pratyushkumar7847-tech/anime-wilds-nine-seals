extends Node3D
class_name HeroLobby

const HERO_NAME := "Raiden"
const HERO_SUBTITLE := "Electro"
const HERO_MODEL_PATH := "res://assets/characters/hero_sakura_player.glb"
const HERO_PORTRAIT_PATH := "res://assets/ui/hero_sakura_portrait.png"
const CLOTH_SHADER_PATH := "res://shaders/hero_dynamic_cloth.gdshader"
const ZONE01_SCENE_PATH := "res://scenes/Zone01_Full.tscn"
const AI_CONFIG_PATH := "user://ai_config.cfg"

const COL_PRIMARY := Color(0.957, 0.965, 0.984, 1.0)      # #F4F6FB
const COL_MUTED := Color(0.745, 0.776, 0.847, 1.0)        # #BEC6D8
const COL_DIM := Color(0.557, 0.592, 0.675, 1.0)          # #8E97AC
const COL_GOLD := Color(0.910, 0.788, 0.478, 1.0)         # #E8C97A
const COL_GOLD_LINE := Color(0.875, 0.757, 0.471, 1.0)    # #DFC178
const COL_GOLD_RING := Color(0.949, 0.827, 0.490, 1.0)    # #F2D37D
const COL_PEARL_STAR := Color(0.969, 0.945, 0.875, 1.0)   # #F7F1DF

const NAV_TABS := [
	"Overview",
	"Weapon",
	"Echo",
	"Resonance Chain",
	"Forte",
	"Archive",
]

const TAB_ROWS := {
	"Overview": [
		["hp", "HP", "16505"],
		["atk", "ATK", "2177"],
		["def", "DEF", "1399"],
		["er", "Energy Regen", "100.0%"],
		["cr", "Crit. Rate", "79.7%"],
		["cd", "Crit. DMG", "283.2%"],
	],
	"Weapon": [
		["atk", "Weapon", "Engulfing Sakura"],
		["cd", "Level", "Lv. 90/90"],
		["atk", "Base ATK", "587"],
		["er", "Energy Regen", "55.1%"],
		["cr", "Syntonize", "Rank 1"],
		["hp", "Passive", "Nine Seals Edge"],
	],
	"Echo": [
		["cd", "Main Echo", "Crownless Sakura"],
		["def", "Sonata Effect", "Void Thunder 5pc"],
		["er", "Cost", "4 • Electro"],
		["cd", "Main Stat", "Crit. DMG 44.0%"],
		["atk", "Bonus", "Electro DMG 30.0%"],
		["cr", "Substats", "CR / CD / ER"],
	],
	"Resonance Chain": [
		["cr", "S1", "Petal Reflection"],
		["atk", "S2", "Thunder Covenant"],
		["er", "S3", "Ninefold Seal"],
		["def", "S4", "Moonlit Guard"],
		["cd", "S5", "Storm Blossom"],
		["hp", "S6", "Eternal Horizon"],
	],
	"Forte": [
		["atk", "Normal ATK", "Sakura Iaido Lv.10"],
		["er", "Resonance Skill", "Thunder Petals Lv.10"],
		["cd", "Liberation", "Nine Seals Slash Lv.10"],
		["cr", "Forte Circuit", "Crescent Bloom Lv.10"],
		["hp", "Intro Skill", "Violet Flash Lv.10"],
		["def", "Outro Skill", "Storm Gale"],
	],
	"Archive": [
		["hp", "Affiliation", "Sakura Harbour"],
		["er", "Resonance", "Electro • Blade"],
		["cr", "Birthplace", "Nine Seals Coast"],
		["cd", "Voice", "Archive Unlocked"],
		["atk", "Story", "6 / 6 Chapters"],
		["def", "Intimacy", "Rank 5"],
	],
}

var _drag_touch_idx: int = -1
var _mouse_dragging: bool = false
var _press_drag_dist: float = 0.0
var _angular_velocity: float = 0.0
var _hero_anim: AnimationPlayer = null
var _active_tab: String = "Overview"
var _ui_hidden: bool = false
var _nav_buttons: Dictionary = {}
var _ui_tween: Tween = null
var _angle_tween: Tween = null
var _roster_slots: Array[LobbyRosterSlot] = []
var _selected_hero_idx: int = 0

@onready var hero_pivot: Node3D = $HeroStage/HeroRotatePivot
@onready var lobby_bgm: AudioStreamPlayer = $LobbyBGM
@onready var ui_layer: CanvasLayer = $LobbyUI
@onready var hud_group: Control = $LobbyUI/Root/HudGroup
@onready var overview_icon: Control = $LobbyUI/Root/HudGroup/TopLeftBar/OverviewIcon
@onready var overview_title_lbl: Label = $LobbyUI/Root/HudGroup/TopLeftBar/OverviewTitle
@onready var left_nav_rail: VBoxContainer = $LobbyUI/Root/HudGroup/LeftNavRail
@onready var gold_accent_line: Control = $LobbyUI/Root/HudGroup/GoldAccentLine
@onready var element_badge: Control = $LobbyUI/Root/HudGroup/LeftInfoBlock/HeaderRow/ElementBadge
@onready var hero_name_lbl: Label = $LobbyUI/Root/HudGroup/LeftInfoBlock/HeaderRow/TitleCol/HeroName
@onready var hero_sub_lbl: Label = $LobbyUI/Root/HudGroup/LeftInfoBlock/HeaderRow/TitleCol/HeroSubtitle
@onready var rarity_stars: Control = $LobbyUI/Root/HudGroup/LeftInfoBlock/RarityStars
@onready var gold_level_bar: Control = $LobbyUI/Root/HudGroup/LeftInfoBlock/GoldLevelBar
@onready var stats_box: VBoxContainer = $LobbyUI/Root/HudGroup/LeftInfoBlock/StatsBox
@onready var stats_more_pill: Button = $LobbyUI/Root/HudGroup/LeftInfoBlock/StatsMorePill
@onready var roles_more_btn: Button = $LobbyUI/Root/HudGroup/LeftInfoBlock/RolesSection/RolesHeader/RolesMoreButton
@onready var roles_row: HBoxContainer = $LobbyUI/Root/HudGroup/LeftInfoBlock/RolesSection/RolesRow
@onready var play_btn: Button = $LobbyUI/Root/HudGroup/ActionRow/PlayButton
@onready var settings_btn: Button = $LobbyUI/Root/HudGroup/ActionRow/SettingsButton
@onready var right_rail: VBoxContainer = $LobbyUI/Root/HudGroup/RightRail
@onready var top_right_spark: Control = $LobbyUI/Root/HudGroup/TopRightSpark
@onready var hide_ui_btn: Button = $LobbyUI/Root/BottomRightControls/HideUIButton
@onready var reset_angle_btn: Button = $LobbyUI/Root/BottomRightControls/ResetAngleButton
@onready var settings_modal: PanelContainer = $LobbyUI/Root/SettingsModal
@onready var api_key_1: LineEdit = $LobbyUI/Root/SettingsModal/VBox/Key1Input
@onready var api_key_2: LineEdit = $LobbyUI/Root/SettingsModal/VBox/Key2Input
@onready var save_settings_btn: Button = $LobbyUI/Root/SettingsModal/VBox/ModalButtons/SaveButton
@onready var close_settings_btn: Button = $LobbyUI/Root/SettingsModal/VBox/ModalButtons/CloseButton
@onready var settings_status_lbl: Label = $LobbyUI/Root/SettingsModal/VBox/StatusLabel


class OverviewSilhouetteControl extends Control:
	func _draw() -> void:
		var c := size * 0.5
		var col := Color(0.957, 0.965, 0.984, 0.92)
		# Minimalist monochrome human-silhouette icon
		draw_circle(c + Vector2(0.0, -4.5), 3.4, col)
		var shoulders := PackedVector2Array([
			c + Vector2(-6.8, 6.8),
			c + Vector2(-5.4, 1.8),
			c + Vector2(-2.2, 0.2),
			c + Vector2(2.2, 0.2),
			c + Vector2(5.4, 1.8),
			c + Vector2(6.8, 6.8),
		])
		draw_colored_polygon(shoulders, col)


class GoldAccentControl extends Control:
	var vertical_mode: bool = true
	func _draw() -> void:
		if vertical_mode:
			var x := size.x * 0.5
			draw_line(Vector2(x, 0.0), Vector2(x, size.y), Color(0.910, 0.792, 0.478, 0.24), 5.5, true)
			draw_line(Vector2(x, 0.0), Vector2(x, size.y), Color(0.910, 0.792, 0.478, 0.96), 2.0, true)
		else:
			var y := size.y * 0.5
			# 3px glowing #E8CA7A horizontal gold bar under Lv. 90/90
			draw_line(Vector2(0.0, y), Vector2(size.x, y), Color(0.910, 0.792, 0.478, 0.28), 7.0, true)
			draw_line(Vector2(0.0, y), Vector2(size.x, y), Color(0.910, 0.792, 0.478, 0.98), 3.0, true)


class SakuraBadgeControl extends Control:
	var petal_tint: Color = Color(0.84, 0.76, 1.0, 1.0):
		set(v):
			petal_tint = v
			queue_redraw()

	func _draw() -> void:
		var c := size * 0.5
		var r := minf(size.x, size.y) * 0.5 - 1.5
		# Clean circular Element emblem (NO square box)
		draw_circle(c, r, Color(0.078, 0.106, 0.196, 0.52))
		draw_arc(c, r, 0.0, TAU, 40, Color(0.86, 0.91, 1.0, 0.55), 1.3, true)
		draw_arc(c, r - 3.2, 0.0, TAU, 36, Color(petal_tint.r, petal_tint.g, petal_tint.b, 0.35), 0.9, true)
		var r_outer := r * 0.62
		for i in range(5):
			var ang := -PI * 0.5 + float(i) * (TAU / 5.0)
			var dir := Vector2(cos(ang), sin(ang))
			var ortho := Vector2(-dir.y, dir.x)
			var tip := c + dir * r_outer
			var base := c + dir * (r_outer * 0.24)
			var left := c + dir * (r_outer * 0.66) - ortho * (r_outer * 0.26)
			var right := c + dir * (r_outer * 0.66) + ortho * (r_outer * 0.26)
			draw_colored_polygon(
				PackedVector2Array([base, left, tip, right]),
				Color(0.94, 0.93, 1.0, 0.92)
			)
		draw_circle(c, r_outer * 0.20, petal_tint)
		draw_circle(c, r_outer * 0.09, Color(1.0, 1.0, 1.0, 1.0))


class DiamondStarsControl extends Control:
	func _draw() -> void:
		var cy := size.y * 0.5
		var r := 5.6
		var inner := 1.8
		for i in range(5):
			var cx := 7.0 + float(i) * 18.0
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
			draw_colored_polygon(pts, Color(0.969, 0.945, 0.875, 0.98))


class StatIconControl extends Control:
	var icon_key: String = "hp"
	func _draw() -> void:
		var c := size * 0.5
		var col := Color(0.92, 0.94, 0.98, 0.86)
		var s := minf(size.x, size.y) * 0.36
		match icon_key:
			"hp":
				# Clean cross / heart crest
				draw_line(c + Vector2(-s * 0.7, 0.0), c + Vector2(s * 0.7, 0.0), col, 1.6, true)
				draw_line(c + Vector2(0.0, -s * 0.7), c + Vector2(0.0, s * 0.7), col, 1.6, true)
				draw_arc(c, s * 0.92, 0.0, TAU, 20, Color(col.r, col.g, col.b, 0.45), 1.1, true)
			"atk":
				# Crisp diagonal blade
				draw_line(c + Vector2(-s * 0.75, s * 0.75), c + Vector2(s * 0.82, -s * 0.82), col, 1.7, true)
				draw_line(c + Vector2(-s * 0.52, s * 0.14), c + Vector2(-s * 0.14, s * 0.52), col, 1.5, true)
			"def":
				# Clean shield outline
				draw_polyline(PackedVector2Array([
					c + Vector2(-s * 0.72, -s * 0.68),
					c + Vector2(s * 0.72, -s * 0.68),
					c + Vector2(s * 0.66, s * 0.18),
					c + Vector2(0.0, s * 0.84),
					c + Vector2(-s * 0.66, s * 0.18),
					c + Vector2(-s * 0.72, -s * 0.68),
				]), col, 1.4, true)
			"er":
				# Energy cycle ring + bolt
				draw_arc(c, s * 0.76, -PI * 0.65, PI * 0.85, 18, col, 1.4, true)
				draw_polyline(PackedVector2Array([
					c + Vector2(s * 0.14, -s * 0.42),
					c + Vector2(-s * 0.22, s * 0.05),
					c + Vector2(s * 0.16, s * 0.05),
					c + Vector2(-s * 0.14, s * 0.48),
				]), col, 1.3, true)
			"cr":
				# Diamond reticle
				draw_polyline(PackedVector2Array([
					c + Vector2(0.0, -s * 0.78),
					c + Vector2(s * 0.78, 0.0),
					c + Vector2(0.0, s * 0.78),
					c + Vector2(-s * 0.78, 0.0),
					c + Vector2(0.0, -s * 0.78),
				]), col, 1.4, true)
				draw_circle(c, 1.6, col)
			_:
				# Crit DMG 4-point spark
				var ir := s * 0.32
				var r := s * 0.90
				draw_colored_polygon(PackedVector2Array([
					c + Vector2(0.0, -r), c + Vector2(ir, -ir),
					c + Vector2(r, 0.0), c + Vector2(ir, ir),
					c + Vector2(0.0, r), c + Vector2(-ir, ir),
					c + Vector2(-r, 0.0), c + Vector2(-ir, -ir),
				]), col)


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
		var c := size * 0.5
		var r := minf(size.x, size.y) * 0.5 - 2.0
		var hover := is_hovered()

		if active:
			# Glowing warm-gold #E8C97A circular ring + soft fill highlight
			draw_circle(c, r + 2.5, Color(0.910, 0.788, 0.478, 0.14))
			draw_circle(c, r, Color(0.910, 0.788, 0.478, 0.22))
			draw_arc(c, r, 0.0, TAU, 36, Color(0.910, 0.788, 0.478, 0.96), 1.7, true)
		elif hover:
			draw_circle(c, r, Color(1.0, 1.0, 1.0, 0.08))

		var col := Color(0.98, 0.93, 0.78, 0.98) if active else Color(0.949, 0.957, 0.973, 0.80 if hover else 0.56)
		var s := 8.5

		match nav_key:
			"Overview":
				# Resonator 4-point emblem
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
				draw_circle(c, 1.9, col)
			"Weapon":
				# Katana blade + tsuba guard
				draw_line(c + Vector2(-s * 0.74, s * 0.74), c + Vector2(s * 0.78, -s * 0.78), col, 1.8, true)
				draw_line(c + Vector2(-s * 0.54, s * 0.14), c + Vector2(-s * 0.14, s * 0.54), col, 1.8, true)
			"Echo":
				# Cube / Echo octahedron outline
				var hs := s * 0.78
				var dy := s * 0.42
				draw_polyline(PackedVector2Array([
					c + Vector2(0, -s * 0.90),
					c + Vector2(hs, -dy),
					c + Vector2(hs, dy),
					c + Vector2(0, s * 0.90),
					c + Vector2(-hs, dy),
					c + Vector2(-hs, -dy),
					c + Vector2(0, -s * 0.90),
				]), col, 1.5, true)
				draw_line(c + Vector2(0, 0), c + Vector2(0, s * 0.90), col, 1.3, true)
				draw_line(c + Vector2(0, 0), c + Vector2(-hs, -dy), col, 1.3, true)
				draw_line(c + Vector2(0, 0), c + Vector2(hs, -dy), col, 1.3, true)
			"Resonance Chain":
				# Interlocked resonance chain nodes
				draw_arc(c + Vector2(-s * 0.28, s * 0.22), s * 0.46, 0.0, TAU, 20, col, 1.5, true)
				draw_arc(c + Vector2(s * 0.28, -s * 0.22), s * 0.46, 0.0, TAU, 20, col, 1.5, true)
			"Forte":
				# Forte Star inside circle
				draw_arc(c, s * 0.86, 0.0, TAU, 24, col, 1.4, true)
				var ir := s * 0.22
				var orr := s * 0.64
				draw_colored_polygon(PackedVector2Array([
					c + Vector2(0, -orr), c + Vector2(ir, -ir),
					c + Vector2(orr, 0), c + Vector2(ir, ir),
					c + Vector2(0, orr), c + Vector2(-ir, ir),
					c + Vector2(-orr, 0), c + Vector2(-ir, -ir),
				]), col)
			"Archive":
				# Profile / Archive card
				var rect := Rect2(c + Vector2(-s * 0.68, -s * 0.78), Vector2(s * 1.36, s * 1.56))
				draw_rect(rect, col, false, 1.4)
				draw_circle(c + Vector2(0.0, -s * 0.22), s * 0.26, col)
				draw_line(c + Vector2(-s * 0.42, s * 0.36), c + Vector2(s * 0.42, s * 0.36), col, 1.5, true)


class DotsMorePill extends Button:
	func _ready() -> void:
		setup_button()

	func setup_button() -> void:
		flat = true
		text = ""
		focus_mode = Control.FOCUS_NONE
		var empty := StyleBoxEmpty.new()
		for st in ["normal", "hover", "pressed", "disabled", "focus"]:
			add_theme_stylebox_override(st, empty)
		if not mouse_entered.is_connected(queue_redraw):
			mouse_entered.connect(queue_redraw)
		if not mouse_exited.is_connected(queue_redraw):
			mouse_exited.connect(queue_redraw)
		queue_redraw()

	func _draw() -> void:
		var r := Rect2(Vector2.ZERO, size)
		var hover := is_hovered()
		var sb := StyleBoxFlat.new()
		sb.bg_color = Color(14.0 / 255.0, 24.0 / 255.0, 44.0 / 255.0, 0.64 if hover else 0.50)
		sb.set_border_width_all(1)
		sb.border_color = Color(1.0, 1.0, 1.0, 0.28 if hover else 0.18)
		sb.set_corner_radius_all(12)
		sb.draw(get_canvas_item(), r)
		var c := size * 0.5
		var dot_col := Color(0.95, 0.96, 1.0, 0.95 if hover else 0.80)
		for dx in [-6.0, 0.0, 6.0]:
			draw_circle(c + Vector2(dx, 0.0), 1.6, dot_col)


class SolidWhiteDotsButton extends Button:
	func _ready() -> void:
		setup_button()

	func setup_button() -> void:
		flat = true
		text = ""
		focus_mode = Control.FOCUS_NONE
		var empty := StyleBoxEmpty.new()
		for st in ["normal", "hover", "pressed", "disabled", "focus"]:
			add_theme_stylebox_override(st, empty)
		if not mouse_entered.is_connected(queue_redraw):
			mouse_entered.connect(queue_redraw)
		if not mouse_exited.is_connected(queue_redraw):
			mouse_exited.connect(queue_redraw)
		queue_redraw()

	func _draw() -> void:
		var c := size * 0.5
		var r := minf(size.x, size.y) * 0.5 - 1.5
		var hover := is_hovered()
		draw_circle(c, r, Color(0.96, 0.97, 1.0, 1.0 if hover else 0.92))
		var dot_col := Color(0.07, 0.09, 0.15, 0.95)
		for dx in [-4.0, 0.0, 4.0]:
			draw_circle(c + Vector2(dx, 0.0), 1.35, dot_col)


class RoleIconControl extends Control:
	var role_kind: String = "dps"
	func _draw() -> void:
		var c := size * 0.5
		var col := Color(0.957, 0.965, 0.984, 0.90)
		var s := minf(size.x, size.y) * 0.42
		draw_circle(c, s * 1.08, Color(0.08, 0.11, 0.20, 0.35))
		draw_arc(c, s * 1.08, 0.0, TAU, 24, Color(1.0, 1.0, 1.0, 0.22), 1.0, true)
		match role_kind:
			"dps":
				draw_line(c + Vector2(-s * 0.55, s * 0.55), c + Vector2(s * 0.60, -s * 0.60), col, 1.8, true)
				draw_line(c + Vector2(-s * 0.38, s * 0.08), c + Vector2(-s * 0.08, s * 0.38), col, 1.7, true)
			"lib":
				var ir := s * 0.20
				var r := s * 0.64
				draw_colored_polygon(PackedVector2Array([
					c + Vector2(0, -r), c + Vector2(ir, -ir),
					c + Vector2(r, 0), c + Vector2(ir, ir),
					c + Vector2(0, r), c + Vector2(-ir, ir),
					c + Vector2(-r, 0), c + Vector2(-ir, -ir),
				]), col)
			"swap":
				draw_arc(c, s * 0.56, -PI * 0.85, -PI * 0.08, 14, col, 1.6, true)
				draw_arc(c, s * 0.56, PI * 0.15, PI * 0.92, 14, col, 1.6, true)
				draw_circle(c, 1.8, col)
			"amp":
				draw_polyline(PackedVector2Array([
					c + Vector2(s * 0.16, -s * 0.58),
					c + Vector2(-s * 0.28, s * 0.04),
					c + Vector2(s * 0.18, s * 0.04),
					c + Vector2(-s * 0.16, s * 0.58),
				]), col, 1.7, true)


class GearIconButton extends Button:
	func _ready() -> void:
		setup_button()

	func setup_button() -> void:
		flat = true
		text = ""
		tooltip_text = "Settings"
		focus_mode = Control.FOCUS_NONE
		var empty := StyleBoxEmpty.new()
		for st in ["normal", "hover", "pressed", "disabled", "focus"]:
			add_theme_stylebox_override(st, empty)
		if not mouse_entered.is_connected(queue_redraw):
			mouse_entered.connect(queue_redraw)
		if not mouse_exited.is_connected(queue_redraw):
			mouse_exited.connect(queue_redraw)
		queue_redraw()

	func _draw() -> void:
		var rect := Rect2(Vector2.ZERO, size)
		var hover := is_hovered()
		var fill := Color(210.0 / 255.0, 220.0 / 255.0, 235.0 / 255.0, 0.40 if hover else 0.26)
		draw_rect(rect, fill, true)
		draw_rect(rect, Color(1.0, 1.0, 1.0, 0.55 if hover else 0.36), false, 1.2)
		var c := size * 0.5
		var col := Color(0.98, 0.99, 1.0, 0.96)
		draw_arc(c, 5.4, 0.0, TAU, 20, col, 1.8, true)
		for i in range(8):
			var ang := float(i) * (TAU / 8.0)
			var dir := Vector2(cos(ang), sin(ang))
			draw_line(c + dir * 6.2, c + dir * 8.8, col, 2.0, true)


class LobbyRosterSlot extends Button:
	var slot_index: String = "01"
	var portrait_tex: Texture2D = null
	var active_slot: bool = false:
		set(v):
			active_slot = v
			queue_redraw()
	var upcoming_male: bool = false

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
		# 48px diameter circle aligned to right side; faint index number tucked on left
		var r := 24.0
		var c := Vector2(size.x - r - 3.0, size.y * 0.5)

		if active_slot:
			# Glowing warm-gold #F2D37D active ring + soft outer bloom
			draw_arc(c, r + 2.5, 0.0, TAU, 48, Color(0.949, 0.827, 0.490, 0.34), 3.6, true)

		if portrait_tex != null:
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
			draw_circle(c, r, Color(0.043, 0.067, 0.133, 0.54))
			var dcol := Color(0.745, 0.788, 0.878, 0.48)
			if upcoming_male:
				# Upcoming male hero bust silhouette + subtle lock pip
				draw_circle(c + Vector2(0.0, -5.0), 4.8, dcol)
				draw_colored_polygon(PackedVector2Array([
					c + Vector2(-9.2, 10.5),
					c + Vector2(-7.0, 2.2),
					c + Vector2(7.0, 2.2),
					c + Vector2(9.2, 10.5),
				]), dcol)
			else:
				var s := r * 0.34
				var body := Rect2(c + Vector2(-s * 0.65, -s * 0.05), Vector2(s * 1.30, s * 0.96))
				draw_rect(body, dcol, false, 1.4)
				draw_arc(c + Vector2(0.0, -s * 0.08), s * 0.42, PI, TAU, 16, dcol, 1.4, true)

		var ring_col := Color(0.949, 0.827, 0.490, 0.98) if active_slot else Color(1.0, 1.0, 1.0, 0.24)
		draw_arc(c, r, 0.0, TAU, 48, ring_col, 2.0 if active_slot else 1.1, true)

		if active_slot:
			# Tiny glowing cyan/gold dot at top-right of active portrait
			var dot_pos := c + Vector2(r * 0.70, -r * 0.70)
			draw_circle(dot_pos, 4.8, Color(0.55, 0.88, 1.0, 0.35))
			draw_circle(dot_pos, 2.6, Color(0.96, 0.92, 0.74, 1.0))

		# Faint vertical-tucked index number ("01" .. "05") left of circle
		var font := ThemeDB.fallback_font
		if font:
			var label_pos := Vector2(1.0, c.y + 3.5)
			var idx_col := Color(0.949, 0.827, 0.490, 0.95) if active_slot else Color(0.745, 0.776, 0.847, 0.46)
			draw_string(font, label_pos, slot_index, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, idx_col)


class LobbyGlyphButton extends Button:
	var glyph: String = "eye"
	var toggled_state: bool = false:
		set(v):
			toggled_state = v
			queue_redraw()
	var solid_white_circle: bool = false

	func _ready() -> void:
		setup_button()

	func setup_button() -> void:
		flat = true
		text = ""
		focus_mode = Control.FOCUS_NONE
		var empty := StyleBoxEmpty.new()
		for st in ["normal", "hover", "pressed", "disabled", "focus"]:
			add_theme_stylebox_override(st, empty)
		if not mouse_entered.is_connected(queue_redraw):
			mouse_entered.connect(queue_redraw)
		if not mouse_exited.is_connected(queue_redraw):
			mouse_exited.connect(queue_redraw)
		queue_redraw()

	func _draw() -> void:
		var c := size * 0.5
		var r := minf(size.x, size.y) * 0.5 - 2.0
		var hover := is_hovered()
		if solid_white_circle:
			draw_circle(c, r, Color(0.96, 0.97, 1.0, 1.0 if hover else 0.94))
		else:
			draw_circle(c, r, Color(0.05, 0.07, 0.13, 0.54 if hover else 0.38))
			draw_arc(c, r, 0.0, TAU, 36, Color(1.0, 1.0, 1.0, 0.58 if hover else 0.34), 1.2, true)

		var col := Color(0.08, 0.10, 0.18, 0.95) if solid_white_circle else Color(0.957, 0.965, 0.984, 0.95 if hover else 0.84)
		var s := r * 0.48
		match glyph:
			"eye":
				draw_arc(c + Vector2(0.0, 5.2), s * 1.18, PI * 1.24, PI * 1.76, 18, col, 1.5, true)
				draw_arc(c + Vector2(0.0, -5.2), s * 1.18, PI * 0.24, PI * 0.76, 18, col, 1.5, true)
				draw_circle(c, 2.3, col)
				if toggled_state:
					draw_line(c + Vector2(-s * 0.75, s * 0.65), c + Vector2(s * 0.75, -s * 0.65), col, 1.6, true)
			"grid_reset":
				# 4-dot grid icon inside solid white circle (resets 360 rotation angle)
				for dx in [-3.4, 3.4]:
					for dy in [-3.4, 3.4]:
						draw_circle(c + Vector2(dx, dy), 2.1, col)


class SparkGlyphControl extends Control:
	func _draw() -> void:
		var c := size * 0.5
		var r := 7.0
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
		draw_colored_polygon(pts, Color(0.957, 0.965, 0.984, 0.86))


func _ready() -> void:
	var gs := get_node_or_null("/root/GameState")
	if gs != null:
		_selected_hero_idx = int(gs.get("selected_hero_id"))
	_setup_hero_showcase()
	_setup_custom_widgets()
	_style_lobby_ui()
	_setup_left_nav_rail()
	_setup_right_rail()
	_update_hero_header()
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
	if stats_more_pill:
		stats_more_pill.pressed.connect(_on_stats_more_pressed)
	if roles_more_btn:
		roles_more_btn.pressed.connect(func(): _switch_tab("Resonance Chain"))
	if reset_angle_btn:
		reset_angle_btn.pressed.connect(_on_reset_angle_pressed)
	if hide_ui_btn:
		hide_ui_btn.pressed.connect(_on_hide_ui_pressed)
	if settings_modal:
		settings_modal.visible = false

	if lobby_bgm and lobby_bgm.stream != null and not lobby_bgm.playing:
		lobby_bgm.play()


func _get_active_hero_data() -> Dictionary:
	var gs := get_node_or_null("/root/GameState")
	if gs != null:
		return gs.call("get_hero_data", _selected_hero_idx)
	return {
		"id": 0,
		"slot": "01",
		"name": HERO_NAME,
		"subtitle": HERO_SUBTITLE,
		"node_name": "HeroSakura",
		"model_path": HERO_MODEL_PATH,
		"portrait_path": HERO_PORTRAIT_PATH,
		"ripple_amp": 0.036,
		"accent": Color(0.84, 0.76, 1.0, 1.0),
		"stats": TAB_ROWS,
	}


func _setup_hero_showcase() -> void:
	_spawn_hero_on_stage(_selected_hero_idx)


func _spawn_hero_on_stage(hero_idx: int) -> void:
	if hero_pivot == null:
		return
	var gs := get_node_or_null("/root/GameState")
	var hdata: Dictionary = gs.call("get_hero_data", hero_idx) if gs != null else _get_active_hero_data()
	var model_path := str(hdata.get("model_path", HERO_MODEL_PATH))
	var node_name := str(hdata.get("node_name", "HeroSakura"))
	var ripple_amp := float(hdata.get("ripple_amp", 0.036))

	var needs_swap := (hero_pivot.get_child_count() == 0)
	if not needs_swap and hero_pivot.get_child(0).name != node_name:
		for ch in hero_pivot.get_children():
			hero_pivot.remove_child(ch)
			ch.queue_free()
		needs_swap = true

	if needs_swap:
		var packed := load(model_path) as PackedScene
		if packed:
			var inst := packed.instantiate()
			inst.name = node_name
			inst.rotation.y = PI
			hero_pivot.add_child(inst)

	var cloth_sh := load(CLOTH_SHADER_PATH) as Shader
	HeroClothPhysics.attach_to_hero(hero_pivot, hero_pivot, cloth_sh, ripple_amp)

	_hero_anim = null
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


func _update_hero_header() -> void:
	var hdata := _get_active_hero_data()
	if hero_name_lbl:
		hero_name_lbl.text = str(hdata.get("name", HERO_NAME))
	if hero_sub_lbl:
		hero_sub_lbl.text = str(hdata.get("subtitle", HERO_SUBTITLE))
	if element_badge and element_badge.get_script() == SakuraBadgeControl:
		element_badge.set("petal_tint", hdata.get("accent", Color(0.84, 0.76, 1.0, 1.0)))


func select_hero(hero_idx: int) -> void:
	var clamped := clampi(hero_idx, 0, 2)
	var gs := get_node_or_null("/root/GameState")
	if gs != null:
		gs.call("set_selected_hero_id", clamped)
	_selected_hero_idx = clamped
	for i in range(_roster_slots.size()):
		_roster_slots[i].active_slot = (i == clamped)
	_spawn_hero_on_stage(clamped)
	_update_hero_header()
	_populate_stats(_active_tab)


func get_selected_hero_id() -> int:
	return _selected_hero_idx


func _setup_custom_widgets() -> void:
	if hero_name_lbl:
		hero_name_lbl.text = HERO_NAME
	if hero_sub_lbl:
		hero_sub_lbl.text = HERO_SUBTITLE
	if overview_icon:
		overview_icon.set_script(OverviewSilhouetteControl)
		overview_icon.queue_redraw()
	if gold_accent_line:
		gold_accent_line.set_script(GoldAccentControl)
		gold_accent_line.set("vertical_mode", true)
		gold_accent_line.queue_redraw()
	if gold_level_bar:
		gold_level_bar.set_script(GoldAccentControl)
		gold_level_bar.set("vertical_mode", false)
		gold_level_bar.queue_redraw()
	if element_badge:
		element_badge.set_script(SakuraBadgeControl)
		element_badge.queue_redraw()
	if rarity_stars:
		rarity_stars.set_script(DiamondStarsControl)
		rarity_stars.queue_redraw()
	if stats_more_pill:
		stats_more_pill.set_script(DotsMorePill)
		stats_more_pill.call("setup_button")
	if roles_more_btn:
		roles_more_btn.set_script(SolidWhiteDotsButton)
		roles_more_btn.call("setup_button")
	if settings_btn:
		settings_btn.set_script(GearIconButton)
		settings_btn.call("setup_button")
	if top_right_spark:
		top_right_spark.set_script(SparkGlyphControl)
		top_right_spark.queue_redraw()

	if hide_ui_btn:
		hide_ui_btn.set_script(LobbyGlyphButton)
		hide_ui_btn.set("glyph", "eye")
		hide_ui_btn.set("solid_white_circle", false)
		hide_ui_btn.call("setup_button")

	if reset_angle_btn:
		reset_angle_btn.set_script(LobbyGlyphButton)
		reset_angle_btn.set("glyph", "grid_reset")
		reset_angle_btn.set("solid_white_circle", true)
		reset_angle_btn.call("setup_button")


func _style_lobby_ui() -> void:
	if play_btn:
		play_btn.focus_mode = Control.FOCUS_NONE
		var play_n := StyleBoxFlat.new()
		play_n.bg_color = Color(18.0 / 255.0, 30.0 / 255.0, 56.0 / 255.0, 0.68)
		play_n.set_border_width_all(1)
		play_n.border_color = Color(0.88, 0.92, 1.0, 0.65)
		play_n.set_corner_radius_all(3)
		var play_p := StyleBoxFlat.new()
		play_p.bg_color = Color(32.0 / 255.0, 52.0 / 255.0, 92.0 / 255.0, 0.86)
		play_p.set_border_width_all(1)
		play_p.border_color = Color(1.0, 1.0, 1.0, 0.92)
		play_p.set_corner_radius_all(3)
		play_btn.add_theme_stylebox_override("normal", play_n)
		play_btn.add_theme_stylebox_override("hover", play_p)
		play_btn.add_theme_stylebox_override("pressed", play_p)
		play_btn.add_theme_color_override("font_color", Color.WHITE)
		play_btn.add_theme_color_override("font_hover_color", Color.WHITE)
		play_btn.add_theme_color_override("font_pressed_color", Color.WHITE)
		play_btn.add_theme_color_override("font_shadow_color", Color(0.02, 0.04, 0.10, 0.85))
		play_btn.add_theme_constant_override("shadow_offset_x", 1)
		play_btn.add_theme_constant_override("shadow_offset_y", 1)

	if settings_modal:
		var mod_sb := StyleBoxFlat.new()
		mod_sb.bg_color = Color(0.04, 0.06, 0.11, 0.90)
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
	sb_n.bg_color = Color(0.06, 0.08, 0.14, 0.40)
	sb_n.set_border_width_all(1)
	sb_n.border_color = Color(1.0, 1.0, 1.0, 0.35)
	sb_n.set_corner_radius_all(4)
	var sb_p := StyleBoxFlat.new()
	sb_p.bg_color = Color(0.14, 0.18, 0.28, 0.65)
	sb_p.set_border_width_all(1)
	sb_p.border_color = Color(0.863, 0.894, 1.0, 0.85)
	sb_p.set_corner_radius_all(4)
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

	for tab_name in NAV_TABS:
		var nb := NavRailButton.new()
		nb.name = "Nav" + tab_name.replace(" ", "")
		nb.nav_key = tab_name
		nb.active = (tab_name == _active_tab)
		nb.custom_minimum_size = Vector2(36.0, 36.0)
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
		tw.tween_property(stats_box, "modulate:a", 1.0, 0.16).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)


func _on_stats_more_pressed() -> void:
	var idx := NAV_TABS.find(_active_tab)
	var next_idx := (idx + 1) % NAV_TABS.size()
	_switch_tab(NAV_TABS[next_idx])


func _populate_stats(tab_name: String) -> void:
	if stats_box == null:
		return
	for ch in stats_box.get_children():
		ch.queue_free()

	var hdata := _get_active_hero_data()
	var stats_map: Dictionary = hdata.get("stats", TAB_ROWS)
	var rows: Array = stats_map.get(tab_name, stats_map.get("Overview", TAB_ROWS["Overview"]))
	for idx in range(rows.size()):
		var entry: Array = rows[idx]
		var row_panel := PanelContainer.new()
		row_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
		var sb := StyleBoxFlat.new()
		# Richer alternating translucent navy strips (rgba(14, 24, 44, 0.58)) behind odd rows
		sb.bg_color = Color(14.0 / 255.0, 24.0 / 255.0, 44.0 / 255.0, 0.58 if idx % 2 == 0 else 0.0)
		sb.set_border_width_all(0)
		sb.set_corner_radius_all(2)
		sb.content_margin_left = 6.0
		sb.content_margin_right = 8.0
		sb.content_margin_top = 3.0
		sb.content_margin_bottom = 3.0
		row_panel.add_theme_stylebox_override("panel", sb)

		var hbox := HBoxContainer.new()
		hbox.mouse_filter = Control.MOUSE_FILTER_IGNORE
		hbox.add_theme_constant_override("separation", 6)
		row_panel.add_child(hbox)

		var icon_ctrl := StatIconControl.new()
		icon_ctrl.icon_key = str(entry[0])
		icon_ctrl.custom_minimum_size = Vector2(15.0, 15.0)
		icon_ctrl.mouse_filter = Control.MOUSE_FILTER_IGNORE
		hbox.add_child(icon_ctrl)

		var key_lbl := Label.new()
		key_lbl.text = str(entry[1])
		key_lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		key_lbl.add_theme_font_size_override("font_size", 12)
		key_lbl.add_theme_color_override("font_color", COL_MUTED)
		hbox.add_child(key_lbl)

		var val_lbl := Label.new()
		val_lbl.text = str(entry[2])
		val_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		val_lbl.add_theme_font_size_override("font_size", 13)
		val_lbl.add_theme_color_override("font_color", COL_PRIMARY)
		hbox.add_child(val_lbl)

		stats_box.add_child(row_panel)


func _populate_roles() -> void:
	if roles_row == null:
		return
	for ch in roles_row.get_children():
		ch.queue_free()

	for rkind in ["dps", "lib", "swap", "amp"]:
		var icon := RoleIconControl.new()
		icon.role_kind = rkind
		icon.custom_minimum_size = Vector2(28.0, 28.0)
		icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
		roles_row.add_child(icon)


func _setup_right_rail() -> void:
	if right_rail == null:
		return
	for ch in right_rail.get_children():
		ch.queue_free()
	_roster_slots.clear()

	var p01 := load("res://assets/ui/hero_sakura_portrait.png") as Texture2D
	var p02 := load("res://assets/ui/hero_slot02_portrait.png") as Texture2D
	var p03 := load("res://assets/ui/hero_slot03_portrait.png") as Texture2D
	var slots := [
		{"name": "HeroSlot01", "idx": "01", "hero_id": 0, "disabled": false, "male": false, "tex": p01, "tip": "Raiden • Electro"},
		{"name": "HeroSlot02", "idx": "02", "hero_id": 1, "disabled": false, "male": false, "tex": p02, "tip": "Kael • Fusion"},
		{"name": "HeroSlot03", "idx": "03", "hero_id": 2, "disabled": false, "male": true, "tex": p03, "tip": "Ren • Havoc"},
		{"name": "HeroSlot04", "idx": "04", "hero_id": -1, "disabled": true, "male": false, "tex": null, "tip": ""},
		{"name": "HeroSlot05", "idx": "05", "hero_id": -1, "disabled": true, "male": false, "tex": null, "tip": ""},
	]
	for s in slots:
		var slot := LobbyRosterSlot.new()
		slot.name = s["name"]
		slot.slot_index = s["idx"]
		var hid := int(s["hero_id"])
		slot.active_slot = (hid == _selected_hero_idx)
		slot.upcoming_male = bool(s["male"])
		slot.portrait_tex = s["tex"]
		slot.custom_minimum_size = Vector2(68.0, 52.0)
		slot.disabled = bool(s["disabled"])
		if not str(s["tip"]).is_empty():
			slot.tooltip_text = str(s["tip"])
		if not slot.disabled and hid >= 0:
			slot.pressed.connect(select_hero.bind(hid))
		right_rail.add_child(slot)
		_roster_slots.append(slot)


func _process(delta: float) -> void:
	if hero_pivot and absf(_angular_velocity) > 0.001:
		hero_pivot.rotation.y += _angular_velocity * delta
		_angular_velocity = lerpf(_angular_velocity, 0.0, minf(1.0, delta * 5.2))


func _unhandled_input(event: InputEvent) -> void:
	if settings_modal and settings_modal.visible:
		return
	if event is InputEventScreenTouch:
		if event.pressed and _drag_touch_idx == -1:
			_drag_touch_idx = event.index
			_press_drag_dist = 0.0
			_angular_velocity = 0.0
			if _angle_tween and _angle_tween.is_valid():
				_angle_tween.kill()
		elif not event.pressed and event.index == _drag_touch_idx:
			_drag_touch_idx = -1
			if _ui_hidden and _press_drag_dist < 10.0:
				_set_ui_hidden(false)
	elif event is InputEventScreenDrag and event.index == _drag_touch_idx:
		_press_drag_dist += event.relative.length()
		if hero_pivot:
			hero_pivot.rotation.y += event.relative.x * 0.012
			_angular_velocity = clampf(event.relative.x * 0.42, -14.0, 14.0)
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		if event.pressed:
			_mouse_dragging = true
			_press_drag_dist = 0.0
			_angular_velocity = 0.0
			if _angle_tween and _angle_tween.is_valid():
				_angle_tween.kill()
		else:
			if _mouse_dragging and _ui_hidden and _press_drag_dist < 10.0:
				_set_ui_hidden(false)
			_mouse_dragging = false
	elif event is InputEventMouseMotion and _mouse_dragging:
		_press_drag_dist += event.relative.length()
		if hero_pivot:
			hero_pivot.rotation.y += event.relative.x * 0.012
			_angular_velocity = clampf(event.relative.x * 0.42, -14.0, 14.0)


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
	_angular_velocity = 0.0
	if _angle_tween and _angle_tween.is_valid():
		_angle_tween.kill()
	var wrapped := wrapf(hero_pivot.rotation.y, -PI, PI)
	hero_pivot.rotation.y = wrapped
	_angle_tween = create_tween()
	_angle_tween.tween_property(hero_pivot, "rotation:y", 0.0, 0.42).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)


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
