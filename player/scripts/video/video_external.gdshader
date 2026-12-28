// 5Dx Player: a film's picture from a headset's hardware decoder. Android draws it into an "external"
// texture (samplerExternalOES) which is already RGB. Everywhere else the same shader reads an ordinary
// texture, which is how it is tried out without a headset.
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

#include "video_mapping.gdshaderinc"

uniform samplerExternalOES video_tex;
// where the picture is in the texture (TextureBackend.area_rows): the decoder's buffers can be a little
// larger than it, and hold a film that was filmed upright lying on its side
uniform vec3 picture_u = vec3(1.0, 0.0, 0.0);
uniform vec3 picture_v = vec3(0.0, 1.0, 0.0);

void vertex() {
	local_dir = VERTEX;
}

void fragment() {
	bool inside;
	vec2 uv = picture_point(UV, local_dir, int(VIEW_INDEX), inside);
	vec3 point = vec3(uv, 1.0);
	vec3 coded = texture(video_tex, vec2(dot(picture_u, point), dot(picture_v, point))).rgb;
	ALBEDO = inside ? film_colour(coded, OUTPUT_IS_SRGB) : vec3(0.0);
}
