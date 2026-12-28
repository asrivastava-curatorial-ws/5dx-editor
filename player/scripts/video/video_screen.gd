class_name VideoScreen
extends Node3D
## What a film is shown on: a flat screen in front of the viewer (2D/3D), a sphere around the viewer
## (180/360) or, in mode dome, a fisheye picture that fills the window. The backends that hand their
## pictures to Godot share it; each gives it its own kind of texture. Its transform is the video rig's
## (motion compensation).

const SHADER_RGB := preload("res://scripts/video/video_rgb.gdshader")
const SHADER_NV12 := preload("res://scripts/video/video_nv12.gdshader")
const SHADER_EXTERNAL := preload("res://scripts/video/video_external.gdshader")

var cfg: AppConfig
var camera: Node3D
var material := ShaderMaterial.new()
var screen := MeshInstance3D.new()
var projection := "flat"
var stereo := "mono"
var swap_eyes := false
var picture := Vector2i(16, 9)  # the film's whole picture, as wide as it is meant to be shown
var _dome := false  # a 180/360 film shown as a fisheye picture (mode dome)
var _fitted := Vector2.ZERO  # the window size the flat or fisheye screen was fitted to
var _placed := Vector2.ZERO  # the width and distance the flat screen of a headset was made for


func setup(config: AppConfig, xr_camera: Node3D, shader: Shader) -> void:
	cfg = config
	camera = xr_camera
	name = "VideoScreen"
	material.shader = shader
	screen.name = "Screen"
	screen.material_override = material
	screen.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	screen.visible = false
	add_child(screen)


## The layout of a film from its asset (projection, stereo, the size of its picture).
func configure(asset: Dictionary, size: Vector2i) -> void:
	picture = size if size.x > 0 and size.y > 0 else Vector2i(1920, 1080)
	material.set_shader_parameter("picture_size", Vector2(picture))
	set_layout(
		str(asset.get("projection", "flat")), str(asset.get("stereo", "mono")), bool(asset.get("swap_eyes", cfg.swap_eyes))
	)


func set_layout(new_projection: String, new_stereo: String, swap: bool) -> void:
	projection = new_projection
	stereo = new_stereo
	swap_eyes = swap
	_dome = VideoFormat.dome_fisheye(cfg, projection)
	var layout_code: int = VideoFormat.PROJECTION_CODES.get(projection, 0)
	material.set_shader_parameter("projection_mode", VideoFormat.PROJECTION_DOME if _dome else layout_code)
	material.set_shader_parameter("dome_source", layout_code)
	material.set_shader_parameter("stereo_mode", VideoFormat.STEREO_CODES.get(stereo, 0))
	material.set_shader_parameter("swap_eyes", swap)
	screen.basis = Basis.IDENTITY
	_fitted = Vector2.ZERO
	_placed = Vector2.ZERO
	if projection != "flat" and not _dome:
		var sphere := SphereMesh.new()
		sphere.radius = cfg.sphere_radius_m
		sphere.height = cfg.sphere_radius_m * 2.0
		sphere.radial_segments = 64
		sphere.rings = 32
		screen.mesh = sphere
		screen.position = Vector3.ZERO
	refresh()


func set_shown(on: bool) -> void:
	screen.visible = on


func is_shown() -> bool:
	return screen.visible


## Every frame: a sphere stays centred on the eyes, a flat picture fits the window, or has the size
## and the distance chosen for the headset.
func refresh() -> void:
	if _dome:
		_fitted = VideoFormat.update_dome(cfg, camera, screen, material, _fitted)
	elif projection != "flat":
		if camera != null and camera.is_inside_tree() and screen.is_inside_tree():
			# the picture is at infinity: no parallax when the head moves
			screen.global_position = camera.global_position
	elif cfg.mode in ["flat", "dome"]:
		_fit_window()
	else:
		_place_screen()


## The width and the height of one eye's picture as it is shown (flat films).
func aspect() -> float:
	return VideoFormat.eye_aspect(stereo, picture.x, picture.y, cfg.flat_aspect)


## A flat film on a screen fills the window: fitted again when the window changes.
func _fit_window() -> void:
	var cam := camera as Camera3D
	if cam == null or not cam.is_inside_tree():
		return
	var view := cam.get_viewport().get_visible_rect().size
	if view == _fitted:
		return
	_fitted = view
	_quad(VideoFormat.screen_size(cfg, camera, aspect()))
	screen.position = Vector3(0.0, 0.0, -cfg.flat_screen_distance_m)


## In a headset it is a screen of the chosen width at the chosen distance.
func _place_screen() -> void:
	var wanted := Vector2(cfg.flat_screen_width_m, cfg.flat_screen_distance_m)
	if wanted == _placed:
		return
	_placed = wanted
	_quad(VideoFormat.screen_size(cfg, camera, aspect()))
	screen.position = Vector3(0.0, 0.0, -cfg.flat_screen_distance_m)


func _quad(size: Vector2) -> void:
	var quad := screen.mesh as QuadMesh
	if quad == null:
		quad = QuadMesh.new()
		screen.mesh = quad
	quad.size = size
