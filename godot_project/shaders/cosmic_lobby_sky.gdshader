shader_type sky;

uniform vec3 top_edge_col : source_color = vec3(0.0235, 0.0314, 0.0706);     // #060812
uniform vec3 mid_void_col : source_color = vec3(0.0510, 0.0667, 0.1412);     // deep obsidian-slate
uniform vec3 horizon_col : source_color = vec3(0.1098, 0.1412, 0.2392);      // #1C243D
uniform vec3 mist_deep_col : source_color = vec3(0.1647, 0.2078, 0.3451);    // #2A3558
uniform vec3 mist_wisp_col : source_color = vec3(0.3529, 0.4196, 0.5804);    // #5A6B94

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
	for (int i = 0; i < 4; i++) {
		v += amp * value_noise(p);
		p = rot * p * 2.04 + vec2(13.7, 7.3);
		amp *= 0.5;
	}
	return v;
}

float star_layer(vec2 uv, float scale, float density_thresh, float time_val, float speed) {
	vec2 gv = uv * scale;
	vec2 cell = floor(gv);
	vec2 f = fract(gv) - 0.5;
	float rnd = hash21(cell);
	if (rnd < density_thresh) {
		return 0.0;
	}
	vec2 jitter = (vec2(fract(rnd * 19.73), fract(rnd * 43.17)) - 0.5) * 0.68;
	float d = length(f - jitter);
	float twinkle = 0.55 + 0.45 * sin(time_val * (speed + fract(rnd * 7.1) * 1.6) + rnd * 62.83);
	// Pinpoint sub-pixel star falloff (no chunky white blobs)
	return smoothstep(0.055, 0.004, d) * twinkle;
}

void sky() {
	vec3 dir = normalize(EYEDIR);
	// Screen-aligned backdrop coordinates centered around forward view (-Z)
	float yaw = atan(dir.x, -dir.z);
	float elev = dir.y;
	vec2 sky_uv = vec2(yaw * 0.85, elev);

	// Smooth vertical + subtle radial cosmic gradient (#060812 top edges -> #1C243D horizon)
	float horizon_t = smoothstep(0.55, -0.18, elev);
	float edge_vignette = smoothstep(1.10, 0.05, abs(yaw));
	vec3 col = mix(top_edge_col, mid_void_col, smoothstep(0.62, 0.02, elev) * (0.45 + 0.55 * edge_vignette));
	col = mix(col, horizon_col, horizon_t * (0.55 + 0.45 * edge_vignette));

	// Layered animated FBM smoky mist/nebula wisps drifting slowly from bottom-center behind lower legs
	float mist_zone = smoothstep(0.28, -0.26, elev) * smoothstep(0.95, 0.0, abs(yaw - 0.04));
	vec2 mist_uv1 = vec2(yaw * 2.2 - TIME * 0.018, elev * 3.8 - TIME * 0.012);
	vec2 mist_uv2 = vec2(yaw * 3.6 + TIME * 0.013, elev * 5.2 - TIME * 0.020);
	float n1 = fbm(mist_uv1);
	float n2 = fbm(mist_uv2 + vec2(n1 * 0.65, -n1 * 0.35));
	float wisp = smoothstep(0.32, 0.78, n1 * 0.55 + n2 * 0.45) * mist_zone;
	float wisp_hi = smoothstep(0.52, 0.88, n2) * mist_zone * smoothstep(0.18, -0.22, elev);

	col = mix(col, mist_deep_col, clamp(wisp * 0.62, 0.0, 0.75));
	col += mist_wisp_col * wisp_hi * 0.42;

	// Delicate multi-scale pinpoint stars (mostly upper/mid void, fading gently into dense lower mist)
	float star_vis = smoothstep(-0.22, 0.12, elev);
	float s1 = star_layer(sky_uv, 46.0, 0.945, TIME, 1.1);
	float s2 = star_layer(sky_uv + vec2(17.3, 9.1), 82.0, 0.955, TIME, 1.5);
	float s3 = star_layer(sky_uv + vec2(41.2, 23.8), 130.0, 0.968, TIME, 1.9);
	vec3 star_tint = mix(vec3(0.76, 0.85, 1.0), vec3(0.93, 0.82, 1.0), hash21(floor(sky_uv * 82.0)));
	col += star_tint * (s1 * 0.55 + s2 * 0.40 + s3 * 0.32) * star_vis;

	// Triangular-PDF per-pixel dithering (+-1.5/255) to eliminate concentric color-banding rings
	float r1 = hash21(SCREEN_UV * 1920.0 + vec2(0.13, 0.71));
	float r2 = hash21(SCREEN_UV * 1920.0 + vec2(5.47, 2.83));
	float dither = (r1 + r2 - 1.0) * (1.5 / 255.0);
	col = max(col + vec3(dither), vec3(0.0));

	COLOR = col;
}
