shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, specular_schlick_ggx;

// v41 True Triplanar Stylized Cliff Shader (godotshaders.com method + Wuthering Waves Jinzhou palette)
uniform sampler2D grass_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;

uniform float grass_scale : hint_range(0.02, 0.5) = 0.14;
uniform float rock_scale : hint_range(0.04, 0.8) = 0.16;
uniform float water_wet_height : hint_range(0.0, 4.0) = 1.8;

uniform vec3 slate_shadow_col : source_color = vec3(0.28, 0.35, 0.42);
uniform vec3 slate_mid_col : source_color = vec3(0.47, 0.54, 0.60);
uniform vec3 slate_sun_col : source_color = vec3(0.64, 0.70, 0.74);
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

	// True 3-axis triplanar rock albedo & normal (ZERO vertical stretching!)
	vec3 rock_raw = sample_triplanar(rock_albedo_tex, v_world_pos, w, rock_scale);
	vec3 rock_nor = sample_triplanar(rock_normal_tex, v_world_pos, w, rock_scale);
	float r_luma = dot(rock_raw, vec3(0.299, 0.587, 0.114));

	float strata_w = v_world_pos.y * 1.15 + sin(v_world_pos.x * 0.18 + v_world_pos.z * 0.14) * 0.45;
	float strata = (sin(strata_w * 3.14159) * 0.5 + sin(strata_w * 7.2) * 0.25) * 0.14;
	float tone = clamp(r_luma * 0.58 + sun_face * 0.42 + strata, 0.0, 1.0);
	vec3 rock_col = mix(
		mix(slate_shadow_col, slate_mid_col, smoothstep(0.18, 0.54, tone)),
		slate_sun_col,
		smoothstep(0.58, 0.90, tone)
	);
	rock_col = mix(rock_col, rock_raw * vec3(0.84, 0.89, 0.93), 0.36);

	// Mossy sage-emerald grass cap on upward ledges
	float slope_blend = smoothstep(0.55, 0.78, wn.y + strata * 0.5);
	float above_water = smoothstep(1.20, 2.40, v_world_pos.y);
	float grass_mask = clamp(slope_blend * above_water, 0.0, 1.0);

	vec3 g_raw = texture(grass_albedo_tex, v_world_pos.xz * grass_scale).rgb;
	float g_luma = dot(g_raw, vec3(0.299, 0.587, 0.114));
	vec3 grass_col = mix(vec3(0.28, 0.39, 0.23), vec3(0.45, 0.55, 0.31), sun_face) * mix(0.86, 1.16, g_luma);

	float wet_mask = (1.0 - smoothstep(0.0, water_wet_height, v_world_pos.y)) * (1.0 - grass_mask);
	rock_col *= mix(1.0, 0.76, wet_mask);

	vec3 col = mix(rock_col, grass_col, grass_mask);

	float cam_dist = length(v_world_pos - CAMERA_POSITION_WORLD);
	float dist_mist = smoothstep(50.0, 250.0, cam_dist) * 0.52;
	float low_mist = (1.0 - smoothstep(0.0, 18.0, v_world_pos.y)) * 0.16 * smoothstep(30.0, 120.0, cam_dist);
	float mist = clamp(dist_mist + low_mist, 0.0, 0.68);
	col = mix(col, mist_col, mist);

	ALBEDO = col;
	NORMAL_MAP = mix(rock_nor, vec3(0.5, 0.5, 1.0), grass_mask);
	NORMAL_MAP_DEPTH = 1.65;
	EMISSION = slate_shadow_col * (mix(0.22, 0.04, sun_face) * (1.0 - grass_mask)) + mist_col * (mist * 0.16);
	ROUGHNESS = mix(mix(0.88, 0.46, wet_mask), 0.90, grass_mask);
	METALLIC = 0.0;
	SPECULAR = mix(mix(0.14, 0.34, wet_mask), 0.10, grass_mask);
}
