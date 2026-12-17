shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, specular_schlick_ggx;

// Lightweight 1-texture-tap painterly meadow shader with analytical world-space patch variation
uniform sampler2D grass_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform float grass_scale : hint_range(0.02, 0.5) = 0.14;
uniform vec3 macro_cool_col : source_color = vec3(0.275, 0.455, 0.215);
uniform vec3 macro_warm_col : source_color = vec3(0.510, 0.730, 0.290);

varying vec3 v_world_pos;
varying vec3 v_world_normal;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_normal = normalize(MODEL_NORMAL_MATRIX * NORMAL);
}

void fragment() {
	vec3 tex_col = texture(grass_albedo_tex, v_world_pos.xz * grass_scale).rgb;

	// Analytical multi-frequency meadow patches (0 extra texture taps)
	float p1 = sin(v_world_pos.x * 0.085 + cos(v_world_pos.z * 0.072) * 1.4);
	float p2 = cos(v_world_pos.z * 0.140 - sin(v_world_pos.x * 0.115) * 1.1);
	float patch_t = clamp((p1 * 0.58 + p2 * 0.42) * 0.5 + 0.5, 0.0, 1.0);

	vec3 wn = normalize(v_world_normal);
	vec3 sun_dir = normalize(vec3(0.413, 0.766, 0.492));
	float sun_face = clamp(dot(wn, sun_dir) * 0.5 + 0.5, 0.0, 1.0);

	vec3 macro_tint = mix(macro_cool_col, macro_warm_col, patch_t * 0.72 + sun_face * 0.28);
	ALBEDO = mix(tex_col, tex_col * (macro_tint * 1.55), 0.36);
	ROUGHNESS = 0.91;
	METALLIC = 0.0;
	SPECULAR = 0.10;
}
