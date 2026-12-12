extends Screen
## Play, resume, or browse the chapter collection.

var _play: Button


func _ready() -> void:
	var col: VBoxContainer = VBoxContainer.new()
	col.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	col.add_theme_constant_override("separation", 17)
	add_child(col)

	var tools: HBoxContainer = HBoxContainer.new()
	tools.add_theme_constant_override("separation", 12)
	tools.custom_minimum_size.y = 76
	col.add_child(tools)
	var count: Label = UIKit.caption("%d rooms / %d chapters" % [Levels.total_levels(), Levels.chapters.size()], pal, 17)
	count.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	tools.add_child(count)
	var shop: Button = UIKit.icon_button("shopping-bag", pal, 62.0)
	shop.name = "Shop"
	shop.tooltip_text = "Shop"
	shop.pressed.connect(func() -> void: app.open_shop())
	tools.add_child(shop)
	var settings: Button = UIKit.icon_button("settings", pal, 62.0)
	settings.name = "SettingsButton"
	settings.tooltip_text = "Settings"
	settings.pressed.connect(func() -> void: app.open_settings(false))
	tools.add_child(settings)

	var title: Label = UIKit.heading("Few Turns", 105, pal["ink"], HORIZONTAL_ALIGNMENT_CENTER)
	title.name = "Title"
	col.add_child(title)
	var intro: Label = UIKit.label("Place the arrows. Roll home!", 29, pal["ink"], 600)
	intro.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	col.add_child(intro)

	var art: PlaygroundArt = PlaygroundArt.new()
	art.name = "DemoCard"
	art.pal = pal
	art.custom_minimum_size.y = 276
	art.size_flags_vertical = Control.SIZE_EXPAND_FILL
	col.add_child(art)

	var target: Dictionary = Levels.continue_target()
	var chapter: Dictionary = Palette.get_palette(str(target["chapter"]))
	var continue_label: Label = UIKit.label("%s  ·  Room %02d" % [chapter["name"], int(target["index"]) + 1], 23, pal["muted"], 650)
	continue_label.name = "Continue"
	col.add_child(continue_label)

	_play = UIKit.pill("Play" if SaveSystem.total_stars() == 0 else "Continue playing", pal, "primary", Vector2(0, 88), 30)
	_play.name = "Play"
	_play.pressed.connect(func() -> void: app.open_game(str(target["chapter"]), int(target["index"])))
	col.add_child(_play)
	var chapters: Button = UIKit.pill("Browse chapters", pal, "ghost", Vector2(0, 68), 24)
	chapters.name = "Chapters"
	chapters.pressed.connect(func() -> void: app.open_chapters())
	col.add_child(chapters)
	_play.focus_neighbor_bottom = chapters.get_path()
	chapters.focus_neighbor_top = _play.get_path()


func focus_default() -> void:
	if _play != null:
		_play.grab_focus()
