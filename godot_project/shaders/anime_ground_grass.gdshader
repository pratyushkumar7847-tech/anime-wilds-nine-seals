shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, specular_schlick_ggx;

// v40 Wuthering Waves Jinzhou Terrain: Muted Sage-Emerald Grass + Organic Sand/Earth + Textured Slate Slopes
uniform sampler2D grass_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D sand_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;

uniform float grass_scale : hint_range(0.02, 0.5) = 0.14;
uniform float sand_scale : hint_range(0.02, 0.5) = 0.17;
uniform float rock_scale : hint_range(0.05, 0.8) = 0.22;

// Jinzhou muted olive-sage daylight palette (eliminates neon lime grass!)
uniform vec3 grass_shadow_col : source_color = vec3(0.28, 0.39, 0.23);
uniform vec3 grass_sunlit_col : source_color = vec3(0.45, 0.55, 0.31);
uniform vec3 mist_col : source_color = vec3(0.72, 0.82, 0.90);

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
	return mix(
		mix(hash21(i), hash21(i + vec2(1.0, 0.0)), u.x),
		mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), u.x),
		u.y
	);
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_normal = normalize(MODEL_NORMAL_MATRIX * NORMAL);
}

void fragment() {
	vec3 wn = normalize(v_world_normal);
	vec3 an = abs(wn);
	vec3 sun_dir = normalize(vec3(0.413, 0.766, 0.492));
	float sun_face = clamp(dot(wn, sun_dir) * 0.5 + 0.5, 0.0, 1.0);

	float n_macro = vnoise(v_world_pos.xz * 0.11);
	float n_mid = vnoise(v_world_pos.xz * 0.42 + vec2(3.1, 7.4));

	// 1. Painterly Jinzhou olive-sage grass (real texture blended into soft natural palette)
	vec3 g_tex = texture(grass_albedo_tex, v_world_pos.xz * grass_scale).rgb;
	vec3 g_fine = texture(grass_albedo_tex, v_world_pos.xz * (grass_scale * 3.0)).rgb;
	float g_luma = dot(mix(g_tex, g_fine, 0.32), vec3(0.299, 0.587, 0.114));
	vec3 grass_palette = mix(grass_shadow_col, grass_sunlit_col, clamp(n_macro * 0.65 + sun_face * 0.35, 0.0, 1.0));
	vec3 grass_col = grass_palette * mix(0.84, 1.18, clamp(g_luma * 1.15, 0.0, 1.0));

	// 2. Real sand texture + soft damp shoreline
	vec3 s_tex = texture(sand_albedo_tex, v_world_pos.xz * sand_scale).rgb;
	float wet_shore = 1.0 - smoothstep(-0.10, 0.55, v_world_pos.y + (n_mid - 0.5) * 0.22);
	vec3 sand_col = mix(s_tex * vec3(0.95, 0.90, 0.82), s_tex * vec3(0.56, 0.52, 0.46), wet_shore);

	// Smooth organic sand -> warm earth -> sage grass transition
	float height_warped = v_world_pos.y + (n_macro - 0.5) * 0.70 + (n_mid - 0.5) * 0.28;
	float sand_to_grass = smoothstep(0.38, 1.55, height_warped);
	float dirt_band = sin(sand_to_grass * 3.14159) * 0.46;
	vec3 earth_col = vec3(0.46, 0.40, 0.32) * (0.86 + n_mid * 0.26);

	vec3 flat_ground = mix(sand_col, grass_col, sand_to_grass);
	flat_ground = mix(flat_ground, earth_col, dirt_band);

	// 3. Textured cool blue-slate rock embankment with real normal relief
	vec2 rock_uv = (an.x > an.z) ? vec2(v_world_pos.z, v_world_pos.y) : vec2(v_world_pos.x, v_world_pos.y);
	rock_uv *= rock_scale;
	vec3 rock_raw = texture(rock_albedo_tex, rock_uv).rgb;
	float r_luma = dot(rock_raw, vec3(0.299, 0.587, 0.114));
	float st = sin(v_world_pos.y * 2.8 + sin(v_world_pos.x * 0.25 + v_world_pos.z * 0.22) * 0.8) * 0.12;
	float vcr = smoothstep(0.08, 0.36, abs(sin((v_world_pos.x * 0.55 - v_world_pos.z * 0.48) + sin(v_world_pos.y * 0.8) * 0.9)));
	vec3 rock_slate = mix(vec3(0.22, 0.28, 0.34), vec3(0.53, 0.59, 0.64), clamp(r_luma * 1.08 + st, 0.0, 1.0)) * mix(0.62, 1.06, vcr);
	vec3 rock_col = mix(rock_slate, rock_raw * vec3(0.84, 0.88, 0.90), 0.38);
	vec3 rock_nor = texture(rock_normal_tex, rock_uv).rgb;

	float slope_warped = wn.y + (n_mid - 0.5) * 0.15;
	float rock_mask = 1.0 - smoothstep(0.58, 0.84, slope_warped);
	float soil_lip = smoothstep(0.52, 0.72, slope_warped) * (1.0 - smoothstep(0.72, 0.88, slope_warped));

	vec3 col = mix(flat_ground, rock_col, rock_mask);
	col = mix(col, earth_col, soil_lip * 0.52);

	// Soft distance aerial perspective matching Jinzhou sky haze
	float cam_dist = length(v_world_pos - CAMERA_POSITION_WORLD);
	float haze = smoothstep(75.0, 290.0, cam_dist) * 0.34;
	col = mix(col, mist_col, haze);

	ALBEDO = col;
	NORMAL_MAP = mix(vec3(0.5, 0.5, 1.0), rock_nor, rock_mask);
	NORMAL_MAP_DEPTH = 1.85;
	ROUGHNESS = mix(mix(0.92, 0.48, wet_shore * (1.0 - sand_to_grass)), 0.88, rock_mask);
	METALLIC = 0.0;
	SPECULAR = mix(mix(0.08, 0.30, wet_shore * (1.0 - sand_to_grass)), 0.16, rock_mask);
}
