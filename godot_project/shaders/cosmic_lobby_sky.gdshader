shader_type sky;

uniform vec3 void_top_col : source_color = vec3(0.0157, 0.0314, 0.0784);      // #040814
uniform vec3 void_mid_col : source_color = vec3(0.0471, 0.0902, 0.1882);      // #0C1730
uniform vec3 upper_cloud_col : source_color = vec3(0.0745, 0.1373, 0.2706);   // soft dark-blue billowing cloud
uniform vec3 rift_dark_col : source_color = vec3(0.0098, 0.0176, 0.0471);     // deep cosmic rift
uniform vec3 mist_base_col : source_color = vec3(0.2902, 0.3843, 0.5412);     // #4A628A
uniform vec3 mist_mid_col : source_color = vec3(0.3922, 0.4941, 0.6588);      // mid slate-blue mist
uniform vec3 mist_glow_col : source_color = vec3(0.4941, 0.5961, 0.7608);     // #7E98C2
uniform vec3 cyan_streak_col : source_color = vec3(0.4600, 0.6500, 0.8600);   // controlled pale cyan-blue streak

float hash21(vec2 p) {
	p = fract(p * vec2(234.34, 435.345));
	p += dot(p, p + 34.23);
	return fract(p.x * p.y);
}

float value_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	float a = hash21(i);
	float b = hash21(i + vec2(1.0, 0.0));
	float c = hash21(i + vec2(0.0, 1.0));
	float d = hash21(i + vec2(1.0, 1.0));
	return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbm(vec2 p) {
	float v = 0.0;
	float amp = 0.5;
	mat2 rot = mat2(vec2(0.80, -0.60), vec2(0.60, 0.80));
	for (int i = 0; i < 5; i++) {
		v += amp * value_noise(p);
		p = rot * p * 2.03 + vec2(13.7, 7.3);
		amp *= 0.5;
	}
	return v;
}

float dust_mote_layer(vec2 uv, float scale, float density_thresh, float time_val, float speed) {
	vec2 gv = uv * scale;
	vec2 cell = floor(gv);
	vec2 f = fract(gv) - 0.5;
	float rnd = hash21(cell);
	if (rnd < density_thresh) {
		return 0.0;
	}
	vec2 jitter = (vec2(fract(rnd * 23.17), fract(rnd * 47.83)) - 0.5) * 0.72;
	float d = length(f - jitter);
	float twinkle = 0.45 + 0.55 * sin(time_val * (speed + fract(rnd * 9.3) * 1.4) + rnd * 62.83);
	// Sparse pinpoint dust mote falloff (sub-pixel tiny)
	return smoothstep(0.036, 0.003, d) * twinkle * (0.45 + 0.55 * fract(rnd * 13.7));
}

void sky() {
	vec3 dir = normalize(EYEDIR);
	float yaw = atan(dir.x, -dir.z);
	float elev = dir.y;

	// Map EYEDIR to normalized screen-aligned coordinates matching LobbyCamera (FOV 30 deg, 16:9)
	float sx = clamp(0.5 + yaw / 0.89, -0.25, 1.25);
	float sy = clamp(0.5 - elev / 0.517, -0.25, 1.25);
	vec2 sky_uv = vec2(sx * 1.778, sy);

	// 1. Upper 70%: Rich deep midnight-indigo cosmic sky (#040814 -> #0C1730)
	float upper_grad = smoothstep(0.04, 0.72, sy);
	vec3 col = mix(void_top_col, void_mid_col, upper_grad);

	// Soft dark-blue billowing cloud silhouettes across upper/mid sky (not flat pitch-black)
	float upper_billow = fbm(vec2(sx * 2.2 - TIME * 0.006, sy * 2.6 + TIME * 0.004));
	float upper_detail = fbm(vec2(sx * 4.4 + TIME * 0.005, sy * 4.8) + vec2(upper_billow * 0.6));
	float billow_mask = smoothstep(0.36, 0.78, upper_billow * 0.62 + upper_detail * 0.38) * smoothstep(0.04, 0.35, sy);
	col = mix(col, upper_cloud_col, billow_mask * 0.62);

	// Subtle diagonal darker cosmic rift across upper-right
	vec2 rift_p = vec2(sx - 0.76, sy - 0.24);
	float rift_rot_x = rift_p.x * 0.82 + rift_p.y * 0.57;
	float rift_rot_y = -rift_p.x * 0.57 + rift_p.y * 0.82;
	float rift_noise = fbm(vec2(sx * 3.4, sy * 3.4) + vec2(TIME * 0.004, -TIME * 0.003));
	float rift_band = exp(-pow(rift_rot_y * 6.5 + (rift_noise - 0.5) * 1.1, 2.0))
		* smoothstep(0.45, -0.10, abs(rift_rot_x));
	col = mix(col, rift_dark_col, clamp(rift_band * 0.70 * smoothstep(0.66, 0.14, sy), 0.0, 0.75));

	// 2. Lower 30%: Controlled luminous misty slate-blue cloud bank (#4A628A -> #7E98C2)
	//    Kept lower and less washed-out white so bottom-right text and hero thighs read cleanly
	vec2 cloud_uv1 = vec2(sx * 2.8 - TIME * 0.012, sy * 3.4 + TIME * 0.009);
	vec2 cloud_uv2 = vec2(sx * 4.9 + TIME * 0.009, sy * 5.6 + TIME * 0.014);
	float n_a = fbm(cloud_uv1);
	float n_b = fbm(cloud_uv2 + vec2(n_a * 0.75, -n_a * 0.45));
	float cloud_shape = clamp(n_a * 0.58 + n_b * 0.42, 0.0, 1.0);

	float lower_rise = smoothstep(0.64, 1.00, sy + (cloud_shape - 0.5) * 0.14);
	float thigh_bloom = smoothstep(0.44, 0.0, abs(sx - 0.52)) * smoothstep(0.68, 1.02, sy);
	float corner_bloom = smoothstep(0.56, 0.98, sx) * smoothstep(0.72, 1.04, sy);
	float mist_density = clamp(lower_rise * (0.50 + 0.50 * cloud_shape) + thigh_bloom * 0.22 + corner_bloom * 0.14, 0.0, 0.92);

	vec3 mist_col = mix(mist_base_col, mist_mid_col, smoothstep(0.35, 0.80, cloud_shape + lower_rise * 0.20));
	float bright_core = smoothstep(0.56, 0.96, cloud_shape * 0.62 + smoothstep(0.78, 1.04, sy) * 0.48)
		* (0.42 + 0.48 * thigh_bloom);
	mist_col = mix(mist_col, mist_glow_col, clamp(bright_core, 0.0, 0.82));

	col = mix(col, mist_col, clamp(mist_density * 0.84, 0.0, 0.86));

	// 3. Soft pale cyan-blue nebula glow streak sweeping diagonally behind hero's left arm
	vec2 sp = vec2(sx - 0.75, sy - 0.60);
	float s_along = sp.x * 0.84 - sp.y * 0.54;
	float s_perp = sp.x * 0.54 + sp.y * 0.84;
	float streak_wisp = fbm(vec2(sx * 5.2 + TIME * 0.010, sy * 5.2 - TIME * 0.008));
	float streak_env = exp(-pow(s_perp * 9.5 + (streak_wisp - 0.5) * 0.9, 2.0))
		* exp(-pow(s_along * 4.4, 2.0));
	float streak_mask = clamp(streak_env * (0.50 + 0.60 * smoothstep(0.30, 0.80, streak_wisp)), 0.0, 1.0);
	col += cyan_streak_col * streak_mask * 0.24;

	// 4. Sparse, delicate, tiny pinpoint dust motes (predominantly upper/mid void, fading softly into lower clouds)
	float mote_vis = smoothstep(0.84, 0.25, sy) * (1.0 - mist_density * 0.65);
	float m1 = dust_mote_layer(sky_uv, 38.0, 0.982, TIME, 0.8);
	float m2 = dust_mote_layer(sky_uv + vec2(11.4, 5.7), 68.0, 0.987, TIME, 1.2);
	float m3 = dust_mote_layer(sky_uv + vec2(29.1, 17.3), 112.0, 0.991, TIME, 1.6);
	vec3 mote_tint = mix(vec3(0.74, 0.86, 1.0), vec3(0.92, 0.95, 1.0), hash21(floor(sky_uv * 68.0)));
	col += mote_tint * (m1 * 0.42 + m2 * 0.32 + m3 * 0.26) * mote_vis;

	// 5. Triangular-PDF per-pixel dithering (+-1.5/255) for zero color banding on mobile screens
	float r1 = hash21(SCREEN_UV * 1920.0 + vec2(0.13, 0.71));
	float r2 = hash21(SCREEN_UV * 1920.0 + vec2(5.47, 2.83));
	float dither = (r1 + r2 - 1.0) * (1.5 / 255.0);
	col = clamp(col + vec3(dither), vec3(0.0), vec3(1.0));

	COLOR = col;
}
