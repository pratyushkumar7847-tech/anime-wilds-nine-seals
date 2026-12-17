shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;

uniform vec4 albedo_color : source_color = vec4(1.0, 1.0, 1.0, 1.0);
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D orm_tex : hint_default_white, filter_linear_mipmap, repeat_enable;

uniform bool has_albedo_tex = true;
uniform bool has_normal_tex = false;
uniform bool has_orm_tex = false;

uniform float normal_scale : hint_range(0.0, 2.0) = 1.0;
uniform float roughness_scale : hint_range(0.0, 2.0) = 0.92;
uniform float metallic_scale : hint_range(0.0, 2.0) = 1.0;

uniform float cel_softness : hint_range(0.05, 1.0) = 0.52;
uniform vec3 rim_tint : source_color = vec3(0.737, 0.878, 1.0);
uniform float rim_strength : hint_range(0.0, 1.0) = 0.26;

// Driven every frame by hero_cloth_physics.gd
uniform vec3 u_wind_dir = vec3(0.65, 0.12, 0.75);
uniform vec3 u_local_vel = vec3(0.0, 0.0, 0.0);
uniform float u_yaw_vel = 0.0;
uniform float u_speed_norm : hint_range(0.0, 1.6) = 0.0;
uniform float u_gust : hint_range(0.0, 2.0) = 0.35;
uniform float u_ripple_amp : hint_range(0.0, 0.03) = 0.011;

void vertex() {
	// Hero height is ~1.98m (feet Y=0.0, crown Y=1.98; -Z = front, +Z = back).
	// Strictly anchor face/head, chest/torso, hands, and boots so joints never tear.
	float y = VERTEX.y;
	float x_abs = abs(VERTEX.x);
	float radial_xz = length(VERTEX.xz);

	// 1. Hanging kimono sleeve edges (behind arm axis & lateral; +Z is back)
	float sleeve_mask = smoothstep(0.18, 0.26, x_abs)
		* smoothstep(0.02, 0.10, VERTEX.z)
		* smoothstep(1.22, 0.96, y)
		* smoothstep(0.54, 0.72, y);

	// 2. Long back hair tips (trailing behind torso/shoulders; +Z is back)
	float back_mask = smoothstep(0.07, 0.16, VERTEX.z);
	float hair_tip_mask = back_mask
		* smoothstep(1.38, 1.12, y)
		* smoothstep(0.76, 0.96, y);

	// 3. Back coat-tails & ribbon tips (trailing behind legs, clear of boots)
	float ribbon_tail_mask = back_mask
		* smoothstep(0.84, 0.50, y)
		* smoothstep(0.28, 0.42, y);

	// 4. Outer pleated skirt hem micro-flutter
	float skirt_hem_mask = smoothstep(0.80, 0.60, y)
		* smoothstep(0.56, 0.63, y)
		* smoothstep(0.11, 0.18, radial_xz);

	// Rigid protection masks: face/head crown, front chest (-Z), front hands (-Z), lower boots
	float face_head_guard = 1.0 - smoothstep(1.38, 1.50, y);
	float chest_guard = 1.0 - (smoothstep(0.95, 1.08, y) * smoothstep(1.48, 1.36, y)
		* smoothstep(0.18, 0.08, x_abs) * smoothstep(0.06, -0.03, VERTEX.z));
	float hand_guard = 1.0 - (smoothstep(0.22, 0.29, x_abs) * smoothstep(0.00, -0.07, VERTEX.z)
		* smoothstep(1.06, 0.95, y) * smoothstep(0.68, 0.80, y));
	float boot_guard = smoothstep(0.28, 0.40, y);

	float flutter_weight = clamp(
		(sleeve_mask * 0.95 + hair_tip_mask * 0.90 + ribbon_tail_mask * 1.0 + skirt_hem_mask * 0.55)
		* face_head_guard * chest_guard * hand_guard * boot_guard,
		0.0,
		1.0
	);

	// Velocity, spin, and gust-driven traveling micro-silk ripples
	float speed_drive = clamp(u_speed_norm * 1.15 + abs(u_yaw_vel) * 0.14 + u_gust * 0.45, 0.15, 2.2);
	float t_scroll = TIME * (2.5 + speed_drive * 3.6);
	float w1 = sin(t_scroll - y * 9.5 + VERTEX.x * 5.2 - VERTEX.z * 4.0);
	float w2 = sin(t_scroll * 1.58 - y * 15.0 - VERTEX.x * 7.0 + VERTEX.z * 6.0) * 0.48;
	float ripple = (w1 + w2) * 0.68;

	// Combined flow vector (wind + trailing inertia + tangential spin whip)
	vec3 trail_dir = u_wind_dir * (0.45 + 0.55 * u_gust) - u_local_vel * 0.14;
	trail_dir.x += clamp(u_yaw_vel * 0.18, -1.2, 1.2) * sign(VERTEX.z + 0.001);
	float tlen = length(trail_dir);
	vec3 flow_n = tlen > 0.001 ? trail_dir / tlen : vec3(0.0, 0.0, -1.0);

	float disp_mag = clamp(u_ripple_amp * (0.42 + 0.88 * speed_drive) * ripple * flutter_weight, -0.028, 0.028);
	VERTEX += (NORMAL * 0.68 + flow_n * 0.32) * disp_mag;
}

void fragment() {
	vec4 base = albedo_color;
	if (has_albedo_tex) {
		base *= texture(albedo_tex, UV);
	}
	ALBEDO = base.rgb;

	if (has_orm_tex) {
		vec4 orm = texture(orm_tex, UV);
		ROUGHNESS = clamp(orm.g * roughness_scale, 0.08, 1.0);
		METALLIC = clamp(orm.b * metallic_scale, 0.0, 1.0);
	} else {
		ROUGHNESS = 0.72;
		METALLIC = 0.05;
	}

	if (has_normal_tex) {
		NORMAL_MAP = texture(normal_tex, UV).rgb;
		NORMAL_MAP_DEPTH = normal_scale;
	}
}

void light() {
	// Crisp yet soft anime cel-friendly diffuse wrap (prevents harsh face clipping).
	float ndotl = dot(NORMAL, LIGHT);
	float soft_wrap = smoothstep(-0.22, cel_softness, ndotl);
	float direct = max(ndotl, 0.0);
	float cel_diffuse = mix(direct, soft_wrap * 0.90, 0.56);

	DIFFUSE_LIGHT += (LIGHT_COLOR / PI) * cel_diffuse * ATTENUATION;

	// Subtle controlled specular + delicate rim sheen on hair/kimono folds
	vec3 h = normalize(LIGHT + VIEW);
	float ndoth = max(dot(NORMAL, h), 0.0);
	float spec_pow = mix(48.0, 10.0, ROUGHNESS);
	float spec = pow(ndoth, spec_pow) * (1.0 - ROUGHNESS * 0.75) * 0.14;
	float fresnel = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.2);
	SPECULAR_LIGHT += ((LIGHT_COLOR / PI) * spec + rim_tint * fresnel * rim_strength * max(0.20, direct)) * ATTENUATION;
}
