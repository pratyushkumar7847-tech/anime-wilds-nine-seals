shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, specular_schlick_ggx;

uniform vec4 shallow_color : source_color = vec4(0.14, 0.88, 0.85, 0.72);
uniform vec4 deep_color : source_color = vec4(0.04, 0.42, 0.74, 0.94);
uniform vec4 sky_reflect_color : source_color = vec4(0.52, 0.86, 0.98, 1.0);
uniform vec4 foam_color : source_color = vec4(0.96, 0.99, 1.0, 1.0);
uniform float wave_speed : hint_range(0.05, 2.0) = 0.34;
uniform float wave_scale : hint_range(0.005, 0.25) = 0.042;
uniform float wave_height : hint_range(0.0, 0.4) = 0.06;
uniform float foam_width : hint_range(0.2, 3.0) = 1.45;

uniform sampler2D depth_tex : hint_depth_texture, filter_nearest;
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

	// Soft stylized ripples from Poly Haven normal map
	vec3 n1 = texture(ripple_normal_tex, uv1).rgb * 2.0 - 1.0;
	vec3 n2 = texture(ripple_normal_tex, uv2).rgb * 2.0 - 1.0;
	vec3 n_blend = normalize(vec3((n1.xy + n2.xy) * 0.34, 1.0));
	NORMAL_MAP = n_blend * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = 0.38;

	float c1 = texture(caustic_tex, uv1 * 1.25).r;
	float c2 = texture(caustic_tex, uv2 * 1.50).r;
	float pattern = c1 * 0.55 + c2 * 0.45;

	// Mobile-friendly depth check (Vulkan Reverse-Z NDC) for crisp shoreline & pier foam
	float raw_depth = texture(depth_tex, SCREEN_UV).r;
	vec4 view_pos = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, raw_depth, 1.0);
	view_pos.xyz /= max(view_pos.w, 0.0001);
	float water_depth = clamp((-VERTEX.z) - (-view_pos.z), 0.0, 24.0);

	float shallow_t = smoothstep(0.0, 3.6, water_depth);
	float bay_dist = clamp(length(v_world_pos.xz - vec2(-8.0, 0.0)) / 92.0, 0.0, 1.0);
	float depth_mix = clamp(shallow_t * 0.68 + bay_dist * 0.42, 0.0, 1.0);

	vec3 water_col = mix(shallow_color.rgb, deep_color.rgb, depth_mix);
	// Subtle bright turquoise caustic shimmer in shallow water
	water_col += vec3(0.06, 0.14, 0.12) * (1.0 - shallow_t) * smoothstep(0.45, 0.85, pattern);

	// Crisp white anime shoreline foam along beaches, rocks, and piers
	float contact_foam = 1.0 - smoothstep(0.04, 0.40, water_depth);
	float ripple_wave = sin(water_depth * 12.5 - TIME * 2.1 + c1 * 4.2) * 0.5 + 0.5;
	float shore_band = (1.0 - smoothstep(0.12, foam_width, water_depth)) * smoothstep(0.60, 0.82, ripple_wave + c2 * 0.24);
	float foam_mask = clamp(contact_foam * 0.96 + shore_band * 0.78, 0.0, 1.0);

	float crest = smoothstep(0.72, 0.88, pattern);
	float sparkle = smoothstep(0.86, 0.95, c1 * c2 * 1.55);

	float fresnel = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.4);
	water_col = mix(water_col, sky_reflect_color.rgb, fresnel * 0.36);
	water_col = mix(water_col, foam_color.rgb, clamp(foam_mask + crest * 0.20, 0.0, 1.0));

	ALBEDO = water_col;
	ROUGHNESS = mix(0.08, 0.32, foam_mask);
	METALLIC = 0.04;
	SPECULAR = 0.68;
	EMISSION = foam_color.rgb * (sparkle * 0.22 + foam_mask * 0.12);
	ALPHA = clamp(mix(shallow_color.a, deep_color.a, depth_mix) + foam_mask * 0.26, 0.0, 0.98);
}
