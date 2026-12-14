shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled;

uniform vec4 water_base : source_color = vec4(0.32, 0.78, 0.94, 0.90);
uniform vec4 foam_bright : source_color = vec4(0.92, 0.98, 1.0, 1.0);
uniform float scroll_speed : hint_range(0.2, 4.0) = 1.65;

float hash21(vec2 p) {
    p = fract(p * vec2(234.34, 567.21));
    p += dot(p, p + 34.42);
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

void fragment() {
    vec2 uv_fast = UV * vec2(4.0, 3.0) - vec2(0.0, TIME * scroll_speed);
    vec2 uv_slow = UV * vec2(7.0, 5.0) - vec2(0.0, TIME * scroll_speed * 0.68);
    float s1 = vnoise(uv_fast);
    float s2 = vnoise(uv_slow);
    float streak = smoothstep(0.45, 0.78, s1 * 0.65 + s2 * 0.45);
    float edge_foam = smoothstep(0.85, 1.0, UV.y) + smoothstep(0.15, 0.0, UV.y);

    vec3 col = mix(water_base.rgb, foam_bright.rgb, clamp(streak * 0.75 + edge_foam * 0.5, 0.0, 1.0));
    ALBEDO = col;
    EMISSION = col * 0.35;
    ROUGHNESS = 0.25;
    ALPHA = clamp(water_base.a + streak * 0.1, 0.0, 1.0);
}
