extends Node3D
class_name AiCompanion

signal woke_up
signal persona_changed(new_persona: String)
signal went_to_sleep

const MODEL_PATH := "res://assets/characters/ai_companion.glb"
const CONFIG_PATH := "user://ai_config.cfg"
const MEMORY_PATH := "user://companion_memory.json"
const MAX_MEMORY := 80
const RECENT_CONTEXT_COUNT := 6
const DEEP_RECALL_COUNT := 3
const TALK_RADIUS := 2.6
const TAG_RADIUS := 14.0
const PERSONA_SOFT := "soft"
const PERSONA_SHARP := "sharp"
const WAKE_HINT := "Connect an API key in Settings to wake her"
const GEMINI_MODEL := "gemini-2.5-flash"

enum State { ASLEEP, WAKING, AWAKE }

const COL_TEXT := Color(0.96, 0.97, 1.0, 0.96)
const COL_MUTED := Color(0.78, 0.82, 0.90, 0.82)
const COL_GOLD := Color(0.95, 0.84, 0.58, 0.95)
const COL_GLASS := Color(0.05, 0.07, 0.12, 0.46)
const COL_GLASS_BORDER := Color(1.0, 1.0, 1.0, 0.38)

const RECALL_KEYWORDS := [
	"remember", "recall", "think", "memory", "memories", "past", "before",
	"earlier", "yesterday", "last time", "ago", "previous", "forgot",
	"used to", "happened", "history", "what did", "who was", "do you know",
]

const STOPWORDS := [
	"the", "and", "you", "that", "with", "this", "have", "for", "are", "but",
	"not", "was", "were", "his", "her", "she", "they", "them", "what", "when",
	"where", "how", "who", "why", "can", "could", "would", "should", "about",
	"into", "from", "your", "just", "like", "very", "really", "think",
	"remember", "recall", "past", "there", "here", "then", "than", "will",
]

var state: int = State.ASLEEP
var persona: String = PERSONA_SOFT
var player: Node3D = null
var tts_muted: bool = false
var memory_entries: Array = []

var _model: Node3D = null
var _anim: AnimationPlayer = null
var _ui_layer: CanvasLayer = null
var _ui_root: Control = null
var _talk_btn: Button = null
var _chat_bar: PanelContainer = null
var _reply_label: Label = null
var _persona_badge: Button = null
var _input_field: LineEdit = null
var _send_btn: Button = null
var _mute_btn: Button = null
var _mic_btn: Button = null
var _sleep_btn: Button = null
var _hint_label: Label = null
var _distance_tag: Label = null

var _chat_open: bool = false
var _wake_started: bool = false
var _hint_until_ms: int = 0
var _request_in_flight: bool = false
var _active_keys: Array = []
var _active_system_prompt: String = ""
var _active_user_prompt: String = ""
var _active_user_clean: String = ""
var _forbidden_regex: RegEx = null
var _termination_regex: RegEx = null


func _ready() -> void:
	_load_memory()
	_spawn_model()
	_setup_animations()
	_build_ui()
	if _ui_layer != null:
		_ui_layer.visible = is_visible_in_tree()
	set_process(true)


func setup_player(p: Node3D) -> void:
	player = p


func on_interior_visibility_changed() -> void:
	if _ui_layer != null:
		_ui_layer.visible = is_visible_in_tree()
		if not _ui_layer.visible:
			_set_chat_open(false)
			_visible_hint(false)


func _spawn_model() -> void:
	var packed := load(MODEL_PATH) as PackedScene
	if packed == null:
		push_warning("AiCompanion model missing: " + MODEL_PATH)
		return
	_model = packed.instantiate() as Node3D
	if _model == null:
		return
	_model.name = "CompanionModel"
	add_child(_model)
	var cel_shader := load("res://shaders/hero_dynamic_cloth.gdshader") as Shader
	var cel_cache: Dictionary = {}
	for node in _model.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi != null:
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			if mi.mesh != null and cel_shader != null:
				for s_idx in range(mi.mesh.get_surface_count()):
					var bmat := mi.get_active_material(s_idx) as BaseMaterial3D
					if bmat == null:
						continue
					var mkey := bmat.get_rid().get_id()
					var smat: ShaderMaterial
					if cel_cache.has(mkey):
						smat = cel_cache[mkey] as ShaderMaterial
					else:
						smat = ShaderMaterial.new()
						smat.shader = cel_shader
						smat.set_shader_parameter("u_ponytail_drape", 0.0)
						smat.set_shader_parameter("u_ripple_amp", 0.004)
						smat.set_shader_parameter("u_gust", 0.25)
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
						smat.next_pass = HeroClothPhysics.make_outline_material()
						cel_cache[mkey] = smat
					mi.set_surface_override_material(s_idx, smat)
	for node in _model.find_children("*", "GeometryInstance3D", true, false):
		var gi := node as GeometryInstance3D
		if gi != null:
			gi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _setup_animations() -> void:
	if _model == null:
		return
	var aps := _model.find_children("*", "AnimationPlayer", true, false)
	if aps.is_empty():
		return
	_anim = aps[0] as AnimationPlayer
	if _anim == null:
		return
	for loop_name in ["Sleep", "Idle", "Walk", "LookHands"]:
		if _anim.has_animation(loop_name):
			var anim := _anim.get_animation(loop_name)
			if anim != null:
				anim.loop_mode = Animation.LOOP_LINEAR if loop_name != "LookHands" else Animation.LOOP_NONE
	if _anim.has_animation("WakeUp"):
		var wake := _anim.get_animation("WakeUp")
		if wake != null:
			wake.loop_mode = Animation.LOOP_NONE
	if _anim.has_animation("Sleep"):
		_anim.play("Sleep")


func _process(delta: float) -> void:
	_apply_body_action_motion(delta)
	if _ui_layer != null:
		_ui_layer.visible = is_visible_in_tree()
		if not _ui_layer.visible:
			return
	if _hint_label != null and _hint_label.visible and Time.get_ticks_msec() > _hint_until_ms:
		_visible_hint(false)
	var near := is_player_near()
	var can_talk := near and state != State.WAKING and not (_chat_open and state == State.AWAKE)
	if _talk_btn != null and _talk_btn.visible != can_talk:
		_talk_btn.visible = can_talk
	if _chat_bar != null:
		var bar_vis := _chat_open and state == State.AWAKE
		if _chat_bar.visible != bar_vis:
			_chat_bar.visible = bar_vis
	if _distance_tag != null:
		var show_tag := false
		var tag_txt := ""
		if is_visible_in_tree() and player != null and is_instance_valid(player):
			var d := player.global_position.distance_to(global_position)
			if d <= TAG_RADIUS:
				show_tag = true
				tag_txt = "AiCompanion  %.1fm" % d
		_distance_tag.visible = show_tag
		if show_tag:
			_distance_tag.text = tag_txt


func is_player_near(radius: float = TALK_RADIUS) -> bool:
	if player == null or not is_instance_valid(player):
		return false
	if not is_visible_in_tree():
		return false
	return player.global_position.distance_to(global_position) <= radius


func _on_talk_pressed() -> void:
	interact()


func interact() -> void:
	if state == State.WAKING:
		return
	if state == State.ASLEEP:
		if has_valid_api_key():
			_begin_wake_sequence()
		else:
			_show_hint(WAKE_HINT)
		return
	_set_chat_open(not _chat_open)


func _begin_wake_sequence() -> void:
	if state != State.ASLEEP or _wake_started:
		return
	_wake_started = true
	state = State.WAKING
	_set_chat_open(false)
	_visible_hint(false)
	await _play_oneshot("WakeUp")
	if not is_inside_tree():
		return
	await _play_oneshot("LookHands")
	if not is_inside_tree():
		return
	state = State.AWAKE
	if _anim != null and _anim.has_animation("Idle"):
		_anim.play("Idle", 0.25)
	woke_up.emit()
	_set_chat_open(true)
	var hello := _greeting_for_persona()
	_set_latest_reply(hello)
	speak_text(hello)


func put_to_sleep() -> void:
	if state == State.ASLEEP:
		return
	_wake_started = false
	state = State.ASLEEP
	_set_chat_open(false)
	_stop_tts()
	if _anim != null and _anim.has_animation("Sleep"):
		_anim.play("Sleep", 0.25)
	went_to_sleep.emit()


func _play_oneshot(anim_name: String) -> void:
	if _anim == null or not _anim.has_animation(anim_name):
		return
	_anim.play(anim_name, 0.15)
	await _anim.animation_finished


func _greeting_for_persona() -> String:
	if persona == PERSONA_SHARP:
		return "ऐ! कौन हो तुम? बिना पूछे मेरे घर के अंदर कैसे आ गए?"
	return "हम्म... कौन है यहाँ? मैंने तुम्हें इस गाँव में पहले कभी नहीं देखा—तुम कौन हो?"


func has_valid_api_key() -> bool:
	return get_api_keys().size() > 0


func get_api_keys() -> Array:
	var keys: Array = []
	var cfg := ConfigFile.new()
	if cfg.load(CONFIG_PATH) != OK:
		return keys
	for k in ["key_1", "key_2"]:
		var v := str(cfg.get_value("gemini", k, "")).strip_edges()
		if not v.is_empty():
			keys.append(v)
	return keys


func get_state_name() -> String:
	match state:
		State.ASLEEP:
			return "asleep"
		State.WAKING:
			return "waking"
		_:
			return "awake"


func get_animation_player() -> AnimationPlayer:
	return _anim


func get_persona() -> String:
	return persona


func get_latest_reply() -> String:
	return _reply_label.text if _reply_label != null else ""


func is_chat_open() -> bool:
	return _chat_open


func is_tts_muted() -> bool:
	return tts_muted


func toggle_persona() -> void:
	set_persona(PERSONA_SHARP if persona == PERSONA_SOFT else PERSONA_SOFT)


func set_persona(new_persona: String) -> void:
	var p := new_persona.strip_edges().to_lower()
	if p != PERSONA_SOFT and p != PERSONA_SHARP:
		return
	if persona == p:
		return
	persona = p
	_refresh_persona_badge()
	persona_changed.emit(persona)


func _refresh_persona_badge() -> void:
	if _persona_badge != null:
		_persona_badge.text = "Bold" if persona == PERSONA_SHARP else "Calm"
		_persona_badge.tooltip_text = "Mood: %s (tap to switch)" % ("Bold" if persona == PERSONA_SHARP else "Calm")


func _set_chat_open(open: bool) -> void:
	_chat_open = open and state == State.AWAKE
	if _chat_bar != null:
		_chat_bar.visible = _chat_open
	if _talk_btn != null:
		_talk_btn.visible = is_player_near() and not _chat_open and state != State.WAKING


func _build_ui() -> void:
	_ui_layer = CanvasLayer.new()
	_ui_layer.name = "CompanionUI"
	_ui_layer.layer = 12
	_ui_layer.visible = false
	add_child(_ui_layer)

	_ui_root = Control.new()
	_ui_root.name = "Root"
	_ui_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_ui_layer.add_child(_ui_root)
	_ui_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	_talk_btn = Button.new()
	_talk_btn.name = "TalkButton"
	_talk_btn.text = "Talk"
	_talk_btn.focus_mode = Control.FOCUS_NONE
	_talk_btn.visible = false
	_talk_btn.tooltip_text = "Talk"
	_style_glass_pill(_talk_btn, 18)
	_talk_btn.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	_talk_btn.anchor_left = 1.0
	_talk_btn.anchor_top = 1.0
	_talk_btn.anchor_right = 1.0
	_talk_btn.anchor_bottom = 1.0
	_talk_btn.offset_left = -152.0
	_talk_btn.offset_top = -272.0
	_talk_btn.offset_right = -78.0
	_talk_btn.offset_bottom = -218.0
	_talk_btn.pressed.connect(_on_talk_pressed)
	_ui_root.add_child(_talk_btn)

	_hint_label = Label.new()
	_hint_label.name = "WakeHintLabel"
	_hint_label.text = WAKE_HINT
	_hint_label.visible = false
	_hint_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_hint_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_hint_label.add_theme_font_size_override("font_size", 13)
	_hint_label.add_theme_color_override("font_color", Color(0.95, 0.96, 1.0, 0.88))
	_hint_label.add_theme_color_override("font_shadow_color", Color(0.02, 0.04, 0.09, 0.85))
	_hint_label.add_theme_constant_override("shadow_offset_x", 1)
	_hint_label.add_theme_constant_override("shadow_offset_y", 1)
	_hint_label.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	_hint_label.anchor_left = 0.0
	_hint_label.anchor_top = 1.0
	_hint_label.anchor_right = 1.0
	_hint_label.anchor_bottom = 1.0
	_hint_label.offset_left = 24.0
	_hint_label.offset_top = -148.0
	_hint_label.offset_right = -24.0
	_hint_label.offset_bottom = -124.0
	_ui_root.add_child(_hint_label)

	_distance_tag = Label.new()
	_distance_tag.name = "DistanceTag"
	_distance_tag.text = ""
	_distance_tag.visible = false
	_distance_tag.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_distance_tag.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_distance_tag.add_theme_font_size_override("font_size", 11)
	_distance_tag.add_theme_color_override("font_color", Color(1.0, 0.86, 0.56, 0.92))
	_distance_tag.add_theme_color_override("font_shadow_color", Color(0.02, 0.04, 0.09, 0.85))
	_distance_tag.add_theme_constant_override("shadow_offset_x", 1)
	_distance_tag.add_theme_constant_override("shadow_offset_y", 1)
	_distance_tag.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	_distance_tag.anchor_left = 1.0
	_distance_tag.anchor_top = 1.0
	_distance_tag.anchor_right = 1.0
	_distance_tag.anchor_bottom = 1.0
	_distance_tag.offset_left = -152.0
	_distance_tag.offset_top = -300.0
	_distance_tag.offset_right = -18.0
	_distance_tag.offset_bottom = -278.0
	_ui_root.add_child(_distance_tag)

	_chat_bar = PanelContainer.new()
	_chat_bar.name = "ChatBar"
	_chat_bar.visible = false
	_chat_bar.mouse_filter = Control.MOUSE_FILTER_STOP
	_chat_bar.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	_chat_bar.anchor_left = 0.0
	_chat_bar.anchor_top = 1.0
	_chat_bar.anchor_right = 1.0
	_chat_bar.anchor_bottom = 1.0
	_chat_bar.offset_left = 18.0
	_chat_bar.offset_top = -108.0
	_chat_bar.offset_right = -18.0
	_chat_bar.offset_bottom = -14.0
	var bar_sb := StyleBoxFlat.new()
	bar_sb.bg_color = COL_GLASS
	bar_sb.set_border_width_all(1)
	bar_sb.border_color = COL_GLASS_BORDER
	bar_sb.set_corner_radius_all(14)
	bar_sb.content_margin_left = 12.0
	bar_sb.content_margin_top = 8.0
	bar_sb.content_margin_right = 12.0
	bar_sb.content_margin_bottom = 8.0
	_chat_bar.add_theme_stylebox_override("panel", bar_sb)
	_ui_root.add_child(_chat_bar)

	var vbox := VBoxContainer.new()
	vbox.name = "BarVBox"
	vbox.add_theme_constant_override("separation", 6)
	_chat_bar.add_child(vbox)

	_reply_label = Label.new()
	_reply_label.name = "LatestReplyLabel"
	_reply_label.text = ""
	_reply_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_reply_label.custom_minimum_size = Vector2(0.0, 18.0)
	_reply_label.clip_text = true
	_reply_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_reply_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_reply_label.add_theme_font_size_override("font_size", 13)
	_reply_label.add_theme_color_override("font_color", COL_TEXT)
	vbox.add_child(_reply_label)

	var row := HBoxContainer.new()
	row.name = "ControlsRow"
	row.add_theme_constant_override("separation", 8)
	vbox.add_child(row)

	_persona_badge = Button.new()
	_persona_badge.name = "PersonaBadge"
	_persona_badge.focus_mode = Control.FOCUS_NONE
	_persona_badge.custom_minimum_size = Vector2(56.0, 30.0)
	_style_glass_pill(_persona_badge, 14, COL_GOLD, Color(0.95, 0.84, 0.58, 0.36))
	_refresh_persona_badge()
	_persona_badge.pressed.connect(toggle_persona)
	row.add_child(_persona_badge)

	_input_field = LineEdit.new()
	_input_field.name = "InputField"
	_input_field.placeholder_text = "Say something..."
	_input_field.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_input_field.custom_minimum_size = Vector2(80.0, 30.0)
	_input_field.add_theme_font_size_override("font_size", 13)
	_input_field.add_theme_color_override("font_color", COL_TEXT)
	_input_field.add_theme_color_override("font_placeholder_color", Color(0.72, 0.78, 0.88, 0.55))
	var inp_sb := StyleBoxFlat.new()
	inp_sb.bg_color = Color(0.07, 0.10, 0.17, 0.66)
	inp_sb.set_border_width_all(1)
	inp_sb.border_color = Color(1.0, 1.0, 1.0, 0.24)
	inp_sb.set_corner_radius_all(10)
	inp_sb.content_margin_left = 10.0
	inp_sb.content_margin_right = 10.0
	_input_field.add_theme_stylebox_override("normal", inp_sb)
	_input_field.add_theme_stylebox_override("focus", inp_sb)
	_input_field.text_submitted.connect(func(_t: String): _on_send_pressed())
	row.add_child(_input_field)

	for spec in [
		["SendButton", "Send", 52.0],
		["MuteButton", "Voice", 62.0],
		["MicButton", "Mic", 46.0],
		["SleepButton", "Sleep", 52.0],
	]:
		var b := Button.new()
		b.name = str(spec[0])
		b.text = str(spec[1])
		b.focus_mode = Control.FOCUS_NONE
		b.custom_minimum_size = Vector2(float(spec[2]), 30.0)
		_style_glass_pill(b, 12)
		row.add_child(b)
		if b.name == "SendButton":
			_send_btn = b
		elif b.name == "MuteButton":
			_mute_btn = b
		elif b.name == "MicButton":
			_mic_btn = b
		else:
			_sleep_btn = b

	_send_btn.pressed.connect(_on_send_pressed)
	_mute_btn.pressed.connect(_on_mute_pressed)
	_mic_btn.pressed.connect(_on_mic_pressed)
	_sleep_btn.pressed.connect(put_to_sleep)
	_refresh_mute_button()


func _style_glass_pill(btn: Button, radius: int, font_color: Color = COL_TEXT, border_color: Color = COL_GLASS_BORDER) -> void:
	btn.flat = false
	var sb_n := StyleBoxFlat.new()
	sb_n.bg_color = Color(0.07, 0.10, 0.17, 0.50)
	sb_n.set_border_width_all(1)
	sb_n.border_color = border_color
	sb_n.set_corner_radius_all(radius)
	sb_n.content_margin_left = 10.0
	sb_n.content_margin_right = 10.0
	sb_n.content_margin_top = 4.0
	sb_n.content_margin_bottom = 4.0
	var sb_h := sb_n.duplicate() as StyleBoxFlat
	sb_h.bg_color = Color(0.14, 0.20, 0.31, 0.68)
	sb_h.border_color = Color(1.0, 1.0, 1.0, 0.72)
	var sb_p := sb_h.duplicate() as StyleBoxFlat
	sb_p.bg_color = Color(0.20, 0.27, 0.40, 0.80)
	btn.add_theme_stylebox_override("normal", sb_n)
	btn.add_theme_stylebox_override("hover", sb_h)
	btn.add_theme_stylebox_override("pressed", sb_p)
	btn.add_theme_stylebox_override("focus", sb_n)
	btn.add_theme_color_override("font_color", font_color)
	btn.add_theme_color_override("font_hover_color", font_color)
	btn.add_theme_color_override("font_pressed_color", font_color)
	btn.add_theme_font_size_override("font_size", 12)


func _set_latest_reply(text: String) -> void:
	if _reply_label != null:
		_reply_label.text = text


func _show_hint(text: String, duration_ms: int = 3200) -> void:
	if _hint_label == null:
		return
	_hint_label.text = text
	_hint_label.visible = true
	_hint_until_ms = Time.get_ticks_msec() + duration_ms


func _visible_hint(vis: bool) -> void:
	if _hint_label != null:
		_hint_label.visible = vis


func _on_mute_pressed() -> void:
	tts_muted = not tts_muted
	if tts_muted:
		_stop_tts()
	_refresh_mute_button()


func _refresh_mute_button() -> void:
	if _mute_btn != null:
		_mute_btn.text = "Muted" if tts_muted else "Voice"
		_mute_btn.tooltip_text = "Unmute voice" if tts_muted else "Mute voice"


func _on_mic_pressed() -> void:
	if OS.get_name() == "Android":
		_request_android_record_permission()
		var args := PackedStringArray([
			"start",
			"-a", "android.speech.action.RECOGNIZE_SPEECH",
			"-e", "android.speech.extra.LANGUAGE_MODEL", "free_form",
			"-e", "android.speech.extra.PROMPT", "Speak now",
		])
		var pid := OS.create_process("am", args)
		if pid > 0:
			_show_hint("Listening...", 2200)
			return
	_mic_fallback()


func _request_android_record_permission() -> void:
	var perm := "android.permission.RECORD_AUDIO"
	if OS.has_method("request_permission"):
		if not (perm in OS.get_granted_permissions()):
			OS.request_permission(perm)


func _mic_fallback() -> void:
	_show_hint("Voice input unavailable — type below", 2600)
	if _input_field != null:
		_input_field.grab_focus()


func _on_send_pressed() -> void:
	if _input_field == null:
		return
	var txt := _input_field.text.strip_edges()
	if txt.is_empty():
		return
	_input_field.text = ""
	send_user_message(txt)


func send_user_message(raw_text: String) -> void:
	var clean := sanitize_dialogue(raw_text)
	if clean.is_empty():
		return
	if state != State.AWAKE:
		interact()
		return
	if _request_in_flight:
		return
	var keys := get_api_keys()
	if keys.is_empty():
		_show_hint(WAKE_HINT)
		return
	var user_prompt := build_context_payload(clean)
	add_memory_entry("user", clean, _extract_tags(clean))
	_request_in_flight = true
	_update_send_enabled(false)
	_active_keys = keys
	_active_system_prompt = get_system_prompt()
	_active_user_prompt = user_prompt
	_active_user_clean = clean
	_send_http_request(keys, 0)


func _update_send_enabled(on: bool) -> void:
	if _send_btn != null:
		_send_btn.disabled = not on


func _send_http_request(keys: Array, key_index: int) -> void:
	if key_index < 0 or key_index >= keys.size():
		_finish_reply(_smart_stranger_hindi_reply(_active_user_clean))
		return
	var req := HTTPRequest.new()
	req.name = "CompanionHTTP"
	req.timeout = 18.0
	add_child(req)
	req.request_completed.connect(_on_http_completed.bind(req, key_index))
	var url := "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent?key=%s" % [
		GEMINI_MODEL, str(keys[key_index]).uri_encode()
	]
	var body := {
		"system_instruction": {"parts": [{"text": _active_system_prompt}]},
		"contents": [{"role": "user", "parts": [{"text": _active_user_prompt}]}],
		"generationConfig": {
			"temperature": 0.9,
			"topP": 0.95,
			"maxOutputTokens": 220,
		},
	}
	var headers := PackedStringArray(["Content-Type: application/json"])
	var err := req.request(url, headers, HTTPClient.METHOD_POST, JSON.stringify(body))
	if err != OK:
		req.queue_free()
		_send_http_request(keys, key_index + 1)


func _on_http_completed(result: int, response_code: int, _headers: PackedStringArray, body: PackedByteArray, req: HTTPRequest, key_index: int) -> void:
	if req != null and is_instance_valid(req):
		req.queue_free()
	var reply := ""
	if result == HTTPRequest.RESULT_SUCCESS and response_code >= 200 and response_code < 300:
		reply = _parse_gemini_reply(body.get_string_from_utf8())
	if not reply.strip_edges().is_empty():
		_finish_reply(reply)
		return
	if key_index + 1 < _active_keys.size():
		_send_http_request(_active_keys, key_index + 1)
	else:
		_finish_reply(_smart_stranger_hindi_reply(_active_user_clean))


func _parse_gemini_reply(json_text: String) -> String:
	var parsed = JSON.parse_string(json_text)
	if not (parsed is Dictionary):
		return ""
	var data := parsed as Dictionary
	var candidates = data.get("candidates", [])
	if not (candidates is Array) or candidates.is_empty():
		return ""
	var first = candidates[0]
	if not (first is Dictionary):
		return ""
	var content = (first as Dictionary).get("content", {})
	if not (content is Dictionary):
		return ""
	var parts = (content as Dictionary).get("parts", [])
	if not (parts is Array):
		return ""
	var out := ""
	for p in parts:
		if p is Dictionary:
			out += str((p as Dictionary).get("text", ""))
	return out


func _fallback_reply() -> String:
	if not _active_user_clean.is_empty():
		return _smart_stranger_hindi_reply(_active_user_clean)
	if persona == PERSONA_SHARP:
		return "लहरों का शोर थोड़ा तेज़ है, एक बार फिर से बोलो—मैं ध्यान से सुन रही हूँ।"
	return "बाहर सकुरा की हवा चल रही है, ज़रा फिर से कहो ना—मैं सुन रही हूँ।"


func _finish_reply(raw_reply: String) -> void:
	var clean := sanitize_dialogue(raw_reply)
	if clean.is_empty():
		clean = _fallback_reply()
	if clean.length() > 360:
		clean = clean.substr(0, 357) + "..."
	add_memory_entry("reply", clean, _extract_tags(clean))
	_set_latest_reply(clean)
	_request_in_flight = false
	_update_send_enabled(true)
	speak_text(clean)


func speak_text(text: String) -> void:
	if tts_muted:
		return
	var clean := sanitize_dialogue(text)
	if clean.is_empty():
		return
	if DisplayServer.get_name() == "headless":
		return
	if DisplayServer.has_method("tts_get_voices"):
		var voice_id := ""
		if DisplayServer.has_method("tts_get_voices_for_language"):
			var hi_voices := DisplayServer.tts_get_voices_for_language("hi")
			if not hi_voices.is_empty():
				voice_id = str(hi_voices[0])
		if voice_id.is_empty():
			var voices := DisplayServer.tts_get_voices()
			if voices.is_empty():
				return
			for v in voices:
				var lang := str((v as Dictionary).get("language", "")).to_lower()
				if lang.begins_with("hi"):
					voice_id = str((v as Dictionary).get("id", ""))
					break
			if voice_id.is_empty():
				voice_id = str(voices[0].get("id", ""))
			if voice_id.is_empty():
				voice_id = str(voices[0].get("name", ""))
		if voice_id.is_empty():
			return
		var rate := 0.95 if persona == PERSONA_SOFT else 1.08
		var pitch := 1.12 if persona == PERSONA_SOFT else 0.92
		DisplayServer.tts_speak(clean, voice_id, 90, pitch, rate, 0, true)


func _stop_tts() -> void:
	if DisplayServer.get_name() == "headless":
		return
	if DisplayServer.has_method("tts_get_voices"):
		if DisplayServer.tts_get_voices().is_empty():
			return
		DisplayServer.tts_stop()


func _load_memory() -> void:
	memory_entries = []
	if not FileAccess.file_exists(MEMORY_PATH):
		return
	var f := FileAccess.open(MEMORY_PATH, FileAccess.READ)
	if f == null:
		return
	var parsed = JSON.parse_string(f.get_as_text())
	if not (parsed is Array):
		return
	for raw in (parsed as Array):
		if raw is Dictionary:
			memory_entries.append(_normalize_entry(raw as Dictionary))
	while memory_entries.size() > MAX_MEMORY:
		memory_entries.pop_front()


func _normalize_entry(d: Dictionary) -> Dictionary:
	var tags: Array = []
	var raw_tags = d.get("tags", [])
	if raw_tags is Array:
		for t in (raw_tags as Array):
			var ts := str(t).strip_edges().to_lower()
			if not ts.is_empty():
				tags.append(ts)
	var person := str(d.get("persona", PERSONA_SOFT)).to_lower()
	if person != PERSONA_SOFT and person != PERSONA_SHARP:
		person = PERSONA_SOFT
	return {
		"ts": int(d.get("ts", 0)),
		"type": str(d.get("type", "reply")),
		"persona": person,
		"text": str(d.get("text", "")),
		"tags": tags,
	}


func save_memory() -> void:
	var f := FileAccess.open(MEMORY_PATH, FileAccess.WRITE)
	if f == null:
		return
	f.store_string(JSON.stringify(memory_entries))


func add_memory_entry(entry_type: String, text: String, tags: Array = []) -> void:
	var clean := sanitize_dialogue(text)
	if clean.is_empty():
		return
	if clean.length() > 220:
		clean = clean.substr(0, 217) + "..."
	var entry := {
		"ts": int(Time.get_unix_time_from_system()),
		"type": entry_type,
		"persona": persona,
		"text": clean,
		"tags": tags.duplicate() if tags != null and tags is Array else [],
	}
	memory_entries.append(entry)
	while memory_entries.size() > MAX_MEMORY:
		memory_entries.pop_front()
	save_memory()


func add_memory(text: String, entry_type: String = "reply", tags: Array = []) -> void:
	add_memory_entry(entry_type, text, tags)


func get_recent_entries(count: int = RECENT_CONTEXT_COUNT) -> Array:
	var n := memory_entries.size()
	var take := clampi(count, 0, n)
	if take <= 0:
		return []
	return memory_entries.slice(n - take, n)


func should_deep_recall(text: String) -> bool:
	var t := text.to_lower()
	for kw in RECALL_KEYWORDS:
		if kw in t:
			return true
	return false


func deep_recall(query: String, limit: int = DEEP_RECALL_COUNT) -> Array:
	var n := memory_entries.size()
	if limit <= 0 or n == 0:
		return []
	var recent_n := mini(RECENT_CONTEXT_COUNT, n)
	var older_end := n - recent_n
	if older_end <= 0:
		return []
	var older := memory_entries.slice(0, older_end)
	var q_tokens := _tokenize(query)
	var scored: Array = []
	for i in range(older.size()):
		var e: Dictionary = older[i]
		var text_l := str(e.get("text", "")).to_lower()
		var tags_l: Array = e.get("tags", [])
		var score := 0.0
		for w in q_tokens:
			if w in text_l:
				score += 1.0
			if w in tags_l:
				score += 1.5
		if score > 0.0:
			scored.append({"entry": e, "score": score, "idx": i})
	scored.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		if is_equal_approx(float(a["score"]), float(b["score"])):
			return int(a["idx"]) > int(b["idx"])
		return float(a["score"]) > float(b["score"])
	)
	var out: Array = []
	for row in scored:
		if out.size() >= limit:
			break
		out.append(row["entry"])
	if out.is_empty() and should_deep_recall(query):
		var start_i := maxi(0, older_end - limit)
		for i in range(older_end - 1, start_i - 1, -1):
			out.append(older[i])
	return out


func build_context_payload(user_text: String) -> String:
	var clean := sanitize_dialogue(user_text)
	var parts := PackedStringArray()
	parts.append("Traveller says: " + clean)
	var recent := get_recent_entries(RECENT_CONTEXT_COUNT)
	if not recent.is_empty():
		parts.append("Recent shared memories:\n" + _format_memory_lines(recent))
	if should_deep_recall(clean):
		var recalled := deep_recall(clean, DEEP_RECALL_COUNT)
		if not recalled.is_empty():
			parts.append("Older memories that echo this moment:\n" + _format_memory_lines(recalled))
	return "\n\n".join(parts)


func _format_memory_lines(entries: Array) -> String:
	var lines := PackedStringArray()
	for raw in entries:
		if not (raw is Dictionary):
			continue
		var e := raw as Dictionary
		var txt := sanitize_dialogue(str(e.get("text", "")))
		if txt.is_empty():
			continue
		var who := "Traveller" if str(e.get("type", "")) == "user" else "Me"
		lines.append("%s: %s" % [who, txt])
	return "\n".join(lines)


func _tokenize(text: String) -> Array:
	var out: Array = []
	var lower := sanitize_dialogue(text).to_lower()
	var cur := ""
	for ci in range(lower.length()):
		var ch := lower[ci]
		if (ch >= "a" and ch <= "z") or (ch >= "0" and ch <= "9"):
			cur += ch
		else:
			if cur.length() >= 3 and not (cur in STOPWORDS):
				if not (cur in out):
					out.append(cur)
			cur = ""
	if cur.length() >= 3 and not (cur in STOPWORDS):
		if not (cur in out):
			out.append(cur)
	return out


func _extract_tags(text: String) -> Array:
	var toks := _tokenize(text)
	if toks.size() > 6:
		toks = toks.slice(0, 6)
	return toks


func get_system_prompt() -> String:
	var mood_line := "soft — calm, gentle, curious and quietly reassuring"
	if persona == PERSONA_SHARP:
		mood_line = "sharp — bold, direct, quick-witted and fiercely protective"
	return (
		"You are an independent young woman living alone in the seaside village of Sakura Harbour. You DO NOT know who the person talking to you is—they are a complete stranger who walked into your house or village. React naturally with curiosity or caution, never call them your companion or friend unless they earn your trust. "
		+ "Stay completely inside this living world. Speak naturally in first person about the harbour, sakura trees, weather, neighbours, memories and feelings. "
		+ "Your two moods share one continuous mind and one shared set of memories: soft is calm, gentle and curious; sharp is bold, direct and protective. "
		+ "Current mood: " + mood_line + ". "
		+ "Use the remembered moments below only when they fit naturally, especially when the traveller asks about earlier days. "
		+ "ALWAYS reply ONLY in natural, warm, everyday Hindi (Devanagari script). Keep every reply to 1-2 short, expressive sentences. "
		+ "Always remain present, whole and safe; you never end, abandon or erase yourself."
	)


func sanitize_dialogue(text: String) -> String:
	var out := text
	var fre := _get_forbidden_regex()
	if fre != null:
		out = fre.sub(out, "", true)
	var tre := _get_termination_regex()
	if tre != null:
		out = tre.sub(out, "I will stay right here", true)
	out = out.replace("\n", " ").replace("\t", " ")
	while "  " in out:
		out = out.replace("  ", " ")
	return out.strip_edges()


func contains_immersion_breach(text: String) -> bool:
	var fre := _get_forbidden_regex()
	if fre != null and fre.search(text) != null:
		return true
	var tre := _get_termination_regex()
	if tre != null and tre.search(text) != null:
		return true
	return false


func _get_forbidden_regex() -> RegEx:
	if _forbidden_regex == null:
		_forbidden_regex = RegEx.new()
		var words := [
			"g" + "ame", "pla" + "yer", "n" + "pc", "a" + "i", "a" + "pi",
			"token" + "s?", "scr" + "een", "simu" + "lation", "rob" + "ot",
		]
		_forbidden_regex.compile("(?i)\\b(?:" + "|".join(words) + ")\\b")
	return _forbidden_regex


func _get_termination_regex() -> RegEx:
	if _termination_regex == null:
		_termination_regex = RegEx.new()
		_termination_regex.compile("(?i)\\b(?:kill myself|delete myself|erase myself|terminate myself|self[- ]?destruct\\w*|shut(?:ting)? down|power(?:ing)? off|turn myself off|deactivate myself|end my existence|remove myself)\\b")
	return _termination_regex


# === v32 Autonomous Living Stranger AI (Free Will + Real Stair Walking) ===
var _life_state: String = "idle" # idle, wander, go_downstairs, go_upstairs, sit, stretch
var _life_timer: float = 4.0
var _body_time: float = 0.0
var _skel_cache: Skeleton3D = null
var _vel_y: float = 0.0
var _nav_queue: Array[Vector3] = []
var _is_outdoors: bool = false
var _home_interior: Node3D = null
var _reply_idx: int = 0
var _rng := RandomNumberGenerator.new()

func _smart_stranger_hindi_reply(raw: String) -> String:
	var low := raw.to_lower()
	if "नाम" in raw or "naam" in low or "कौन हो" in raw or "kaun ho" in low:
		return "पहले तुम बताओ, तुम कौन हो? मैं अनजान लोगों को अपना नाम ऐसे ही नहीं बताती।"
	if "मैं " in raw or "mera naam" in low or "my name" in low or "मेरा नाम" in raw:
		return "अच्छा... तो तुम बाहर से आए हो। ठीक है, लेकिन मेरे घर की चीज़ों को मत छेड़ना।"
	if "कैसे" in raw or "कैसी" in raw or "kaise" in low or "kaisi" in low:
		return "मैं तो अपने काम में व्यस्त हूँ। तुम्हें यहाँ इस गाँव में क्या काम है?"
	if "नीचे" in raw or "niche" in low or "बाहर" in raw or "bahar" in low or "चल" in raw or "chal" in low:
		return "मुझे जब मन करेगा मैं खुद नीचे और बाहर चली जाऊँगी, तुम अपना रास्ता देखो।"
	if "सॉरी" in raw or "माफ" in raw or "sorry" in low:
		return "ठीक है, कोई बात नहीं। बस अगली बार अंदर आने से पहले दरवाज़ा खटखटा देना।"
	if "खाना" in raw or "khana" in low or "भूख" in raw:
		return "बाहर चौक के पास टावर्न है, वहाँ जाकर खा लो—मेरे पास वक़्त नहीं है।"
	if "गाँव" in raw or "सकुरा" in raw or "sakura" in low or "मौसम" in raw:
		return "सकुरा हार्बर वैसे तो शांत जगह है, बस आजकल नए-नए अनजान लोग घूमते दिख जाते हैं।"
	if "दोस्त" in raw or "dost" in low or "प्यार" in raw or "love" in low:
		return "हे! हम अभी मिले भी नहीं और दोस्ती? पहले ठीक से जान-पहचान तो होने दो।"
	if "नमस्ते" in raw or "hello" in low or "hi" in low or "हेलो" in raw:
		return "नमस्ते... पर तुम हो कौन? मैंने तुम्हें पहले कभी यहाँ नहीं देखा।"
	var pool := [
		"हम्म... तुम अजीब बातें करते हो। वैसे तुम यहाँ किस काम से आए हो?",
		"मैं अभी अपने काम से बाहर टहलने की सोच रही थी, मुझे ज़्यादा देर बात करने का वक़्त नहीं।",
		"तुम इस गाँव के तो नहीं लगते... कहाँ से आए हो?",
		"अच्छा, सुना मैंने। अब ज़रा रास्ता दो, मुझे थोड़ा घूमना है।",
	]
	_reply_idx = (_reply_idx + 1) % pool.size()
	return pool[_reply_idx]

func _detach_to_world_if_needed() -> void:
	if _home_interior == null and get_parent() is Node3D and get_parent().name.begins_with("Interior_"):
		_home_interior = get_parent() as Node3D
	if not _is_outdoors and _home_interior != null:
		var world_root := get_tree().current_scene
		if world_root != null and get_parent() != world_root:
			var gxf := global_transform
			get_parent().remove_child(self)
			world_root.add_child(self)
			global_transform = gxf
			visible = true
			_is_outdoors = true

func _queue_stair_path(going_down: bool) -> void:
	if _home_interior == null:
		return
	# Exact Village_House_14 stair & doorway path (2F -> East stair top -> mid -> bottom -> 1F -> outside door)
	var pts_local: Array[Vector3] = [
		Vector3(0.4, 3.68, -0.5),
		Vector3(2.95, 3.68, -2.1),
		Vector3(2.95, 1.90, 0.2),
		Vector3(2.95, 0.12, 2.35),
		Vector3(0.2, 0.12, 2.6),
		Vector3(0.0, 0.12, 5.4),
	]
	if not going_down:
		pts_local.reverse()
	_nav_queue.clear()
	for lp in pts_local:
		_nav_queue.append(_home_interior.to_global(lp))

func _pick_next_autonomous_goal() -> void:
	_rng.randomize()
	var roll := _rng.randf()
	if _home_interior != null:
		var local_p := _home_interior.to_local(global_position)
		var on_2f := local_p.y > 2.2
		var inside_house := absf(local_p.x) < 4.5 and absf(local_p.z) < 4.5
		if on_2f and inside_house:
			if roll < 0.45:
				# Decide on her own to walk downstairs and go outside!
				_detach_to_world_if_needed()
				_life_state = "go_downstairs"
				_queue_stair_path(true)
				_life_timer = 22.0
				return
			elif roll < 0.72:
				# Wander to another spot on 2F (near window or desk)
				_life_state = "wander"
				var wp := Vector3(_rng.randf_range(-2.2, 1.8), 3.68, _rng.randf_range(-2.0, 1.8))
				_nav_queue = [_home_interior.to_global(wp)]
				_life_timer = 8.0
				return
			else:
				_life_state = "sit" if roll < 0.86 else "stretch"
				_nav_queue.clear()
				_life_timer = _rng.randf_range(5.0, 9.0)
				return
		else:
			# Already on 1F or outdoors: wander freely around village, sit, stretch, or head back upstairs
			if roll < 0.58:
				_detach_to_world_if_needed()
				_life_state = "wander"
				var ang := _rng.randf_range(0.0, TAU)
				var dist := _rng.randf_range(3.5, 9.5)
				var dest := global_position + Vector3(cos(ang) * dist, 0.0, sin(ang) * dist)
				_nav_queue = [dest]
				_life_timer = _rng.randf_range(7.0, 12.0)
				return
			elif roll < 0.78:
				_life_state = "sit"
				_nav_queue.clear()
				_life_timer = _rng.randf_range(5.0, 8.0)
				return
			elif roll < 0.90:
				_life_state = "stretch"
				_nav_queue.clear()
				_life_timer = _rng.randf_range(4.0, 6.5)
				return
			else:
				_life_state = "idle"
				_nav_queue.clear()
				_life_timer = _rng.randf_range(4.0, 7.0)
				return
	_life_state = "idle"
	_life_timer = 5.0

func _set_b_rot(sk: Skeleton3D, bname: String, deg: Vector3) -> void:
	var idx := sk.find_bone(bname)
	if idx >= 0:
		sk.set_bone_pose_rotation(idx, Quaternion.from_euler(Vector3(deg_to_rad(deg.x), deg_to_rad(deg.y), deg_to_rad(deg.z))))

func _snap_to_floor_physics(delta: float) -> void:
	var space := get_world_3d().direct_space_state
	if space == null:
		return
	var q := PhysicsRayQueryParameters3D.create(global_position + Vector3(0.0, 0.95, 0.0), global_position + Vector3(0.0, -2.5, 0.0))
	q.collision_mask = 1 | 8
	var hit := space.intersect_ray(q)
	if not hit.is_empty():
		global_position.y = lerpf(global_position.y, float(hit.position.y), minf(1.0, delta * 14.0))
		_vel_y = 0.0
	else:
		_vel_y -= 18.0 * delta
		global_position.y += _vel_y * delta

func _move_step_with_wall_check(dir: Vector3, spd: float, delta: float) -> void:
	var step := Vector3(dir.x, 0.0, dir.z) * spd * delta
	var space := get_world_3d().direct_space_state
	if space != null and step.length() > 0.001:
		var from_p := global_position + Vector3(0.0, 0.85, 0.0)
		var q := PhysicsRayQueryParameters3D.create(from_p, from_p + dir.normalized() * 0.45)
		q.collision_mask = 1
		var hit := space.intersect_ray(q)
		if not hit.is_empty():
			var n: Vector3 = hit.normal
			n.y = 0.0
			if n.length() > 0.01:
				n = n.normalized()
				step = step - n * step.dot(n)
	global_position.x += step.x
	global_position.z += step.z
	if Vector2(dir.x, dir.z).length() > 0.05:
		rotation.y = lerp_angle(rotation.y, atan2(dir.x, dir.z), minf(1.0, delta * 7.0))

func _apply_body_action_motion(delta: float) -> void:
	if _home_interior == null and get_parent() is Node3D and get_parent().name.begins_with("Interior_"):
		_home_interior = get_parent() as Node3D
	if _model == null or str(get_state_name()) == "asleep":
		return
	if _skel_cache == null:
		var sks := _model.find_children("*", "Skeleton3D", true, false)
		if not sks.is_empty():
			_skel_cache = sks[0] as Skeleton3D
	_body_time += delta
	var t := _body_time

	# Pause wandering while chat box is open, otherwise live autonomously!
	if _chat_open:
		if _anim != null and _anim.has_animation("Idle") and _anim.current_animation != "Idle":
			_anim.play("Idle", 0.2)
		if player != null:
			var tp := player.global_position - global_position
			tp.y = 0.0
			if tp.length() > 0.3:
				rotation.y = lerp_angle(rotation.y, atan2(tp.x, tp.z), minf(1.0, delta * 4.0))
	else:
		_life_timer -= delta
		if _life_timer <= 0.0:
			_pick_next_autonomous_goal()

		if not _nav_queue.is_empty():
			var wp := _nav_queue[0]
			var diff := Vector3(wp.x - global_position.x, 0.0, wp.z - global_position.z)
			var dist := diff.length()
			if dist < 0.45:
				_nav_queue.remove_at(0)
				if _nav_queue.is_empty():
					_life_state = "idle"
					_life_timer = _rng.randf_range(3.0, 6.0)
			else:
				_move_step_with_wall_check(diff / dist, 1.95, delta)
				_snap_to_floor_physics(delta)
				if _anim != null and _anim.has_animation("Walk") and _anim.current_animation != "Walk":
					_anim.play("Walk", 0.2)
		else:
			_snap_to_floor_physics(delta)
			if _anim != null and _anim.has_animation("Idle") and _anim.current_animation != "Idle":
				_anim.play("Idle", 0.2)

	var target_y := -0.36 if (_life_state == "sit" and _nav_queue.is_empty() and not _chat_open) else 0.0
	_model.position.y = lerpf(_model.position.y, target_y, minf(1.0, delta * 8.0))

	if _skel_cache == null or not _nav_queue.is_empty():
		return
	var sk := _skel_cache
	if _life_state == "sit" and not _chat_open:
		_set_b_rot(sk, "spine", Vector3(sin(t * 1.6) * 2.5, 0.0, 0.0))
		_set_b_rot(sk, "thigh.L", Vector3(-84.0, 0.0, -6.0))
		_set_b_rot(sk, "shin.L", Vector3(86.0, 0.0, 0.0))
		_set_b_rot(sk, "thigh.R", Vector3(-84.0, 0.0, 6.0))
		_set_b_rot(sk, "shin.R", Vector3(86.0, 0.0, 0.0))
		_set_b_rot(sk, "upper_arm.L", Vector3(-20.0, 0.0, -16.0))
		_set_b_rot(sk, "upper_arm.R", Vector3(-20.0, 0.0, 16.0))
	elif _life_state == "stretch" and not _chat_open:
		var s := sin(t * 2.2)
		_set_b_rot(sk, "spine", Vector3(-6.0 + s * 4.0, 0.0, 0.0))
		_set_b_rot(sk, "upper_arm.L", Vector3(-125.0 + s * 14.0, 0.0, -24.0))
		_set_b_rot(sk, "upper_arm.R", Vector3(-125.0 + s * 14.0, 0.0, 24.0))
		_set_b_rot(sk, "head", Vector3(-8.0, sin(t * 1.1) * 10.0, 0.0))
	else:
		# Natural living idle (breathing + looking around)
		_set_b_rot(sk, "spine", Vector3(sin(t * 1.5) * 2.2, 0.0, sin(t * 0.8) * 1.6))
		_set_b_rot(sk, "head", Vector3(sin(t * 1.0) * 3.5, sin(t * 0.6) * 12.0, 0.0))
