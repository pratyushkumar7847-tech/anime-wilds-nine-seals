shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled;

uniform vec4 water_base : source_color = vec4(0.18, 0.76, 0.92, 0.92);
uniform vec4 water_deep : source_color = vec4(0.10, 0.56, 0.82, 0.96);
uniform vec4 foam_bright : source_color = vec4(0.94, 0.99, 1.0, 1.0);
uniform float scroll_speed : hint_range(0.2, 4.0) = 1.85;

float hash21(vec2 p) {
	p = fract(p * vec2(234.34, 567.21));
	p += dot(p, p + 34.42);
	return fract(p.x * p.y);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(hash21(i), hash21(i + vec2(1.0, 0.0)), f.x),
		mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

void fragment() {
	vec2 uv_fast = UV * vec2(10.0, 3.2) - vec2(0.0, TIME * scroll_speed);
	vec2 uv_slow = UV * vec2(16.0, 5.5) - vec2(0.0, TIME * scroll_speed * 0.72);
	float s1 = vnoise(uv_fast);
	float s2 = vnoise(uv_slow);
	float streak = smoothstep(0.42, 0.76, s1 * 0.62 + s2 * 0.45);
	float crest_foam = smoothstep(0.16, 0.0, UV.y) * (0.65 + 0.35 * s1);
	float plunge_foam = smoothstep(0.76, 1.0, UV.y) * (0.70 + 0.30 * s2);
	float edge_alpha = smoothstep(0.0, 0.10, UV.x) * smoothstep(1.0, 0.90, UV.x);

	float foam = clamp(streak * 0.78 + crest_foam * 0.75 + plunge_foam * 0.95, 0.0, 1.0);
	vec3 base_col = mix(water_base.rgb, water_deep.rgb, UV.y * 0.45);
	vec3 col = mix(base_col, foam_bright.rgb, foam);
	ALBEDO = col;
	EMISSION = col * (0.28 + foam * 0.32);
	ROUGHNESS = mix(0.18, 0.42, foam);
	ALPHA = clamp((water_base.a + foam * 0.12) * edge_alpha, 0.0, 1.0);
}
