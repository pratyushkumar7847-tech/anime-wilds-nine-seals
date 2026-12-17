shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, specular_schlick_ggx;

// Lightweight Mobile Stylized Cliff & Plateau Shader (ZERO 3-tap triplanar sampling!)
uniform sampler2D grass_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;

uniform float grass_scale : hint_range(0.02, 0.5) = 0.14;
uniform float water_wet_height : hint_range(0.0, 4.0) = 1.8;

uniform vec3 rock_sun_col : source_color = vec3(0.706, 0.745, 0.776);    // #B4BEC6 Cool light silver-grey
uniform vec3 rock_mid_col : source_color = vec3(0.463, 0.518, 0.565);    // #768490 Weathered blue-slate stone
uniform vec3 rock_shadow_col : source_color = vec3(0.302, 0.365, 0.420); // #4D5D6B Soft cool blue-grey shadow floor
uniform vec3 grass_shaded_col : source_color = vec3(0.353, 0.561, 0.239); // #5A8F3D
uniform vec3 grass_sunlit_col : source_color = vec3(0.482, 0.702, 0.278); // #7BB347

varying vec3 v_world_pos;
varying vec3 v_world_normal;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_normal = normalize(MODEL_NORMAL_MATRIX * NORMAL);
}

void fragment() {
	vec3 wn = normalize(v_world_normal);
	vec3 sun_dir = normalize(vec3(0.413, 0.766, 0.492));
	float sun_face = clamp(dot(wn, sun_dir) * 0.5 + 0.5, 0.0, 1.0);

	// Subtle stylized rock strata bands along world-Y (0 texture samples!)
	float strata = sin(v_world_pos.y * 1.15 + (v_world_pos.x + v_world_pos.z) * 0.18) * 0.07;
	float tone = clamp(sun_face + strata, 0.0, 1.0);

	// Soft 3-band stylized anime cel slate stone (never muddy brown, never pitch-black)
	vec3 rock_col = mix(
		mix(rock_shadow_col, rock_mid_col, smoothstep(0.18, 0.50, tone)),
		rock_sun_col,
		smoothstep(0.54, 0.84, tone)
	);

	// World-Y upward grass blend on flat cliff tops & shelves (1 single texture sample)
	float slope_blend = smoothstep(0.64, 0.82, wn.y + strata * 0.4);
	float above_water = smoothstep(1.25, 2.35, v_world_pos.y);
	float grass_mask = clamp(slope_blend * above_water, 0.0, 1.0);

	vec3 grass_tex = texture(grass_albedo_tex, v_world_pos.xz * grass_scale).rgb;
	vec3 grass_col = mix(grass_shaded_col, grass_sunlit_col, smoothstep(0.25, 0.82, sun_face));
	grass_col = mix(grass_col, grass_tex, 0.35);

	// Subtle shoreline wet stone darkening near water level
	float wet_mask = (1.0 - smoothstep(0.0, water_wet_height, v_world_pos.y)) * (1.0 - grass_mask);
	rock_col *= mix(1.0, 0.74, wet_mask);

	ALBEDO = mix(rock_col, grass_col, grass_mask);
	// Cool blue-slate shadow lift so shadowed backs stay clean slate
	float shade_lift = mix(0.26, 0.06, sun_face) * (1.0 - grass_mask) * (1.0 - wet_mask * 0.35);
	EMISSION = rock_shadow_col * shade_lift;
	ROUGHNESS = mix(mix(0.88, 0.45, wet_mask), 0.88, grass_mask);
	METALLIC = 0.0;
	SPECULAR = mix(mix(0.14, 0.40, wet_mask), 0.12, grass_mask);
}
