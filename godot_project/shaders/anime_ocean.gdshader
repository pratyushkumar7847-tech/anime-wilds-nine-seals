shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, specular_schlick_ggx;

// v40 Wuthering Waves Jinzhou Serene Water: Jade-Teal Deep + Clear Turquoise Shallows + Soft Sky Reflection
uniform vec4 shallow_color : source_color = vec4(0.30, 0.64, 0.69, 0.86);
uniform vec4 deep_color : source_color = vec4(0.14, 0.37, 0.45, 0.96);
uniform vec4 sky_reflect_color : source_color = vec4(0.62, 0.82, 0.92, 1.0);
uniform vec4 foam_color : source_color = vec4(0.90, 0.96, 0.98, 1.0);
uniform float wave_speed : hint_range(0.05, 2.0) = 0.26;
uniform float wave_scale : hint_range(0.005, 0.25) = 0.045;
uniform float wave_height : hint_range(0.0, 0.4) = 0.04;

uniform sampler2D ripple_normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D caustic_tex : source_color, filter_linear_mipmap, repeat_enable;

varying vec3 v_world_pos;

void vertex() {
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float w1 = sin(wp.x * 0.22 + TIME * 1.1) * cos(wp.z * 0.19 + TIME * 0.95);
	float w2 = sin((wp.x + wp.z) * 0.42 - TIME * 1.40);
	VERTEX.y += (w1 * 0.65 + w2 * 0.35) * wave_height;
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 uv1 = v_world_pos.xz * wave_scale + vec2(TIME * wave_speed * 0.050, TIME * wave_speed * 0.034);
	vec2 uv2 = v_world_pos.xz * (wave_scale * 1.42) - vec2(TIME * wave_speed * 0.042, -TIME * wave_speed * 0.028);

	vec3 n1 = texture(ripple_normal_tex, uv1).rgb * 2.0 - 1.0;
	vec3 n2 = texture(ripple_normal_tex, uv2).rgb * 2.0 - 1.0;
	vec3 n_blend = normalize(vec3((n1.xy + n2.xy) * 0.28, 1.0));
	NORMAL_MAP = n_blend * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = 0.30;

	float c1 = texture(caustic_tex, uv1 * 1.25).r;
	float c2 = texture(caustic_tex, uv2 * 1.50).r;
	float pattern = c1 * 0.55 + c2 * 0.45;

	vec2 bay_delta = (v_world_pos.xz - vec2(2.0, -4.0)) * vec2(0.85, 0.95);
	float bay_dist = clamp((length(bay_delta) - 18.0) / 86.0, 0.0, 1.0);
	float depth_mix = smoothstep(0.0, 1.0, bay_dist);

	vec3 water_col = mix(shallow_color.rgb, deep_color.rgb, depth_mix);
	float shallow_mask = 1.0 - depth_mix;
	water_col += shallow_color.rgb * 0.10 * shallow_mask * smoothstep(0.50, 0.88, pattern);

	float shore_band_w = 1.0 - smoothstep(14.0, 21.0, abs(v_world_pos.x + 14.5));
	float shore_band_wf = 1.0 - smoothstep(38.0, 48.0, abs(v_world_pos.z + 42.0));
	float shore_prox = clamp(max(shore_band_w, shore_band_wf) * shallow_mask, 0.0, 1.0);
	float ripple_wave = sin(length(bay_delta) * 0.85 - TIME * 1.5 + c1 * 3.2) * 0.5 + 0.5;
	float shore_foam = shore_prox * smoothstep(0.68, 0.90, ripple_wave * 0.7 + c2 * 0.35) * 0.40;

	float crest = smoothstep(0.78, 0.93, pattern) * (0.10 + 0.08 * shallow_mask);
	float sparkle = smoothstep(0.89, 0.97, c1 * c2 * 1.45) * 0.28;
	float foam_mask = clamp(shore_foam + crest, 0.0, 0.48);

	float fresnel = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	water_col = mix(water_col, sky_reflect_color.rgb, fresnel * 0.38);
	water_col = mix(water_col, foam_color.rgb, foam_mask);

	// Soft horizon mist over distant water
	float cam_dist = length(v_world_pos - CAMERA_POSITION_WORLD);
	water_col = mix(water_col, vec3(0.73, 0.83, 0.91), smoothstep(90.0, 320.0, cam_dist) * 0.45);

	ALBEDO = water_col;
	ROUGHNESS = mix(0.09, 0.28, foam_mask);
	METALLIC = 0.04;
	SPECULAR = 0.62;
	EMISSION = foam_color.rgb * (sparkle * 0.12 + foam_mask * 0.03);
	ALPHA = mix(shallow_color.a, deep_color.a, depth_mix);
}
