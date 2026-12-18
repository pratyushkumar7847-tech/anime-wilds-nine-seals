shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, specular_schlick_ggx;

// v39 Textured Cliff & Boulder Shader using real downloaded rock albedo, rock normal & grass textures
uniform sampler2D grass_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;

uniform float grass_scale : hint_range(0.02, 0.5) = 0.14;
uniform float rock_scale : hint_range(0.05, 0.8) = 0.20;
uniform float water_wet_height : hint_range(0.0, 4.0) = 1.8;

varying vec3 v_world_pos;
varying vec3 v_world_normal;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_normal = normalize(MODEL_NORMAL_MATRIX * NORMAL);
}

void fragment() {
	vec3 wn = normalize(v_world_normal);
	vec3 an = abs(wn);
	vec2 rock_uv = (an.x > an.z) ? vec2(v_world_pos.z, v_world_pos.y) : vec2(v_world_pos.x, v_world_pos.y);
	rock_uv *= rock_scale;

	vec3 rock_col = texture(rock_albedo_tex, rock_uv).rgb * vec3(0.95, 0.94, 0.92);
	vec3 rock_nor = texture(rock_normal_tex, rock_uv).rgb;

	float slope_blend = smoothstep(0.64, 0.82, wn.y);
	float above_water = smoothstep(1.25, 2.35, v_world_pos.y);
	float grass_mask = clamp(slope_blend * above_water, 0.0, 1.0);

	vec3 grass_col = texture(grass_albedo_tex, v_world_pos.xz * grass_scale).rgb;
	float wet_mask = (1.0 - smoothstep(0.0, water_wet_height, v_world_pos.y)) * (1.0 - grass_mask);
	rock_col *= mix(1.0, 0.72, wet_mask);

	ALBEDO = mix(rock_col, grass_col, grass_mask);
	NORMAL_MAP = mix(rock_nor, vec3(0.5, 0.5, 1.0), grass_mask);
	NORMAL_MAP_DEPTH = 1.1;
	ROUGHNESS = mix(mix(0.86, 0.45, wet_mask), 0.90, grass_mask);
	METALLIC = 0.0;
	SPECULAR = mix(mix(0.18, 0.38, wet_mask), 0.12, grass_mask);
}
