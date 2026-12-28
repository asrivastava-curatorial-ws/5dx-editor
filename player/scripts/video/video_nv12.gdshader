// 5Dx Player: a film's picture as FFmpeg hands it over: NV12, a texture of brightness (Y) and one of
// half its width and height with the two colour differences (Cb, Cr). Turned into RGB here.
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

#include "video_mapping.gdshaderinc"

uniform sampler2D tex_y : filter_linear, repeat_disable;
uniform sampler2D tex_uv : filter_linear, repeat_disable;
// the film's colour matrix (FfmpegBackend.colour_matrix): Kr and Kb of Rec. 601, 709 or 2020 ...
uniform vec2 luma_weights = vec2(0.2126, 0.0722);
// ... and whether its values use the whole range 0-255 (else 16-235, the usual)
uniform bool full_range = false;

void vertex() {
	local_dir = VERTEX;
}

void fragment() {
	bool inside;
	vec2 uv = picture_point(UV, local_dir, int(VIEW_INDEX), inside);
	float y = texture(tex_y, uv).r;
	vec2 c = texture(tex_uv, uv).rg;
	if (full_range) {
		c -= 128.0 / 255.0;
	} else {
		y = (y - 16.0 / 255.0) * (255.0 / 219.0);
		c = (c - 128.0 / 255.0) * (255.0 / 224.0);
	}
	float kr = luma_weights.x;
	float kb = luma_weights.y;
	float r = y + 2.0 * (1.0 - kr) * c.y;
	float b = y + 2.0 * (1.0 - kb) * c.x;
	float g = (y - kr * r - kb * b) / (1.0 - kr - kb);
	ALBEDO = inside ? film_colour(vec3(r, g, b), OUTPUT_IS_SRGB) : vec3(0.0);
}
