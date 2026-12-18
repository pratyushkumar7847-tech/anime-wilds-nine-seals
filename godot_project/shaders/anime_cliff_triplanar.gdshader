shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, specular_schlick_ggx;

// v43 High-Depth Jinzhou Cliff Shader: Crisp Rock Cracks, Procedural Crevice AO, Rich Slate Contrast & Mist
uniform sampler2D grass_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;

uniform float grass_scale : hint_range(0.02, 0.5) = 0.14;
uniform float rock_scale : hint_range(0.04, 0.8) = 0.19;
uniform float water_wet_height : hint_range(0.0, 4.0) = 1.8;

uniform vec3 slate_shadow_col : source_color = vec3(0.18, 0.23, 0.29);
uniform vec3 slate_mid_col : source_color = vec3(0.36, 0.43, 0.49);
uniform vec3 slate_sun_col : source_color = vec3(0.56, 0.62, 0.67);
uniform vec3 mist_col : source_color = vec3(0.73, 0.83, 0.91);

varying vec3 v_world_pos;
varying vec3 v_world_normal;

vec3 sample_triplanar(sampler2D tex, vec3 p, vec3 w, float scale) {
	vec3 x = texture(tex, p.zy * scale).rgb;
	vec3 y = texture(tex, p.xz * scale).rgb;
	vec3 z = texture(tex, p.xy * scale).rgb;
	return x * w.x + y * w.y + z * w.z;
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_normal = normalize(MODEL_NORMAL_MATRIX * NORMAL);
}

void fragment() {
	vec3 wn = normalize(v_world_normal);
	vec3 w = pow(abs(wn), vec3(4.0));
	w /= max(dot(w, vec3(1.0)), 0.0001);

	vec3 sun_dir = normalize(vec3(0.413, 0.766, 0.492));
	float sun_face = clamp(dot(wn, sun_dir) * 0.5 + 0.5, 0.0, 1.0);

	// True triplanar rock albedo & strong crisp normal map
	vec3 rock_raw = sample_triplanar(rock_albedo_tex, v_world_pos, w, rock_scale);
	vec3 rock_nor = sample_triplanar(rock_normal_tex, v_world_pos, w, rock_scale);
	float r_luma = dot(rock_raw, vec3(0.299, 0.587, 0.114));

	// Horizontal sedimentary ledges + vertical rock fissure cracks (fake deep AO!)
	float strata_w = v_world_pos.y * 1.10 + sin(v_world_pos.x * 0.20 + v_world_pos.z * 0.16) * 0.55;
	float h_ledge = sin(strata_w * 3.14159) * 0.5 + 0.5;
	float v_crack = abs(sin((v_world_pos.x * 0.55 - v_world_pos.z * 0.48) + sin(v_world_pos.y * 0.8) * 0.9));
	float crack_ao = smoothstep(0.06, 0.34, v_crack);
	float ledge_ao = smoothstep(0.08, 0.42, h_ledge);
	float crevice_ao = mix(0.56, 1.06, crack_ao * 0.55 + ledge_ao * 0.45);

	float tone = clamp(r_luma * 0.55 + sun_face * 0.35 + (h_ledge - 0.5) * 0.24, 0.0, 1.0);
	vec3 rock_col = mix(
		mix(slate_shadow_col, slate_mid_col, smoothstep(0.16, 0.54, tone)),
		slate_sun_col,
		smoothstep(0.58, 0.92, tone)
	);
	rock_col = mix(rock_col, rock_raw * vec3(0.80, 0.86, 0.91), 0.38) * crevice_ao;

	// Lush sage-emerald mossy grass draping cleanly over upward ledges
	float slope_blend = smoothstep(0.50, 0.75, wn.y + (h_ledge - 0.5) * 0.18);
	float above_water = smoothstep(1.15, 2.30, v_world_pos.y);
	float grass_mask = clamp(slope_blend * above_water, 0.0, 1.0);

	vec3 g_raw = texture(grass_albedo_tex, v_world_pos.xz * grass_scale).rgb;
	float g_luma = dot(g_raw, vec3(0.299, 0.587, 0.114));
	vec3 grass_col = mix(vec3(0.22, 0.35, 0.18), vec3(0.41, 0.53, 0.27), sun_face) * mix(0.82, 1.18, g_luma);

	// Darker damp rock rim near sand/water base
	float wet_mask = (1.0 - smoothstep(0.0, water_wet_height, v_world_pos.y)) * (1.0 - grass_mask);
	rock_col *= mix(1.0, 0.68, wet_mask);

	vec3 col = mix(rock_col, grass_col, grass_mask);

	// Clean aerial perspective (NO washed-out pale haze on foreground cliffs!)
	float cam_dist = length(v_world_pos - CAMERA_POSITION_WORLD);
	float dist_mist = smoothstep(75.0, 290.0, cam_dist) * 0.46;
	float low_mist = (1.0 - smoothstep(0.0, 14.0, v_world_pos.y)) * 0.12 * smoothstep(45.0, 140.0, cam_dist);
	float mist = clamp(dist_mist + low_mist, 0.0, 0.62);
	col = mix(col, mist_col, mist);

	ALBEDO = col;
	NORMAL_MAP = mix(rock_nor, vec3(0.5, 0.5, 1.0), grass_mask);
	NORMAL_MAP_DEPTH = 1.85;
	// Subtle cool fill only—preserves deep carved stone shadows!
	EMISSION = slate_shadow_col * (mix(0.06, 0.01, sun_face) * (1.0 - grass_mask));
	ROUGHNESS = mix(mix(0.90, 0.44, wet_mask), 0.90, grass_mask);
	METALLIC = 0.0;
	SPECULAR = mix(mix(0.16, 0.36, wet_mask), 0.09, grass_mask);
}
