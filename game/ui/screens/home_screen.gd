extends Screen
## Play, resume, or browse the chapter collection.

var _play: Button


func _ready() -> void:
	var col: VBoxContainer = VBoxContainer.new()
	col.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	col.add_theme_constant_override("separation", 18)
	add_child(col)

	var tools: HBoxContainer = HBoxContainer.new()
	tools.add_theme_constant_override("separation", 14)
	col.add_child(tools)
	var shop: Button = UIKit.action_button("Shop", "shopping-bag", pal, "outline", 72, 23)
	shop.name = "Shop"
	shop.size_flags_horizontal = Control.SIZE_FILL
	shop.pressed.connect(func() -> void: app.open_shop())
	tools.add_child(shop)
	var gap: Control = Control.new()
	gap.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	tools.add_child(gap)
	var stars: PanelContainer = PanelContainer.new()
	stars.name = "Stars"
	var chip: StyleBoxFlat = UIKit.panel_style(pal, "well", 22)
	chip.content_margin_left = 18
	chip.content_margin_right = 20
	stars.add_theme_stylebox_override("panel", chip)
	stars.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	stars.custom_minimum_size.y = 58
	var star_row: HBoxContainer = HBoxContainer.new()
	star_row.add_theme_constant_override("separation", 8)
	star_row.add_child(UIKit.icon_rect("star-filled", 26.0, pal["gold"]))
	star_row.add_child(UIKit.label(str(SaveSystem.total_stars()), 24, pal["ink"], 800))
	stars.add_child(star_row)
	tools.add_child(stars)
	var settings: Button = UIKit.icon_button("settings", pal, 72.0)
	settings.name = "SettingsButton"
	settings.tooltip_text = "Settings"
	settings.pressed.connect(func() -> void: app.open_settings(false))
	tools.add_child(settings)

	var title_block: VBoxContainer = VBoxContainer.new()
	title_block.add_theme_constant_override("separation", -4)
	col.add_child(title_block)
	var title: Label = _Wordmark.new()
	title.name = "Title"
	title.text = "Few Turns"
	title.pal = pal
	title.custom_minimum_size.y = 118
	title_block.add_child(title)
	var intro: Label = UIKit.label("Lay the arrows. Roll Pip home!", 28, pal["muted"], 600)
	title_block.add_child(intro)

	var art: PlaygroundArt = PlaygroundArt.new()
	art.name = "DemoCard"
	art.pal = pal
	art.custom_minimum_size.y = 208
	art.size_flags_vertical = Control.SIZE_EXPAND_FILL
	col.add_child(art)

	var target: Dictionary = Levels.continue_target()
	var chapter: Dictionary = Palette.get_palette(str(target["chapter"]))
	var actions: VBoxContainer = VBoxContainer.new()
	actions.add_theme_constant_override("separation", 18)
	col.add_child(actions)
	var fresh: bool = SaveSystem.total_stars() == 0
	_play = UIKit.action_button("Play" if fresh else "Continue", "play", pal, "solid", 112, 38)
	_play.name = "Play"
	_play.pressed.connect(func() -> void: app.open_game(str(target["chapter"]), int(target["index"])))
	actions.add_child(_play)
	var continue_label: Label = UIKit.label("%s  ·  Room %d" % [chapter["name"], int(target["index"]) + 1], 21, Color(pal["on_accent"], 0.86), 650)
	continue_label.name = "Continue"
	continue_label.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	continue_label.offset_top = -44
	continue_label.offset_bottom = -16
	_play.add_child(continue_label)
	_play.add_theme_constant_override("icon_max_width", 34)
	for state: String in ["normal", "hover", "disabled"]:
		(_play.get_theme_stylebox(state) as StyleBoxFlat).content_margin_bottom = 40
	(_play.get_theme_stylebox("pressed") as StyleBoxFlat).content_margin_bottom = 35
	var chapters: Button = UIKit.action_button("Chapters", "layout-grid", pal, "outline", 84, 27)
	chapters.name = "Chapters"
	chapters.pressed.connect(func() -> void: app.open_chapters())
	actions.add_child(chapters)
	var count: Label = UIKit.caption("%d rooms  ·  %d chapters" % [Levels.total_levels(), Levels.chapters.size()], pal, 15, HORIZONTAL_ALIGNMENT_CENTER)
	actions.add_child(count)
	_play.focus_neighbor_bottom = chapters.get_path()
	chapters.focus_neighbor_top = _play.get_path()


func focus_default() -> void:
	if _play != null:
		_play.grab_focus()


## "Few Turns" in the icon's colours: plum ink, with Turns in the route's violet.
class _Wordmark:
	extends Label
	var pal: Dictionary

	func _init() -> void:
		# The label keeps its text for screen readers and tests; the paint is ours.
		add_theme_color_override("font_color", Color.TRANSPARENT)
		mouse_filter = Control.MOUSE_FILTER_IGNORE

	func _draw() -> void:
		var f: Font = UIKit.font(850)
		var fs: int = int(clampf(size.x * 0.145, 60.0, 100.0))
		var a: String = "Few "
		var b: String = "Turns"
		var wa: float = f.get_string_size(a, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
		var wb: float = f.get_string_size(b, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x
		var x: float = (size.x - wa - wb) * 0.5
		var y: float = size.y * 0.5 + (f.get_ascent(fs) - f.get_descent(fs)) * 0.5
		draw_string(f, Vector2(x, y), a, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, pal["ink"])
		draw_string(f, Vector2(x + wa, y + 5.0), b, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, pal["lip"])
		draw_string(f, Vector2(x + wa, y), b, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, pal["accent"])
