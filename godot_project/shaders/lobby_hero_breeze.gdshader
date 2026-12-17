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

uniform float wind_strength : hint_range(0.0, 0.03) = 0.0085;
uniform float wind_speed : hint_range(0.1, 4.0) = 1.55;
uniform float cel_softness : hint_range(0.05, 1.0) = 0.52;
uniform vec3 rim_tint : source_color = vec3(0.737, 0.878, 1.0);
uniform float rim_strength : hint_range(0.0, 1.0) = 0.26;

void vertex() {
	// Hero height is ~1.98m (feet Y=0.0, crown Y=1.98).
	// Keep boots/feet (Y < 0.26), core torso, and head/face completely anchored so joints never tear.
	float y = VERTEX.y;
	float x_abs = abs(VERTEX.x);

	// 1. Hanging kimono sleeves (wide laterally in mid-torso/waist band, works at any 360 rotation)
	float radial_arm = length(VERTEX.xz);
	float sleeve_mask = smoothstep(0.18, 0.28, radial_arm)
		* smoothstep(1.26, 1.00, y)
		* smoothstep(0.42, 0.64, y);

	// 2. Long back hair tips & back coat/ribbon tails (trailing behind torso/legs)
	float back_mask = smoothstep(0.06, 0.16, radial_arm) * step(0.02, -VERTEX.z);
	float hair_tip_mask = back_mask
		* smoothstep(1.36, 1.15, y)
		* smoothstep(0.76, 0.94, y);
	float ribbon_tail_mask = back_mask
		* smoothstep(0.74, 0.48, y)
		* smoothstep(0.24, 0.40, y);

	// 3. Subtle skirt hem micro-flutter (stays anchored near waist)
	float skirt_hem_mask = smoothstep(0.78, 0.56, y)
		* smoothstep(0.46, 0.54, y)
		* smoothstep(0.08, 0.16, max(x_abs, radial_arm * 0.85));

	float flutter_weight = clamp(
		sleeve_mask * 0.95 + hair_tip_mask * 0.85 + ribbon_tail_mask * 1.0 + skirt_hem_mask * 0.40,
		0.0,
		1.0
	);

	// Smooth traveling sinusoidal wind wave (low amplitude, zero stretching)
	float t = TIME * wind_speed;
	float phase = y * 4.2 + VERTEX.x * 3.1 + VERTEX.z * 2.4;
	float sway_x = sin(t + phase) * 0.65 + sin(t * 1.7 + phase * 1.3) * 0.35;
	float sway_z = cos(t * 0.85 + phase * 0.9) * 0.55;

	VERTEX.x += sway_x * wind_strength * flutter_weight;
	VERTEX.z += sway_z * (wind_strength * 0.65) * flutter_weight;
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
	// Note: Godot multiplies DIFFUSE_LIGHT by ALBEDO after light(), so leave ALBEDO out here.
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
