shader_type sky;

uniform vec3 zenith_col : source_color = vec3(0.022, 0.028, 0.068);
uniform vec3 mid_col : source_color = vec3(0.048, 0.062, 0.135);
uniform vec3 horizon_col : source_color = vec3(0.082, 0.090, 0.195);
uniform vec3 glow_violet : source_color = vec3(0.220, 0.165, 0.420);

float hash21(vec2 p) {
	p = fract(p * vec2(234.34, 435.345));
	p += dot(p, p + 34.23);
	return fract(p.x * p.y);
}

void sky() {
	vec3 dir = normalize(EYEDIR);
	float h = clamp(dir.y * 0.5 + 0.5, 0.0, 1.0);

	// Midnight-indigo radial cosmic gradient
	vec3 col = mix(horizon_col, mid_col, smoothstep(0.38, 0.66, h));
	col = mix(col, zenith_col, smoothstep(0.62, 0.96, h));

	// Soft distant radial cosmic nebula glow behind hero
	float center_glow = pow(max(0.0, dot(dir, normalize(vec3(0.05, 0.06, -1.0)))), 4.0);
	col += glow_violet * center_glow * 0.28;

	// Lightweight twinkling star specks in upper/mid hemisphere
	vec2 star_uv = vec2(atan(dir.x, dir.z) * 24.0, dir.y * 42.0);
	vec2 cell = floor(star_uv);
	vec2 f = fract(star_uv) - 0.5;
	float rnd = hash21(cell);
	if (rnd > 0.91) {
		float d = length(f - (vec2(fract(rnd * 17.3), fract(rnd * 31.7)) - 0.5) * 0.55);
		float twinkle = 0.55 + 0.45 * sin(TIME * (1.4 + rnd * 2.5) + rnd * 40.0);
		float star = smoothstep(0.11, 0.01, d) * twinkle * smoothstep(-0.15, 0.35, dir.y);
		vec3 star_col = mix(vec3(0.78, 0.86, 1.0), vec3(0.92, 0.80, 1.0), fract(rnd * 9.1));
		col += star_col * star * 0.85;
	}

	COLOR = col;
}
