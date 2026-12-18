shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, specular_schlick_ggx;

// v39 Unified Textured Terrain Shader using real downloaded grass, sand, rock & rock normal textures
uniform sampler2D grass_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D sand_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;

uniform float grass_scale : hint_range(0.02, 0.5) = 0.16;
uniform float sand_scale : hint_range(0.02, 0.5) = 0.18;
uniform float rock_scale : hint_range(0.05, 0.8) = 0.24;
uniform vec3 macro_cool_col : source_color = vec3(0.24, 0.44, 0.19);
uniform vec3 macro_warm_col : source_color = vec3(0.47, 0.66, 0.26);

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

	float n_macro = vnoise(v_world_pos.xz * 0.14);
	float n_mid = vnoise(v_world_pos.xz * 0.48 + vec2(3.1, 7.4));

	// 1. Real grass texture + natural meadow variation
	vec3 g_tex = texture(grass_albedo_tex, v_world_pos.xz * grass_scale).rgb;
	vec3 g_fine = texture(grass_albedo_tex, v_world_pos.xz * (grass_scale * 3.1)).rgb;
	vec3 grass_base = mix(g_tex, g_fine, 0.30);
	vec3 grass_tint = mix(macro_cool_col, macro_warm_col, clamp(n_macro * 0.70 + sun_face * 0.30, 0.0, 1.0));
	vec3 grass_col = mix(grass_base, grass_base * (grass_tint * 1.65), 0.42);

	// 2. Real sand texture + wet shoreline darkening
	vec3 s_tex = texture(sand_albedo_tex, v_world_pos.xz * sand_scale).rgb;
	float wet_shore = 1.0 - smoothstep(-0.10, 0.52, v_world_pos.y + (n_mid - 0.5) * 0.22);
	vec3 sand_col = mix(s_tex * 1.04, s_tex * vec3(0.58, 0.52, 0.44), wet_shore);

	// Smooth organic sand -> soil -> grass blend
	float height_warped = v_world_pos.y + (n_macro - 0.5) * 0.65 + (n_mid - 0.5) * 0.25;
	float sand_to_grass = smoothstep(0.40, 1.45, height_warped);
	float dirt_band = sin(sand_to_grass * 3.14159) * 0.48;
	vec3 earth_col = vec3(0.39, 0.30, 0.21) * (0.85 + n_mid * 0.28);

	vec3 flat_ground = mix(sand_col, grass_col, sand_to_grass);
	flat_ground = mix(flat_ground, earth_col, dirt_band);

	// 3. Real cliff rock texture + normal map projected along dominant wall axis (side-wall safe!)
	vec2 rock_uv = (an.x > an.z) ? vec2(v_world_pos.z, v_world_pos.y) : vec2(v_world_pos.x, v_world_pos.y);
	rock_uv *= rock_scale;
	vec3 rock_col = texture(rock_albedo_tex, rock_uv).rgb * vec3(0.92, 0.89, 0.84);
	vec3 rock_nor = texture(rock_normal_tex, rock_uv).rgb;

	// Blend flat ground into rock embankment by slope + noise
	float slope_warped = wn.y + (n_mid - 0.5) * 0.14;
	float rock_mask = 1.0 - smoothstep(0.58, 0.85, slope_warped);
	float soil_lip = smoothstep(0.52, 0.72, slope_warped) * (1.0 - smoothstep(0.72, 0.88, slope_warped));

	vec3 final_col = mix(flat_ground, rock_col, rock_mask);
	final_col = mix(final_col, earth_col, soil_lip * 0.55);

	ALBEDO = final_col;
	NORMAL_MAP = mix(vec3(0.5, 0.5, 1.0), rock_nor, rock_mask);
	NORMAL_MAP_DEPTH = 1.15;
	ROUGHNESS = mix(mix(0.91, 0.46, wet_shore * (1.0 - sand_to_grass)), 0.86, rock_mask);
	METALLIC = 0.0;
	SPECULAR = mix(mix(0.10, 0.34, wet_shore * (1.0 - sand_to_grass)), 0.20, rock_mask);
}
