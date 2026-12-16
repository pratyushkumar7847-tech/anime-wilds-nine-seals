shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, specular_schlick_ggx;

uniform vec4 shallow_color : source_color = vec4(0.12, 0.80, 0.82, 0.82);
uniform vec4 deep_color : source_color = vec4(0.05, 0.40, 0.64, 0.94);
uniform vec4 sky_reflect_color : source_color = vec4(0.42, 0.78, 0.96, 1.0);
uniform vec4 foam_color : source_color = vec4(0.94, 0.99, 1.0, 1.0);
uniform float wave_speed : hint_range(0.05, 2.0) = 0.36;
uniform float wave_scale : hint_range(0.005, 0.25) = 0.045;
uniform float wave_height : hint_range(0.0, 0.4) = 0.08;

uniform sampler2D ripple_normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D caustic_tex : source_color, filter_linear_mipmap, repeat_enable;

varying vec3 v_world_pos;

void vertex() {
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float w1 = sin(wp.x * 0.26 + TIME * 1.35) * cos(wp.z * 0.22 + TIME * 1.10);
	float w2 = sin((wp.x + wp.z) * 0.50 - TIME * 1.75);
	VERTEX.y += (w1 * 0.65 + w2 * 0.35) * wave_height;
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 uv1 = v_world_pos.xz * wave_scale + vec2(TIME * wave_speed * 0.06, TIME * wave_speed * 0.04);
	vec2 uv2 = v_world_pos.xz * (wave_scale * 1.45) - vec2(TIME * wave_speed * 0.05, -TIME * wave_speed * 0.035);

	// Sample Poly Haven CC0 normal & caustic textures
	vec3 n1 = texture(ripple_normal_tex, uv1).rgb * 2.0 - 1.0;
	vec3 n2 = texture(ripple_normal_tex, uv2).rgb * 2.0 - 1.0;
	vec3 n_blend = normalize(vec3((n1.xy + n2.xy) * 0.42, 1.0));
	NORMAL_MAP = n_blend * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = 0.55;

	float c1 = texture(caustic_tex, uv1 * 1.3).r;
	float c2 = texture(caustic_tex, uv2 * 1.6).r;
	float pattern = c1 * 0.55 + c2 * 0.45;

	float crest = smoothstep(0.68, 0.84, pattern);
	float sparkle = smoothstep(0.84, 0.94, c1 * c2 * 1.55);

	// Distance gradient from turquoise harbour bay to deeper cerulean ocean
	float bay_dist = clamp(length(v_world_pos.xz - vec2(-8.0, 0.0)) / 92.0, 0.0, 1.0);
	vec3 water_col = mix(shallow_color.rgb, deep_color.rgb, bay_dist * 0.82 + pattern * 0.14);

	// Subtle Fresnel sky reflection matching Zone 1 refs 02, 05, 13
	float fresnel = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.2);
	water_col = mix(water_col, sky_reflect_color.rgb, fresnel * 0.42);
	water_col = mix(water_col, foam_color.rgb, crest * 0.30);

	ALBEDO = water_col;
	ROUGHNESS = mix(0.10, 0.04, fresnel);
	METALLIC = 0.06;
	SPECULAR = 0.72;
	EMISSION = foam_color.rgb * (sparkle * 0.28);
	ALPHA = mix(shallow_color.a, deep_color.a, bay_dist);
}
