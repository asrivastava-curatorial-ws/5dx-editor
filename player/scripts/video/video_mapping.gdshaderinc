// 5Dx Player: which point of a film's picture a point of the screen shows, for all nine layouts
// (VIDEO_FORMATS.md). Shared by the shaders of the three kinds of picture: video_rgb (Godot's own
// decoder), video_nv12 (FFmpeg) and video_external (a headset's hardware decoder).
//   projection_mode 0 = flat screen (QuadMesh UV), 1 = 180 equirectangular, 2 = 360 equirectangular,
//                   3 = a 180/360 film as a fisheye (domemaster) picture on a screen quad (mode dome)
//   stereo_mode     0 = mono, 1 = side-by-side (left eye = left half), 2 = over-under (left eye = top half)
// The eye is selected per view with VIEW_INDEX (multiview stereo rendering in OpenXR).
// For 180/360 the direction is computed per fragment from the sphere's object-space position, so
// the mesh resolution does not matter and there is no seam or pole distortion.
// VideoFormat.dome_lookup() (formats.gd) computes the fisheye mapping the same way, for the tests.

uniform int projection_mode = 0;
uniform int stereo_mode = 0;
uniform bool swap_eyes = false;
uniform float brightness = 1.0;
// width and height of the film's picture in pixels: keeps the filter from mixing the two eyes' halves
uniform vec2 picture_size = vec2(4096.0, 2048.0);
// projection_mode 3 (mode dome): the film's own layout and the dome settings (AppConfig dome_*)
uniform int dome_source = 2;            // 1 = 180, 2 = 360 equirectangular
uniform float dome_fov = 3.14159265;    // radians across the fisheye circle (a hemisphere: PI)
uniform float dome_tilt = 0.0;          // radians: how far forward the dome's centre looks (0: straight up)
uniform float dome_yaw = 0.0;           // radians: turns the picture, positive to the left
uniform float screen_aspect = 1.0;      // width / height of the screen quad

varying vec3 local_dir;

// The direction a point of the fisheye picture shows. The circle is as high as the screen's shorter
// side; the dome's centre is the picture's centre, its front the bottom and its left the left (the
// domemaster convention). The same axes as the sphere: -Z ahead, +X right, +Y up.
vec3 dome_direction(vec2 uv, out bool inside) {
	vec2 p = (uv - 0.5) * 2.0;
	if (screen_aspect >= 1.0) {
		p.x *= screen_aspect;
	} else {
		p.y /= screen_aspect;
	}
	float r = length(p);
	inside = r <= 1.0;
	float theta = r * dome_fov * 0.5;
	float k = r > 0.000001 ? sin(theta) / r : 0.0;
	vec3 d = vec3(p.x * k, cos(theta), -p.y * k);
	float ct = cos(dome_tilt);
	float st = sin(dome_tilt);
	d = vec3(d.x, d.y * ct + d.z * st, -d.y * st + d.z * ct);
	float cy = cos(dome_yaw);
	float sy = sin(dome_yaw);
	return vec3(d.x * cy - d.z * sy, d.y, d.x * sy + d.z * cy);
}

// The point of the film's picture (0..1, y down) for this fragment; inside = false: nothing there.
vec2 picture_point(vec2 screen_uv, vec3 direction, int view, out bool inside) {
	vec2 uv = screen_uv;
	inside = true;
	int source = projection_mode;
	vec3 d = vec3(0.0, 0.0, -1.0);
	if (projection_mode == 3) {
		d = dome_direction(screen_uv, inside);
		source = dome_source;
	} else if (projection_mode != 0) {
		d = normalize(direction);
	}
	if (source != 0) {
		// longitude: 0 straight ahead (-Z), positive to the right (+X); latitude: positive up (+Y)
		float lon = atan(d.x, -d.z);
		float lat = asin(clamp(d.y, -1.0, 1.0));
		if (source == 2) {
			uv.x = 0.5 + lon / TAU;
		} else {
			uv.x = 0.5 + lon / PI;
			inside = inside && abs(lon) <= PI * 0.5;
		}
		uv.y = 0.5 - lat / PI;
	}
	int eye = swap_eyes ? 1 - view : view;
	vec2 half_pixel = 0.5 / max(picture_size, vec2(2.0));
	if (stereo_mode == 1) {
		half_pixel.x *= 2.0;
		uv = clamp(uv, half_pixel, 1.0 - half_pixel);
		uv.x = uv.x * 0.5 + (eye == 1 ? 0.5 : 0.0);
	} else if (stereo_mode == 2) {
		half_pixel.y *= 2.0;
		uv = clamp(uv, half_pixel, 1.0 - half_pixel);
		uv.y = uv.y * 0.5 + (eye == 1 ? 0.5 : 0.0);
	} else {
		uv = clamp(uv, half_pixel, 1.0 - half_pixel);
	}
	return uv;
}

// A film's colours are gamma-coded (sRGB, Rec. 709). The Compatibility renderer takes them as they are.
vec3 film_colour(vec3 coded, bool output_is_coded) {
	vec3 c = clamp(coded, 0.0, 1.0) * brightness;
	return output_is_coded ? c : mix(pow((c + 0.055) / 1.055, vec3(2.4)), c / 12.92, lessThan(c, vec3(0.04045)));
}
