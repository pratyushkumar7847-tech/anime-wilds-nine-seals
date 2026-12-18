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
uniform float u_vy = 0.0;
uniform float u_speed_norm : hint_range(0.0, 1.6) = 0.0;
uniform float u_gust : hint_range(0.0, 2.0) = 0.45;
uniform float u_ripple_amp : hint_range(0.0, 0.08) = 0.036;
uniform float u_ponytail_drape : hint_range(0.0, 1.0) = 0.0;

void vertex() {
	// Hero height is ~1.98m (feet Y=0.0, crown Y=1.98; -Z = front, +Z = back).
	// Strictly anchor face/head, chest/torso, hands, and boots 100% rigid.
	float y = VERTEX.y;
	float x_abs = abs(VERTEX.x);
	float radial_xz = length(VERTEX.xz);

	// 1. Hanging kimono sleeve edges (trailing behind arms & lower cuffs; +Z is back)
	float sleeve_mask = smoothstep(0.18, 0.27, x_abs)
		* smoothstep(0.01, 0.11, VERTEX.z)
		* smoothstep(1.24, 0.94, y)
		* smoothstep(0.52, 0.74, y);

	// 2. Long back hair (smooth falloff from nape down to shoulder/mid-back tips; +Z is back)
	float back_mask = smoothstep(0.05, 0.16, VERTEX.z);
	float hair_tip_mask = back_mask
		* smoothstep(1.38, 1.06, y)
		* smoothstep(0.70, 0.94, y);

	// 3. Back coat-tails & ribbon tails (trailing behind legs, clear of boots)
	float ribbon_tail_mask = back_mask
		* smoothstep(0.84, 0.46, y)
		* smoothstep(0.26, 0.42, y);

	// 4. Outer pleated skirt hem (smoothly flows around legs without tearing)
	float skirt_hem_mask = smoothstep(0.80, 0.56, y)
		* smoothstep(0.50, 0.60, y)
		* smoothstep(0.10, 0.18, radial_xz);

	// Rigid protection masks: 100% rigid face/head crown, front chest (-Z), front hands (-Z), and boots
	float face_head_guard = 1.0 - smoothstep(1.36, 1.46, y);
	float chest_guard = 1.0 - (smoothstep(0.94, 1.06, y) * smoothstep(1.48, 1.36, y)
		* smoothstep(0.20, 0.08, x_abs) * smoothstep(0.06, -0.04, VERTEX.z));
	float hand_guard = 1.0 - (smoothstep(0.17, 0.26, x_abs) * smoothstep(0.03, -0.06, VERTEX.z)
		* smoothstep(1.06, 0.94, y) * smoothstep(0.66, 0.78, y));
	float boot_guard = smoothstep(0.26, 0.38, y)
		* mix(smoothstep(0.46, 0.56, y), 1.0, smoothstep(0.06, 0.14, VERTEX.z));

	float flow_weight = clamp(
		max(max(sleeve_mask * 0.95, hair_tip_mask * 1.0), max(ribbon_tail_mask * 1.0, skirt_hem_mask * 0.72))
		* face_head_guard * chest_guard * hand_guard * boot_guard,
		0.0,
		1.0
	);

	// Continuous, spatially smooth world-space wave (adjacent triangles move together smoothly, ZERO spikes)
	vec3 world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float speed_drive = clamp(u_speed_norm * 1.25 + abs(u_yaw_vel) * 0.16 + u_gust * 0.55, 0.20, 2.5);
	float t_flow = TIME * (2.2 + speed_drive * 2.4);

	// Low-frequency layered 3D traveling wave in world space
	float w1 = sin(t_flow - world_pos.y * 3.2 + world_pos.x * 2.1 - world_pos.z * 2.0);
	float w2 = cos(t_flow * 1.37 - world_pos.y * 4.6 + world_pos.z * 2.5 + world_pos.x * 1.8) * 0.45;
	float w_lat = sin(t_flow * 0.92 - world_pos.y * 2.8 + world_pos.z * 1.6);
	float wave = (w1 + w2) * 0.68;

	// Smooth 360-deg tangential spin whip + radial centrifugal outward flare (C-infinity smooth everywhere)
	vec3 radial_dir = radial_xz > 0.002 ? vec3(VERTEX.x, 0.0, VERTEX.z) / radial_xz : vec3(0.0, 0.0, 1.0);
	vec3 tang_dir = vec3(-radial_dir.z, 0.0, radial_dir.x);
	float spin_whip = clamp(-u_yaw_vel * 0.011, -0.075, 0.075);
	float cent_flare = clamp(abs(u_yaw_vel) * 0.0055, 0.0, 0.045);

	// Velocity sprint trail (pushes hair/sleeves/skirt smoothly behind velocity vector)
	vec3 trail_offset = clamp(-u_local_vel * 0.012, vec3(-0.075), vec3(0.075));
	trail_offset.y = clamp(-u_vy * 0.007, -0.045, 0.055);
	float fall_bloom = clamp(-u_vy * 0.006, 0.0, 0.045);

	// Layered 3D wind drift + silky traveling wave displacement (no raw NORMAL splitting across pleats)
	vec3 wind_offset = u_wind_dir * (u_ripple_amp * (0.45 + 0.85 * speed_drive) * wave);
	vec3 ripple_lat = vec3(w_lat * 0.35, abs(w1) * 0.14, wave * 0.25) * (u_ripple_amp * 0.55 * (0.4 + 0.6 * speed_drive));
	vec3 total_disp = (wind_offset + ripple_lat + trail_offset + tang_dir * spin_whip + radial_dir * (cent_flare + fall_bloom)) * flow_weight;

	// Natural downward-and-back gravity drape + soft breeze for high back ponytail (Ren / HeroSlot03)
	float ponytail_t = clamp((VERTEX.z - 0.16) / 0.40, 0.0, 1.0);
	float ponytail_mask = u_ponytail_drape
		* smoothstep(0.15, 0.23, VERTEX.z)
		* smoothstep(1.52, 1.65, y);
	vec3 ponytail_gravity = vec3(0.0, -0.28 * ponytail_t * ponytail_t - 0.06 * ponytail_t, -0.10 * ponytail_t * ponytail_t);
	vec3 ponytail_sway = (
		u_wind_dir * (0.010 * (0.45 + 0.70 * speed_drive) * wave)
		+ vec3(w_lat * 0.004, abs(w1) * 0.0015, wave * 0.003)
		+ trail_offset * 0.45
	) * ponytail_t;
	vec3 ponytail_disp = clamp((ponytail_gravity + ponytail_sway) * ponytail_mask, vec3(-0.14, -0.38, -0.16), vec3(0.14, 0.08, 0.12));

	VERTEX += clamp(total_disp, vec3(-0.085), vec3(0.085)) + ponytail_disp;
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
	// Lightweight anime cel: crisp soft-stepped diffuse terminator + gentle wrap so faces stay clean.
	float ndotl = dot(NORMAL, LIGHT);
	float lit = smoothstep(-0.18, max(0.16, cel_softness), ndotl);
	float cel_band = mix(lit, smoothstep(0.16, 0.44, ndotl), 0.42);
	cel_band = mix(cel_band, lit, 0.38);
	float direct = max(ndotl, 0.0);
	float cel_diffuse = clamp(cel_band * 0.94 + direct * 0.10, 0.0, 1.0);

	DIFFUSE_LIGHT += (LIGHT_COLOR / PI) * cel_diffuse * ATTENUATION;

	// Delicate satin highlight + soft fresnel rim sheen on hair/kimono folds.
	vec3 h = normalize(LIGHT + VIEW);
	float ndoth = max(dot(NORMAL, h), 0.0);
	float spec_pow = mix(56.0, 12.0, ROUGHNESS);
	float spec = pow(ndoth, spec_pow) * (1.0 - ROUGHNESS * 0.72) * 0.12;
	float fresnel = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	float rim_soft = smoothstep(0.20, 0.95, lit) * 0.65 + 0.35;
	SPECULAR_LIGHT += ((LIGHT_COLOR / PI) * spec + rim_tint * fresnel * rim_strength * rim_soft * max(0.18, direct * 0.75 + 0.25)) * ATTENUATION;
}
