class_name FilmLayout
extends RefCounted
## How a film is probably meant to be shown: by what the file itself says, else by the words people put
## into file names ("Reef_360_TB.mp4", "Coaster 180 SBS"), else by the shape of its picture. A guess;
## the viewer can always choose (the player remembers it for that film).

const WORDS_360 := ["360", "360vr", "vr360", "360degree", "spherical", "equirectangular", "equirect", "mono360"]
const WORDS_180 := ["180", "180vr", "vr180", "180x180", "180degree", "hemispherical"]
const WORDS_SBS := ["sbs", "hsbs", "halfsbs", "fsbs", "fullsbs", "sidebyside", "3dh", "leftright"]
const WORDS_OU := ["overunder", "hou", "halfou", "fou", "fullou", "topbottom", "htb", "halftb", "3dv", "topdown"]
const WORDS_MONO := ["mono", "monoscopic", "2d"]
## Short ones that are also ordinary words: only when written in capitals, or beside 180, 360 or 3D.
const SHORT_SBS := ["lr"]
const SHORT_OU := ["tb", "ou"]
const JOINED := {
	"side by side": "sidebyside", "top bottom": "topbottom", "over under": "overunder", "left right": "leftright",
}


## {"projection", "stereo", "by": what the guess rests on, in words}
static func guess(info: Dictionary, file_name: String) -> Dictionary:
	var width := int(info.get("width", 0))
	var height := int(info.get("height", 0))
	var projection := str(info.get("projection", ""))
	var stereo := str(info.get("stereo", ""))
	var by := "the file says so" if not projection.is_empty() or not stereo.is_empty() else ""
	var named := by_name(file_name)
	if projection.is_empty() and not str(named["projection"]).is_empty():
		projection = named["projection"]
		by = "from its name" if by.is_empty() else by
	if stereo.is_empty() and not str(named["stereo"]).is_empty():
		stereo = named["stereo"]
		by = "from its name" if by.is_empty() else by
	var shaped := by_shape(width, height, projection, bool(named["three_d"]))
	if projection.is_empty():
		projection = "flat" if stereo in ["sbs", "ou"] and shaped["projection"] == "flat" else str(shaped["projection"])
	if stereo.is_empty():
		stereo = str(shaped["stereo"])
	if by.is_empty():
		by = "from the shape of its picture"
	return {"projection": projection, "stereo": stereo, "by": by}


## What a file name says ("" = nothing).
static func by_name(file_name: String) -> Dictionary:
	var out := {"projection": "", "stereo": "", "three_d": false}
	var text := file_name.get_file().get_basename()
	for mark in ["_", "-", ".", "(", ")", "[", "]", "+", ",", "~"]:
		text = text.replace(mark, " ")
	var lower := text.to_lower()
	for phrase: String in JOINED:
		lower = lower.replace(phrase, JOINED[phrase])
	var words := lower.replace("°", " ").split(" ", false)
	var capitals := text.split(" ", false)
	for word in words:
		if word in WORDS_360:
			out["projection"] = "360"
		elif word in WORDS_180:
			out["projection"] = "180"
		elif word in ["3d", "stereo", "stereoscopic"]:
			out["three_d"] = true
		elif word in WORDS_SBS:
			out["stereo"] = "sbs"
		elif word in WORDS_OU:
			out["stereo"] = "ou"
		elif word in WORDS_MONO and str(out["stereo"]).is_empty():
			out["stereo"] = "mono"
	if str(out["stereo"]).is_empty():
		var sure := bool(out["three_d"]) or not str(out["projection"]).is_empty()
		for word in words:
			if word in SHORT_SBS and (sure or word.to_upper() in capitals):
				out["stereo"] = "sbs"
			elif word in SHORT_OU and (sure or word.to_upper() in capitals):
				out["stereo"] = "ou"
	return out


## By width and height, for what is still open. The same rules as the Editor's, and a few more.
static func by_shape(width: int, height: int, projection: String, three_d: bool) -> Dictionary:
	var shape := float(width) / maxf(height, 1.0)
	match projection:
		"360":  # one full picture is twice as wide as high
			if absf(shape - 1.0) < 0.1:
				return {"projection": "360", "stereo": "ou"}
			return {"projection": "360", "stereo": "sbs" if absf(shape - 4.0) < 0.2 else "mono"}
		"180":  # one full picture is as wide as high
			if absf(shape - 2.0) < 0.15:
				return {"projection": "180", "stereo": "sbs"}
			return {"projection": "180", "stereo": "ou" if absf(shape - 0.5) < 0.05 else "mono"}
		"flat":
			if shape > 3.2:
				return {"projection": "flat", "stereo": "sbs"}
			if three_d:
				return {"projection": "flat", "stereo": "ou" if shape < 1.1 else "sbs"}
			return {"projection": "flat", "stereo": "mono"}
	if absf(shape - 2.0) < 0.05:
		return {"projection": "360", "stereo": "mono"}
	if absf(shape - 1.0) < 0.05:
		return {"projection": "360", "stereo": "ou"} if height >= 2160 else {"projection": "180", "stereo": "mono"}
	if absf(shape - 4.0) < 0.1:
		return {"projection": "360", "stereo": "sbs"}
	return by_shape(width, height, "flat", three_d)
