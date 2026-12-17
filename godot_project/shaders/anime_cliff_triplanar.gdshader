shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, specular_schlick_ggx;

uniform sampler2D rock_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D grass_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;

uniform float triplanar_scale : hint_range(0.01, 0.5) = 0.075;
uniform float grass_scale : hint_range(0.02, 0.5) = 0.14;
uniform float normal_depth : hint_range(0.0, 1.5) = 0.52;
uniform float water_wet_height : hint_range(0.0, 4.0) = 1.8;

uniform vec3 rock_sun_col : source_color = vec3(0.678, 0.627, 0.541);    // #ADA08A Warm sunlit anime cliff
uniform vec3 rock_mid_col : source_color = vec3(0.463, 0.431, 0.376);    // #766E60 Weathered cliff stone
uniform vec3 rock_shadow_col : source_color = vec3(0.243, 0.235, 0.224); // #3E3C39 Crevice shadow
uniform vec3 grass_shaded_col : source_color = vec3(0.353, 0.561, 0.239); // #5A8F3D
uniform vec3 grass_sunlit_col : source_color = vec3(0.482, 0.702, 0.278); // #7BB347

varying vec3 v_world_pos;
varying vec3 v_world_normal;

float hash21(vec2 p) {
	p = fract(p * vec2(127.1, 311.7));
	p += dot(p, p + 34.5);
	return fract(p.x * p.y);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(hash21(i), hash21(i + vec2(1.0, 0.0)), f.x),
		mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_normal = normalize(MODEL_NORMAL_MATRIX * NORMAL);
}

void fragment() {
	vec3 wn = normalize(v_world_normal);
	vec3 blend_w = pow(abs(wn), vec3(4.0));
	blend_w /= max(blend_w.x + blend_w.y + blend_w.z, 0.0001);

	vec2 uv_x = v_world_pos.zy * triplanar_scale;
	vec2 uv_y = v_world_pos.xz * triplanar_scale;
	vec2 uv_z = v_world_pos.xy * triplanar_scale;

	vec3 rock_tex =
		texture(rock_albedo_tex, uv_x).rgb * blend_w.x +
		texture(rock_albedo_tex, uv_y).rgb * blend_w.y +
		texture(rock_albedo_tex, uv_z).rgb * blend_w.z;

	vec3 rock_nrm =
		texture(rock_normal_tex, uv_x).rgb * blend_w.x +
		texture(rock_normal_tex, uv_y).rgb * blend_w.y +
		texture(rock_normal_tex, uv_z).rgb * blend_w.z;

	// Stylized sunlit contrast across real 3D rock crevices & chiseled planes
	vec3 sun_dir = normalize(vec3(0.413, 0.766, 0.492));
	float sun_face = clamp(dot(wn, sun_dir) * 0.5 + 0.5, 0.0, 1.0);
	vec3 cliff_grade = mix(
		mix(rock_shadow_col, rock_mid_col, smoothstep(0.18, 0.54, sun_face)),
		rock_sun_col,
		smoothstep(0.54, 0.88, sun_face) * 0.62
	);
	float tex_luma = dot(rock_tex, vec3(0.299, 0.587, 0.114));
	vec3 rock_col = mix(rock_tex * vec3(1.06, 0.98, 0.88), cliff_grade * (0.68 + 0.58 * tex_luma), 0.52);

	// Automatic upward-facing slope grass blend on flat cliff tops & wide ledges (above shoreline)
	float grass_noise = (vnoise(v_world_pos.xz * 0.28) - 0.5) * 0.14 + (rock_tex.r - 0.5) * 0.08;
	float slope_blend = smoothstep(0.64, 0.84, wn.y + grass_noise);
	float above_water = smoothstep(1.25, 2.35, v_world_pos.y);
	float grass_mask = clamp(slope_blend * above_water, 0.0, 1.0);

	vec3 grass_tex = texture(grass_albedo_tex, v_world_pos.xz * grass_scale).rgb;
	float grass_var = vnoise(v_world_pos.xz * 0.12);
	vec3 grass_col = mix(grass_shaded_col, grass_sunlit_col, clamp(sun_face * 0.65 + grass_var * 0.35, 0.0, 1.0));
	grass_col = mix(grass_col, grass_tex, 0.45);

	// Subtle wet stone darkening near water level (world_pos.y < 1.8)
	float wet_mask = (1.0 - smoothstep(0.0, water_wet_height, v_world_pos.y)) * (1.0 - grass_mask);
	rock_col *= mix(1.0, 0.56, wet_mask);

	ALBEDO = mix(rock_col, grass_col, grass_mask);
	NORMAL_MAP = mix(rock_nrm, vec3(0.5, 0.5, 1.0), grass_mask * 0.85);
	NORMAL_MAP_DEPTH = normal_depth * (1.0 - grass_mask * 0.75);
	ROUGHNESS = mix(mix(0.91, 0.40, wet_mask), 0.88, grass_mask);
	METALLIC = 0.0;
	SPECULAR = mix(mix(0.16, 0.46, wet_mask), 0.14, grass_mask);
}
