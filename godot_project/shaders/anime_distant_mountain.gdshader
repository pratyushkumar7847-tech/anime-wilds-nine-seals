shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_opaque, cull_back;

// v40 Wuthering Waves Jinzhou Distant Mountains: Soft misty layered blue-grey silhouettes
uniform vec3 base_blue : source_color = vec3(0.49, 0.61, 0.70);
uniform vec3 shadow_blue : source_color = vec3(0.39, 0.50, 0.60);
uniform vec3 sky_mist : source_color = vec3(0.75, 0.85, 0.93);
uniform float height_ref : hint_range(20.0, 160.0) = 88.0;
uniform float mist_strength : hint_range(0.0, 1.0) = 0.86;

varying vec3 v_world_pos;
varying vec3 v_world_normal;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_normal = normalize(MODEL_NORMAL_MATRIX * NORMAL);
}

void fragment() {
	vec3 wn = normalize(v_world_normal);
	vec3 sun_dir = normalize(vec3(0.413, 0.766, 0.492));
	float facet = clamp(dot(wn, sun_dir) * 0.5 + 0.5, 0.0, 1.0);
	float h_norm = clamp(v_world_pos.y / height_ref, 0.0, 1.0);
	float dist = length(v_world_pos.xz);

	vec3 ridge_col = mix(shadow_blue, base_blue, smoothstep(0.15, 0.85, facet));
	float low_mist = exp(-pow(clamp(v_world_pos.y / 24.0, 0.0, 1.5), 1.6));
	float dist_mist = smoothstep(140.0, 480.0, dist) * 0.62;
	float crest_mist = smoothstep(0.50, 1.0, h_norm) * 0.22;
	float mist = clamp((low_mist * 0.82 + dist_mist + crest_mist) * mist_strength, 0.0, 0.94);

	ALBEDO = mix(ridge_col, sky_mist, mist);
}
