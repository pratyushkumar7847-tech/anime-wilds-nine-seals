shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, specular_schlick_ggx;

uniform vec4 shallow_color : source_color = vec4(0.212, 0.761, 0.831, 0.86); // #36C2D4
uniform vec4 deep_color : source_color = vec4(0.059, 0.420, 0.549, 0.96);    // #0F6B8C
uniform vec4 sky_reflect_color : source_color = vec4(0.45, 0.78, 0.92, 1.0);
uniform vec4 foam_color : source_color = vec4(0.92, 0.98, 1.0, 1.0);
uniform float wave_speed : hint_range(0.05, 2.0) = 0.34;
uniform float wave_scale : hint_range(0.005, 0.25) = 0.042;
uniform float wave_height : hint_range(0.0, 0.4) = 0.05;

uniform sampler2D ripple_normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D caustic_tex : source_color, filter_linear_mipmap, repeat_enable;

varying vec3 v_world_pos;

void vertex() {
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float w1 = sin(wp.x * 0.24 + TIME * 1.25) * cos(wp.z * 0.20 + TIME * 1.05);
	float w2 = sin((wp.x + wp.z) * 0.46 - TIME * 1.60);
	VERTEX.y += (w1 * 0.65 + w2 * 0.35) * wave_height;
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 uv1 = v_world_pos.xz * wave_scale + vec2(TIME * wave_speed * 0.055, TIME * wave_speed * 0.038);
	vec2 uv2 = v_world_pos.xz * (wave_scale * 1.38) - vec2(TIME * wave_speed * 0.045, -TIME * wave_speed * 0.032);

	// Clean stylized world-space normal ripples (no depth texture)
	vec3 n1 = texture(ripple_normal_tex, uv1).rgb * 2.0 - 1.0;
	vec3 n2 = texture(ripple_normal_tex, uv2).rgb * 2.0 - 1.0;
	vec3 n_blend = normalize(vec3((n1.xy + n2.xy) * 0.32, 1.0));
	NORMAL_MAP = n_blend * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = 0.35;

	float c1 = texture(caustic_tex, uv1 * 1.25).r;
	float c2 = texture(caustic_tex, uv2 * 1.50).r;
	float pattern = c1 * 0.55 + c2 * 0.45;

	// World-space bay gradient: shallow turquoise (#36C2D4) inside harbour -> deep teal-blue (#0F6B8C) offshore
	vec2 bay_delta = (v_world_pos.xz - vec2(2.0, -4.0)) * vec2(0.85, 0.95);
	float bay_dist = clamp((length(bay_delta) - 18.0) / 86.0, 0.0, 1.0);
	float depth_mix = smoothstep(0.0, 1.0, bay_dist);

	vec3 water_col = mix(shallow_color.rgb, deep_color.rgb, depth_mix);
	// Gentle shallow caustic shimmer inside the harbour cove
	float shallow_mask = 1.0 - depth_mix;
	water_col += shallow_color.rgb * 0.14 * shallow_mask * smoothstep(0.48, 0.86, pattern);

	// Light shoreline / bay edge foam bands using world XZ proximity (NO depth texture)
	float shore_band_w = 1.0 - smoothstep(14.0, 21.0, abs(v_world_pos.x + 14.5));
	float shore_band_wf = 1.0 - smoothstep(38.0, 48.0, abs(v_world_pos.z + 42.0));
	float shore_prox = clamp(max(shore_band_w, shore_band_wf) * shallow_mask, 0.0, 1.0);
	float ripple_wave = sin(length(bay_delta) * 0.9 - TIME * 1.8 + c1 * 3.5) * 0.5 + 0.5;
	float shore_foam = shore_prox * smoothstep(0.68, 0.90, ripple_wave * 0.7 + c2 * 0.35) * 0.48;

	// Subtle wave crests & sun sparkles
	float crest = smoothstep(0.76, 0.92, pattern) * (0.16 + 0.12 * shallow_mask);
	float sparkle = smoothstep(0.88, 0.96, c1 * c2 * 1.45) * 0.35;
	float foam_mask = clamp(shore_foam + crest, 0.0, 0.55);

	float fresnel = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.6);
	water_col = mix(water_col, sky_reflect_color.rgb, fresnel * 0.24);
	water_col = mix(water_col, foam_color.rgb, foam_mask);

	ALBEDO = water_col;
	ROUGHNESS = mix(0.10, 0.28, foam_mask);
	METALLIC = 0.02;
	SPECULAR = 0.55;
	EMISSION = foam_color.rgb * (sparkle * 0.14 + foam_mask * 0.05);
	ALPHA = mix(shallow_color.a, deep_color.a, depth_mix);
}
