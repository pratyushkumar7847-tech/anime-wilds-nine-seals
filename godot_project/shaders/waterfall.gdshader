shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, specular_schlick_ggx;

uniform sampler2D foam_streak_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D foam_opacity_tex : source_color, filter_linear_mipmap, repeat_enable;

uniform vec4 water_base : source_color = vec4(0.16, 0.78, 0.92, 0.90);
uniform vec4 water_deep : source_color = vec4(0.08, 0.54, 0.80, 0.95);
uniform vec4 foam_bright : source_color = vec4(0.95, 0.99, 1.0, 1.0);
uniform float scroll_speed : hint_range(0.2, 4.0) = 1.65;

void fragment() {
	vec2 uv_fast = UV * vec2(1.8, 1.1) - vec2(0.0, TIME * scroll_speed);
	vec2 uv_slow = UV * vec2(3.0, 1.6) - vec2(0.02, TIME * scroll_speed * 0.65);
	float s1 = texture(foam_streak_tex, uv_fast).r;
	float s2 = texture(foam_opacity_tex, uv_slow).r;

	// Crisp anime cascading water streaks + bright crest curl + churning plunge base
	float streak = smoothstep(0.32, 0.78, s1 * 0.72 + s2 * 0.36);
	float crest_foam = (1.0 - smoothstep(0.0, 0.20, UV.y)) * (0.62 + 0.38 * s1);
	float plunge_foam = smoothstep(0.72, 1.0, UV.y) * (0.72 + 0.28 * s2);
	float edge_alpha = smoothstep(0.0, 0.12, UV.x) * (1.0 - smoothstep(0.88, 1.0, UV.x));

	float foam = clamp(streak * 0.80 + crest_foam * 0.82 + plunge_foam * 0.96, 0.0, 1.0);
	vec3 base_col = mix(water_base.rgb, water_deep.rgb, UV.y * 0.42);
	vec3 col = mix(base_col, foam_bright.rgb, foam);

	ALBEDO = col;
	EMISSION = col * (0.24 + foam * 0.34);
	ROUGHNESS = mix(0.16, 0.40, foam);
	SPECULAR = 0.45;
	ALPHA = clamp((water_base.a + foam * 0.14) * edge_alpha, 0.0, 1.0);
}
