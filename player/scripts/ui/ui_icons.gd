class_name UiIcons
extends RefCounted
## Line icons (Lucide, ISC licence: THIRD_PARTY.md), drawn when they are needed, in the size and the
## colour asked for. The same set as in 5Dx Editor.

const DRAWINGS := {
	"arrow-left": "<path d='m12 19-7-7 7-7'/><path d='M19 12H5'/>",
	"circle-play": (
		"<path d='M9 9.003a1 1 0 0 1 1.517-.859l4.997 2.997a1 1 0 0 1 0 1.718l-4.997 2.997A1 1 0 0 1 9 14.996"
		+ "z'/><circle cx='12' cy='12' r='10'/>"
	),
	"clock": "<circle cx='12' cy='12' r='10'/><path d='M12 6v6l4 2'/>",
	"delete": (
		"<path d='M10 5a2 2 0 0 0-1.344.519l-6.328 5.74a1 1 0 0 0 0 1.481l6.328 5.741A2 2 0 0 0 10 19h10a2 2 "
		+ "0 0 0 2-2V7a2 2 0 0 0-2-2z'/><path d='m12 9 6 6'/><path d='m18 9-6 6'/>"
	),
	"download": "<path d='M12 15V3'/><path d='M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4'/><path d='m7 10 5 5 5-5'/>",
	"ellipsis": "<circle cx='12' cy='12' r='1'/><circle cx='19' cy='12' r='1'/><circle cx='5' cy='12' r='1'/>",
	"eye": (
		"<path d='M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 "
		+ "1-19.876 0'/><circle cx='12' cy='12' r='3'/>"
	),
	"fast-forward": (
		"<path d='M12 6a2 2 0 0 1 3.414-1.414l6 6a2 2 0 0 1 0 2.828l-6 6A2 2 0 0 1 12 18z'/>"
		+ "<path d='M2 6a2 2 0 0 1 3.414-1.414l6 6a2 2 0 0 1 0 2.828l-6 6A2 2 0 0 1 2 18z'/>"
	),
	"film": (
		"<rect width='18' height='18' x='3' y='3' rx='2'/><path d='M7 3v18'/><path d='M3 7.5h4'/>"
		+ "<path d='M3 12h18'/><path d='M3 16.5h4'/><path d='M17 3v18'/><path d='M17 7.5h4'/>"
		+ "<path d='M17 16.5h4'/>"
	),
	"folder-open": (
		"<path d='m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 "
		+ "1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2'/>"
	),
	"folder-plus": (
		"<path d='M12 10v6'/><path d='M9 13h6'/>"
		+ "<path d='M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 "
		+ "0 0 0-2 2v13a2 2 0 0 0 2 2Z'/>"
	),
	"info": "<circle cx='12' cy='12' r='10'/><path d='M12 16v-4'/><path d='M12 8h.01'/>",
	"link": (
		"<path d='m11 6 1.5-1.5a5 5 0 0 1 8.415 3.51A5 5 0 0 1 19.5 11.5L18 13'/>"
		+ "<path d='m13 18-1.5 1.5a5 5 0 0 1-8.415-3.51A5 5 0 0 1 4.5 12.5L6 11'/><path d='m9 15 6-6'/>"
	),
	"locate-fixed": (
		"<line x1='2' x2='5' y1='12' y2='12'/><line x1='19' x2='22' y1='12' y2='12'/>"
		+ "<line x1='12' x2='12' y1='2' y2='5'/><line x1='12' x2='12' y1='19' y2='22'/>"
		+ "<circle cx='12' cy='12' r='7'/><circle cx='12' cy='12' r='3'/>"
	),
	"maximize": (
		"<path d='M8 3H5a2 2 0 0 0-2 2v3'/><path d='M21 8V5a2 2 0 0 0-2-2h-3'/>"
		+ "<path d='M3 16v3a2 2 0 0 0 2 2h3'/><path d='M16 21h3a2 2 0 0 0 2-2v-3'/>"
	),
	"minimize": (
		"<path d='M8 3v3a2 2 0 0 1-2 2H3'/><path d='M21 8h-3a2 2 0 0 1-2-2V3'/>"
		+ "<path d='M3 16h3a2 2 0 0 1 2 2v3'/><path d='M16 21v-3a2 2 0 0 1 2-2h3'/>"
	),
	"minus": "<path d='M5 12h14'/>",
	"pause": "<rect x='14' y='3' width='5' height='18' rx='1'/><rect x='5' y='3' width='5' height='18' rx='1'/>",
	"play": "<path d='M5 5a2 2 0 0 1 3.008-1.728l11.997 6.998a2 2 0 0 1 .003 3.458l-12 7A2 2 0 0 1 5 19z'/>",
	"plus": "<path d='M5 12h14'/><path d='M12 5v14'/>",
	"proportions": (
		"<rect width='20' height='16' x='2' y='4' rx='2'/><path d='M12 9v11'/>"
		+ "<path d='M2 9h13a2 2 0 0 1 2 2v9'/>"
	),
	"radar": (
		"<path d='M19.07 4.93A10 10 0 0 0 6.99 3.34'/><path d='M4 6h.01'/>"
		+ "<path d='M2.29 9.62a10 10 0 1 0 19.02-1.27'/><path d='M16.24 7.76a6 6 0 1 0-8.01 8.91'/>"
		+ "<path d='M12 18h.01'/><path d='M17.99 11.66a6 6 0 0 1-2.22 5.01'/><circle cx='12' cy='12' r='2'/>"
		+ "<path d='m13.41 10.59 5.66-5.66'/>"
	),
	"rectangle-goggles": (
		"<path d='M20 6a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-4a2 2 0 0 1-1.6-.8l-1.6-2.13a1 1 0 0 0-1.6 0L9.6 17.2A"
		+ "2 2 0 0 1 8 18H4a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2z'/>"
	),
	"refresh-cw": (
		"<path d='M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8'/><path d='M21 3v5h-5'/>"
		+ "<path d='M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16'/><path d='M8 16H3v5'/>"
	),
	"repeat": (
		"<path d='m17 2 4 4-4 4'/><path d='M3 11v-1a4 4 0 0 1 4-4h14'/><path d='m7 22-4-4 4-4'/>"
		+ "<path d='M21 13v1a4 4 0 0 1-4 4H3'/>"
	),
	"rewind": (
		"<path d='M12 6a2 2 0 0 0-3.414-1.414l-6 6a2 2 0 0 0 0 2.828l6 6A2 2 0 0 0 12 18z'/>"
		+ "<path d='M22 6a2 2 0 0 0-3.414-1.414l-6 6a2 2 0 0 0 0 2.828l6 6A2 2 0 0 0 22 18z'/>"
	),
	"rotate-ccw": "<path d='M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8'/><path d='M3 3v5h5'/>",
	"search": "<path d='m21 21-4.34-4.34'/><circle cx='11' cy='11' r='8'/>",
	"settings": (
		"<path d='M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033"
		+ " 2.34 2.34 0 0 0 0 3.831 2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.65"
		+ "9 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6."
		+ "35 6.051a2.34 2.34 0 0 0 3.319-1.915'/><circle cx='12' cy='12' r='3'/>"
	),
	"skip-back": (
		"<path d='M17.971 4.285A2 2 0 0 1 21 6v12a2 2 0 0 1-3.029 1.715l-9.997-5.998a2 2 0 0 1-.003-3.432z'/>"
		+ "<path d='M3 20V4'/>"
	),
	"theater": (
		"<path d='M2 10s3-3 3-8'/><path d='M22 10s-3-3-3-8'/><path d='M10 2c0 4.4-3.6 8-8 8'/>"
		+ "<path d='M14 2c0 4.4 3.6 8 8 8'/><path d='M2 10s2 2 2 5'/><path d='M22 10s-2 2-2 5'/>"
		+ "<path d='M8 15h8'/><path d='M2 22v-1a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v1'/>"
		+ "<path d='M14 22v-1a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v1'/>"
	),
	"trash-2": (
		"<path d='M10 11v6'/><path d='M14 11v6'/><path d='M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6'/>"
		+ "<path d='M3 6h18'/><path d='M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2'/>"
	),
	"unplug": (
		"<path d='m19 5 3-3'/><path d='m2 22 3-3'/>"
		+ "<path d='M6.3 20.3a2.4 2.4 0 0 0 3.4 0L12 18l-6-6-2.3 2.3a2.4 2.4 0 0 0 0 3.4Z'/>"
		+ "<path d='M7.5 13.5 10 11'/><path d='M10.5 16.5 13 14'/>"
		+ "<path d='m12 6 6 6 2.3-2.3a2.4 2.4 0 0 0 0-3.4l-2.6-2.6a2.4 2.4 0 0 0-3.4 0Z'/>"
	),
	"volume-1": (
		"<path d='M11 4.702a.705.705 0 0 0-1.203-.498L6.413 7.587A1.4 1.4 0 0 1 5.416 8H3a1 1 0 0 0-1 1v6a1 1"
		+ " 0 0 0 1 1h2.416a1.4 1.4 0 0 1 .997.413l3.383 3.384A.705.705 0 0 0 11 19.298z'/>"
		+ "<path d='M16 9a5 5 0 0 1 0 6'/>"
	),
	"volume-2": (
		"<path d='M11 4.702a.705.705 0 0 0-1.203-.498L6.413 7.587A1.4 1.4 0 0 1 5.416 8H3a1 1 0 0 0-1 1v6a1 1"
		+ " 0 0 0 1 1h2.416a1.4 1.4 0 0 1 .997.413l3.383 3.384A.705.705 0 0 0 11 19.298z'/>"
		+ "<path d='M16 9a5 5 0 0 1 0 6'/><path d='M19.364 18.364a9 9 0 0 0 0-12.728'/>"
	),
	"volume-x": (
		"<path d='M11 4.702a.7.7 0 0 0-1.203-.498L6.413 7.587A1.4 1.4 0 0 1 5.416 8H3a1 1 0 0 0-1 1v6a1 1 0 0"
		+ " 0 1 1h2.416a1.4 1.4 0 0 1 .997.413l3.383 3.384A.7.7 0 0 0 11 19.298z'/><path d='m16.5 14.5 5-5'/>"
		+ "<path d='m16.5 9.5 5 5'/>"
	),
	"x": "<path d='M18 6 6 18'/><path d='m6 6 12 12'/>",
}

static var _made := {}


## The icon as a texture of size x size pixels.
static func texture(name: String, size: int, colour: Color, stroke: float = 2.0) -> Texture2D:
	var key := "%s %d %s %.1f" % [name, size, colour.to_html(), stroke]
	if not _made.has(key):
		var svg := (
			"<svg xmlns='http://www.w3.org/2000/svg' width='24' height='24' viewBox='0 0 24 24' fill='none' stroke='#%s'"
			+ " stroke-opacity='%.2f' stroke-width='%.1f' stroke-linecap='round' stroke-linejoin='round'>%s</svg>"
		) % [colour.to_html(false), colour.a, stroke, str(DRAWINGS.get(name, ""))]
		var image := Image.new()
		if image.load_svg_from_string(svg, size / 24.0) != OK:
			return null
		_made[key] = ImageTexture.create_from_image(image)
	return _made[key]
