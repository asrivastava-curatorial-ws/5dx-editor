class_name XRSetup
extends RefCounted
## OpenXR start-up for 5Dx Player: enables XR output on the main viewport, applies the
## display refresh rate and handles recentring. In the modes flat and dome, and where OpenXR is not
## running, the player uses a normal window with the same camera.
## A headset build starts OpenXR by itself; a PC build only when it is started with --xr-mode on
## (project.godot: xr/openxr/enabled.pc=false), which the PC VR start files do.

signal recentered

var xr_interface: XRInterface = null
var active := false
var session_running := false
var runtime := ""
var message := ""


func initialize(viewport: Viewport, cfg: AppConfig) -> bool:
	if cfg.no_xr:
		message = "XR off (mode %s)" % cfg.mode
		return false
	xr_interface = XRServer.find_interface("OpenXR")
	if xr_interface == null:
		message = "OpenXR interface not found in this build"
		return false
	# the interface always exists; it initialises only where OpenXR was started with the program
	if not xr_interface.is_initialized() and not xr_interface.initialize():
		if OS.get_name() == "Android":
			message = "OpenXR could not be initialised (no headset/runtime)"
		else:
			message = (
				"OpenXR is not running: use the PC VR start file (--xr-mode on), with the headset's"
				+ " OpenXR runtime running (SteamVR, Meta Quest Link ...)"
			)
		return false
	# XR runtimes pace the frames themselves; v-sync would halve the frame rate
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	viewport.use_xr = true
	active = true
	runtime = runtime_name()
	message = "OpenXR running (%s)" % runtime
	if xr_interface.has_signal("session_begun"):
		xr_interface.connect("session_begun", _on_session_begun.bind(cfg))
	if xr_interface.has_signal("session_stopping"):
		xr_interface.connect("session_stopping", _on_session_stopping)
	if xr_interface.has_signal("pose_recentered"):
		xr_interface.connect("pose_recentered", _on_pose_recentered)
	return true


## Name reported by the OpenXR runtime, e.g. "Oculus" on Meta Quest.
static func runtime_name() -> String:
	var xr := XRServer.find_interface("OpenXR")
	if xr == null or not xr.is_initialized():
		return ""
	var info: Dictionary = xr.get_system_info()
	return str(info.get("XRRuntimeName", ""))


func _on_session_begun(cfg: AppConfig) -> void:
	session_running = true
	if cfg.display_refresh_rate > 0.0 and "display_refresh_rate" in xr_interface:
		var rates: Array = xr_interface.call("get_available_display_refresh_rates")
		var best := 0.0
		for r in rates:
			if absf(float(r) - cfg.display_refresh_rate) < absf(best - cfg.display_refresh_rate):
				best = float(r)
		if best > 0.0:
			xr_interface.set("display_refresh_rate", best)
			message = "OpenXR running (%s, %.0f Hz)" % [runtime, best]


func _on_session_stopping() -> void:
	session_running = false


## The user held the system button to recentre: keep the picture in front of the seat.
func _on_pose_recentered() -> void:
	XRServer.center_on_hmd(XRServer.RESET_BUT_KEEP_TILT, true)
	recentered.emit()
