shader_type spatial;
render_mode unshaded, cull_front, depth_draw_opaque, blend_mix, shadows_disabled;

// Razor-thin inverted-hull anime outline for hero meshes (cull_front + outward extrusion).
uniform vec4 outline_color : source_color = vec4(0.141, 0.110, 0.157, 1.0); // #241C28
uniform float outline_width : hint_range(0.0015, 0.006) = 0.0030;
uniform float outline_width_scale : hint_range(0.0, 2.0) = 1.0;

void vertex() {
	VERTEX += NORMAL * outline_width * outline_width_scale;
}

void fragment() {
	ALBEDO = outline_color.rgb;
}
