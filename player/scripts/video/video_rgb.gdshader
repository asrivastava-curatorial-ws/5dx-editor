// 5Dx Player: a film's picture as an RGB texture (Godot's own Ogg Theora decoder).
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

#include "video_mapping.gdshaderinc"

uniform sampler2D video_tex : filter_linear, repeat_disable;

void vertex() {
	local_dir = VERTEX;
}

void fragment() {
	bool inside;
	vec2 uv = picture_point(UV, local_dir, int(VIEW_INDEX), inside);
	vec3 coded = texture(video_tex, uv).rgb;
	ALBEDO = inside ? film_colour(coded, OUTPUT_IS_SRGB) : vec3(0.0);
}
