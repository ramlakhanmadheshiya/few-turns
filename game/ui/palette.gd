class_name Palette
extends RefCounted
## Accent sets are independent of the user's Light or Dark appearance.

const CHAPTERS: Dictionary = {
	"ch1": {"name": "Path", "tagline": "Find the first turn",
		"accent": "#6A48EE", "tint": "#ECE6FF", "special": "#0E9A8A", "special2": "#D9478F"},
	"ch2": {"name": "Signs", "tagline": "Follow the fixed arrows",
		"accent": "#0E9A72", "tint": "#DBF6E9", "special": "#4A63E6", "special2": "#B24BB0"},
	"ch3": {"name": "Bank", "tagline": "Bounce around corners",
		"accent": "#2B74EE", "tint": "#DCEAFF", "special": "#0B9A88", "special2": "#C04FA6"},
	"ch4": {"name": "Gate", "tagline": "Find the switch",
		"accent": "#E86420", "tint": "#FFE8D6", "special": "#3B7FE0", "special2": "#0C9482"},
	"ch5": {"name": "Spin", "tagline": "Watch those arrows turn",
		"accent": "#E0408F", "tint": "#FFE1EF", "special": "#5B55E6", "special2": "#0C938A"},
	"ch6": {"name": "Shift", "tagline": "Take a portal shortcut",
		"accent": "#A044D6", "tint": "#F2E2FF", "special": "#0A93A6", "special2": "#E0558F"},
	"ch7": {"name": "Crumble", "tagline": "Cross before it crumbles",
		"accent": "#C77B00", "tint": "#FFF1CC", "special": "#3A7BD6", "special2": "#0C9482"},
	"ch8": {"name": "Count", "tagline": "Collect the dots in order",
		"accent": "#4656DC", "tint": "#E1E6FF", "special": "#C0468F", "special2": "#0C9482"},
	"ch9": {"name": "Pair", "tagline": "Bring both marbles home",
		"accent": "#0B97AE", "tint": "#D6F3F7", "special": "#7B4DDB", "special2": "#D6497F"},
}

const HOME_ID: String = "ch1"

## Saved IDs and cosmetic entitlements stay stable across visual updates.
const THEMES: Dictionary = {
	"midnight": {"name": "Blueberry", "accent": "#4E4AC3", "tint": "#E1E1FF", "special": "#0D8391", "special2": "#BA488C"},
	"paper": {"name": "Sugar Cloud", "accent": "#575CC9", "tint": "#EEEBFF", "special": "#148466", "special2": "#BF4583"},
	"sepia": {"name": "Mango Pop", "accent": "#A35300", "tint": "#FFE6B2", "special": "#237BBC", "special2": "#A84987"},
	"nord": {"name": "Blue Splash", "accent": "#125FC8", "tint": "#D3EDFF", "special": "#007F80", "special2": "#8C54CB"},
	"dracula": {"name": "Grape Soda", "accent": "#753AC6", "tint": "#EDDFFF", "special": "#00877B", "special2": "#B73A88"},
	"forest": {"name": "Kiwi", "accent": "#3F6F14", "tint": "#E4F5BB", "special": "#187BC1", "special2": "#B3487F"},
	"ocean": {"name": "Lagoon", "accent": "#087985", "tint": "#D1F7F5", "special": "#4D62C7", "special2": "#BF4B81"},
	"rose": {"name": "Bubblegum", "accent": "#B52F79", "tint": "#FFDAEF", "special": "#594DD2", "special2": "#007C83"},
	"mint": {"name": "Mint Chip", "accent": "#007860", "tint": "#D8FAE9", "special": "#3A61D1", "special2": "#AD4E9A"},
	"sunset": {"name": "Peach Fizz", "accent": "#B03F36", "tint": "#FFE0CE", "special": "#7750BB", "special2": "#007D74"},
	"mono": {"name": "Confetti", "accent": "#5146B8", "tint": "#E2E5FF", "special": "#137C71", "special2": "#A54680"},
}

static var theme_id: String = "chapters"
static var dark_mode: bool = false


static func get_palette(chapter_id: String) -> Dictionary:
	var base: Dictionary = CHAPTERS.get(chapter_id, CHAPTERS[HOME_ID])
	return themed(base, theme_id)


static func themed(base: Dictionary, id: String) -> Dictionary:
	var colours: Dictionary = THEMES.get(id, base)
	var accent: Color = Color(colours["accent"])
	var tint: Color = Color(colours["tint"])
	# The light look comes straight from the app icon: warm white paper fading to a
	# pastel, plum ink, white cards and one bright colour per chapter.
	var ink: Color = Color("#2E2550")
	var top: Color = Color("#FFFEF9")
	var bottom: Color = Color("#F6F1FF").lerp(tint, 0.62)
	var card: Color = Color("#FFFFFF")
	var target: Color = Color("#F2457F")
	var special: Color = Color(colours["special"])
	var special2: Color = Color(colours["special2"])
	var lip: Color = accent.darkened(0.26)
	var shadow: Color = Color(accent.darkened(0.55), 0.20)
	if dark_mode:
		ink = Color("#F6F2FF")
		top = Color("#1B1932")
		bottom = top.lerp(accent, 0.19)
		card = Color("#292644").lerp(accent, 0.12)
		accent = tint.lerp(Color(colours["accent"]), 0.22)
		lip = accent.darkened(0.34)
		shadow = Color("#000000", 0.34)
		target = Color("#FF91BF")
		special = special.lerp(Color("#C5FDED"), 0.60)
		special2 = special2.lerp(Color("#FFC9EB"), 0.60)
	return {
		"name": base["name"], "tagline": base["tagline"],
		"top": top, "bottom": bottom, "card": card, "ink": ink,
		"muted": Color(ink, 0.70), "faint": Color(ink, 0.08),
		"wall": accent, "accent": accent, "target": target, "special": special, "special2": special2,
		"orb": accent, "dark": dark_mode,
		# Depth: the darker edge under a raised button, pale fills and hairlines.
		"lip": lip, "soft": card.lerp(accent, 0.16 if dark_mode else 0.10),
		"line": card.lerp(accent, 0.30 if dark_mode else 0.22), "shadow": shadow,
		"on_accent": Color("#1B1932") if dark_mode else Color.WHITE,
		"gold": Color("#FFB61E"),
	}


## Theme ids in shop order, "chapters" first.
static func theme_ids() -> Array:
	return ["chapters"] + THEMES.keys()


static func theme_name(id: String) -> String:
	return "Chapter colours" if id == "chapters" else str(THEMES.get(id, {}).get("name", id))


## Play order, gentlest idea first. Ids stay put so saves keep working if it changes.
const ORDER: Array = ["ch1", "ch2", "ch3", "ch4", "ch5", "ch6", "ch7", "ch8", "ch9"]


static func ids() -> Array:
	return ORDER
