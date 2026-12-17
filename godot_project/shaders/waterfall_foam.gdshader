shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled;

uniform sampler2D foam_opacity_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform vec4 foam_color : source_color = vec4(0.92, 0.98, 1.0, 0.88);
uniform float scroll_speed : hint_range(0.1, 2.0) = 0.55;

void fragment() {
	vec2 uv_ring = vec2(UV.x * 4.0, UV.y * 1.4 - TIME * scroll_speed);
	vec2 uv_sub = vec2(UV.x * 6.0 + 0.25, UV.y * 2.0 - TIME * scroll_speed * 0.72);
	float f1 = texture(foam_opacity_tex, uv_ring).r;
	float f2 = texture(foam_opacity_tex, uv_sub).r;
	float ring_band = smoothstep(0.32, 0.76, f1 * 0.65 + f2 * 0.45);
	float radial_fade = (1.0 - smoothstep(0.45, 1.0, UV.y)) * smoothstep(0.0, 0.10, UV.y);
	float inner_boil = (1.0 - smoothstep(0.05, 0.38, UV.y)) * 0.75;
	float alpha = clamp((ring_band * radial_fade + inner_boil) * foam_color.a, 0.0, 0.92);
	ALBEDO = foam_color.rgb;
	ALPHA = alpha;
}
