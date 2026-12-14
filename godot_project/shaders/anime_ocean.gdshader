shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, specular_schlick_ggx;

uniform vec4 shallow_color : source_color = vec4(0.16, 0.72, 0.78, 0.86);
uniform vec4 deep_color : source_color = vec4(0.05, 0.34, 0.54, 0.94);
uniform vec4 foam_color : source_color = vec4(0.92, 0.98, 1.0, 1.0);
uniform float wave_speed : hint_range(0.05, 2.0) = 0.42;
uniform float wave_scale : hint_range(0.01, 0.5) = 0.08;
uniform float wave_height : hint_range(0.0, 0.4) = 0.09;

varying vec3 v_world_pos;

float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

float vnoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

void vertex() {
    vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
    float w1 = sin(wp.x * 0.28 + TIME * 1.45) * cos(wp.z * 0.24 + TIME * 1.15);
    float w2 = sin((wp.x + wp.z) * 0.55 - TIME * 1.9);
    VERTEX.y += (w1 * 0.65 + w2 * 0.35) * wave_height;
    v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
    vec2 uv1 = v_world_pos.xz * wave_scale + vec2(TIME * wave_speed * 0.25, TIME * wave_speed * 0.18);
    vec2 uv2 = v_world_pos.xz * (wave_scale * 1.65) - vec2(TIME * wave_speed * 0.21, -TIME * wave_speed * 0.14);

    float n1 = vnoise(uv1 * 2.2);
    float n2 = vnoise(uv2 * 2.6);
    float pattern = n1 * 0.55 + n2 * 0.45;

    // Subtle painterly wave crest & caustic lines
    float crest = smoothstep(0.68, 0.80, pattern);
    float sparkle = smoothstep(0.84, 0.92, n1 * n2 * 1.45);

    // Distance fade from bay shore toward open ocean
    float bay_dist = clamp(length(v_world_pos.xz - vec2(-8.0, 0.0)) / 95.0, 0.0, 1.0);
    vec3 water_col = mix(shallow_color.rgb, deep_color.rgb, bay_dist * 0.8 + pattern * 0.2);
    water_col = mix(water_col, foam_color.rgb, crest * 0.38);

    // Stylized normal perturbation for sunlit specular glints
    vec3 n_pert = normalize(vec3((n1 - 0.5) * 0.32, 1.0, (n2 - 0.5) * 0.32));
    NORMAL = normalize((VIEW_MATRIX * vec4(n_pert, 0.0)).xyz);

    ALBEDO = water_col;
    ROUGHNESS = mix(0.14, 0.05, crest);
    METALLIC = 0.08;
    EMISSION = foam_color.rgb * (sparkle * 0.35);
    ALPHA = mix(shallow_color.a, deep_color.a, bay_dist);
}
