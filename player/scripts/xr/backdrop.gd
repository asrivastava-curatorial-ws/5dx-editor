class_name Backdrop
extends MeshInstance3D
## A quiet dark room around the pages in a headset: a horizon and a floor to stand on, instead of nothing.
## It goes when a film is shown.

const SHADER := """
shader_type spatial;
render_mode unshaded, cull_front, depth_draw_never, shadows_disabled, fog_disabled;
varying vec3 direction;

void vertex() {
	direction = VERTEX;
}

void fragment() {
	vec3 d = normalize(direction);
	vec3 above = mix(vec3(0.085, 0.105, 0.14), vec3(0.018, 0.022, 0.032), smoothstep(0.0, 0.55, d.y));
	vec3 colour = above;
	if (d.y < 0.0) {
		vec2 floor_point = d.xz / max(-d.y, 0.0001) * 1.5;
		vec2 cell = abs(fract(floor_point - 0.5) - 0.5) / max(fwidth(floor_point), vec2(0.0001));
		float line = 1.0 - min(min(cell.x, cell.y), 1.0);
		float near = exp(-length(floor_point) * 0.16);
		colour = mix(vec3(0.085, 0.105, 0.14), vec3(0.03, 0.037, 0.05), smoothstep(0.0, 0.35, -d.y));
		colour += vec3(0.05, 0.075, 0.095) * line * near;
	}
	ALBEDO = colour;
}
"""


func _init() -> void:
	name = "Backdrop"
	var sphere := SphereMesh.new()
	sphere.radius = 40.0
	sphere.height = 80.0
	mesh = sphere
	var shader := Shader.new()
	shader.code = SHADER
	var material := ShaderMaterial.new()
	material.shader = shader
	material_override = material
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	visible = false


func set_shown(on: bool, camera: Node3D) -> void:
	visible = on
	if on:
		global_position = camera.global_position
