shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, specular_schlick_ggx;

uniform sampler2D leaf_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform vec3 highlight_col : source_color = vec3(0.498, 0.722, 0.259);
uniform vec3 shadow_col : source_color = vec3(0.176, 0.369, 0.220);
uniform float rim_strength : hint_range(0.0, 0.5) = 0.14;
uniform float alpha_cutoff : hint_range(0.0, 0.95) = 0.42;
uniform float saturation : hint_range(0.0, 2.0) = 1.0;
uniform float tint_strength : hint_range(0.0, 1.0) = 0.0;
uniform vec3 tint_top : source_color = vec3(0.62, 0.78, 0.36);
uniform vec3 tint_bottom : source_color = vec3(0.25, 0.42, 0.30);

varying vec3 v_world_normal;

void vertex() {
	v_world_normal = normalize(MODEL_NORMAL_MATRIX * NORMAL);
}

void fragment() {
	vec4 tex_c = texture(leaf_tex, UV);
	ALPHA = tex_c.a;
	ALPHA_SCISSOR_THRESHOLD = alpha_cutoff;

	vec3 wn = normalize(v_world_normal);
	vec3 sun_dir = normalize(vec3(0.413, 0.766, 0.492));
	float ndotl = dot(wn, sun_dir) * 0.5 + 0.5;
	float up_bias = wn.y * 0.5 + 0.5;
	float tone = smoothstep(0.22, 0.78, ndotl * 0.58 + up_bias * 0.42);

	vec3 two_tone = mix(shadow_col, highlight_col, tone);
	vec3 col = mix(two_tone, tex_c.rgb, 0.48);
	// Gentle vibrance + vertical world-space gradient tint for lush greenery.
	// Sakura materials leave saturation=1.0 and tint_strength=0.0 so pink blossoms stay untouched.
	float lum = dot(col, vec3(0.299, 0.587, 0.114));
	col = mix(vec3(lum), col, saturation);
	float grad_t = clamp(wn.y * 0.5 + 0.5, 0.0, 1.0);
	vec3 grad_tint = mix(tint_bottom, tint_top, grad_t);
	col = mix(col, col * grad_tint * 1.42, tint_strength);

	float rim = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 2.6) * rim_strength * smoothstep(0.25, 0.85, ndotl);
	ALBEDO = col;
	EMISSION = highlight_col * (0.06 + rim);
	ROUGHNESS = 0.82;
	METALLIC = 0.0;
	SPECULAR = 0.12;
}
