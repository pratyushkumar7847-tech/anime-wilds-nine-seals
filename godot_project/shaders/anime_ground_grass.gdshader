shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, specular_schlick_ggx;

// Realistic Stylized Unified Terrain Shader: Smooth Organic Sand <-> Earth <-> Lush Grass <-> Stratified Rock
uniform sampler2D grass_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform float grass_scale : hint_range(0.02, 0.5) = 0.16;
uniform vec3 macro_cool_col : source_color = vec3(0.24, 0.43, 0.19);
uniform vec3 macro_warm_col : source_color = vec3(0.46, 0.64, 0.25);

varying vec3 v_world_pos;
varying vec3 v_world_normal;

float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	float a = hash21(i);
	float b = hash21(i + vec2(1.0, 0.0));
	float c = hash21(i + vec2(0.0, 1.0));
	float d = hash21(i + vec2(1.0, 1.0));
	return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbm2(vec2 p) {
	float v = 0.0;
	float amp = 0.55;
	for (int i = 0; i < 3; i++) {
		v += amp * vnoise(p);
		p = p * 2.07 + vec2(17.3, 9.2);
		amp *= 0.48;
	}
	return v;
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_normal = normalize(MODEL_NORMAL_MATRIX * NORMAL);
}

void fragment() {
	vec3 wn = normalize(v_world_normal);
	vec3 sun_dir = normalize(vec3(0.413, 0.766, 0.492));
	float sun_face = clamp(dot(wn, sun_dir) * 0.5 + 0.5, 0.0, 1.0);

	// Organic multi-scale world noise (eliminates all jagged triangle seams!)
	float n_macro = fbm2(v_world_pos.xz * 0.16);
	float n_mid = fbm2(v_world_pos.xz * 0.55 + vec2(3.1, 7.4));
	float n_fine = vnoise(v_world_pos.xz * 3.8);

	// 1. Lush realistic grass (macro + fine blade detail + natural meadow patches)
	vec3 g_tex_macro = texture(grass_albedo_tex, v_world_pos.xz * grass_scale).rgb;
	vec3 g_tex_fine = texture(grass_albedo_tex, v_world_pos.xz * (grass_scale * 3.7)).rgb;
	vec3 g_tex = mix(g_tex_macro, g_tex_fine, 0.34);
	vec3 grass_tint = mix(macro_cool_col, macro_warm_col, clamp(n_macro * 0.75 + sun_face * 0.25, 0.0, 1.0));
	vec3 grass_col = mix(g_tex, g_tex * (grass_tint * 1.65), 0.44);
	grass_col *= (0.91 + n_fine * 0.16);

	// 2. Realistic beach sand (wet shoreline + warm dry sand with wind ripples & pebbles)
	float ripple = sin(v_world_pos.x * 1.7 + v_world_pos.z * 1.1 + n_mid * 4.5) * 0.5 + 0.5;
	vec3 sand_dry = mix(vec3(0.76, 0.67, 0.50), vec3(0.84, 0.76, 0.59), ripple * 0.55 + n_fine * 0.45);
	vec3 sand_wet = vec3(0.48, 0.41, 0.31);
	float wet_shore = 1.0 - smoothstep(-0.15, 0.48, v_world_pos.y + (n_mid - 0.5) * 0.22);
	vec3 sand_col = mix(sand_dry, sand_wet, wet_shore);

	// Soft organic dirt-and-sand shoreline transition (ZERO zig-zag!)
	float height_warped = v_world_pos.y + (n_macro - 0.5) * 0.75 + (n_mid - 0.5) * 0.28;
	float sand_to_grass = smoothstep(0.42, 1.48, height_warped);
	float dirt_band = sin(sand_to_grass * 3.14159) * 0.52;
	vec3 earth_col = mix(vec3(0.36, 0.28, 0.20), vec3(0.48, 0.39, 0.28), n_mid) * (0.88 + n_fine * 0.22);

	vec3 flat_ground = mix(sand_col, grass_col, sand_to_grass);
	flat_ground = mix(flat_ground, earth_col, dirt_band * (0.65 + n_fine * 0.35));

	// 3. Realistic steep slope: stratified weathered rock + soil crevices + mossy top rim
	float strata_coord = v_world_pos.y * 2.1 + n_macro * 2.6 + n_mid * 0.9;
	float strata = sin(strata_coord * 3.14159) * 0.5 + 0.5;
	float crack = smoothstep(0.22, 0.48, fbm2(vec2(v_world_pos.x + v_world_pos.z, v_world_pos.y * 1.8) * 0.95));
	vec3 rock_dark = vec3(0.24, 0.25, 0.26);
	vec3 rock_mid = vec3(0.41, 0.40, 0.38);
	vec3 rock_warm = vec3(0.54, 0.51, 0.46);
	vec3 rock_col = mix(rock_dark, mix(rock_mid, rock_warm, strata), crack);
	rock_col = mix(rock_col, earth_col * 0.92, (1.0 - strata) * 0.34);
	rock_col *= (0.86 + n_fine * 0.26);

	// Blend flat ground into rock smoothly by slope + organic noise (replaces flat white wall!)
	float slope_warped = wn.y + (n_mid - 0.5) * 0.16 + (n_fine - 0.5) * 0.05;
	float rock_mask = 1.0 - smoothstep(0.58, 0.84, slope_warped);
	float soil_lip = smoothstep(0.52, 0.72, slope_warped) * (1.0 - smoothstep(0.72, 0.88, slope_warped));

	vec3 final_col = mix(flat_ground, rock_col, rock_mask);
	final_col = mix(final_col, earth_col, soil_lip * 0.62);

	ALBEDO = final_col;
	ROUGHNESS = mix(mix(0.92, 0.46, wet_shore * (1.0 - sand_to_grass)), 0.86, rock_mask);
	METALLIC = 0.0;
	SPECULAR = mix(mix(0.10, 0.35, wet_shore * (1.0 - sand_to_grass)), 0.18, rock_mask);
}
