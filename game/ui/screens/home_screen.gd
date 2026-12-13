extends Screen
## Play, resume, or browse the chapter collection.

var _play: Button


func _ready() -> void:
	var col: VBoxContainer = VBoxContainer.new()
	col.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	col.add_theme_constant_override("separation", 24)
	add_child(col)

	var tools: HBoxContainer = HBoxContainer.new()
	tools.add_theme_constant_override("separation", 18)
	col.add_child(tools)
	var shop: Button = UIKit.action_button("Shop", "shopping-bag", pal, "outline", 68, 22)
	shop.name = "Shop"
	shop.size_flags_horizontal = Control.SIZE_FILL
	shop.pressed.connect(func() -> void: app.open_shop())
	tools.add_child(shop)
	var count: Label = UIKit.caption("%d rooms · %d chapters" % [Levels.total_levels(), Levels.chapters.size()], pal, 16, HORIZONTAL_ALIGNMENT_CENTER)
	count.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	tools.add_child(count)
	var settings: Button = UIKit.action_button("Settings", "settings", pal, "outline", 68, 22)
	settings.name = "SettingsButton"
	settings.size_flags_horizontal = Control.SIZE_FILL
	settings.pressed.connect(func() -> void: app.open_settings(false))
	tools.add_child(settings)

	var title_block: VBoxContainer = VBoxContainer.new()
	title_block.add_theme_constant_override("separation", 2)
	col.add_child(title_block)
	var title: Label = UIKit.heading("Few Turns", 94, pal["ink"], HORIZONTAL_ALIGNMENT_CENTER)
	title.name = "Title"
	title_block.add_child(title)
	var intro: Label = UIKit.label("Place the arrows. Roll home!", 29, pal["muted"], 550)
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
	actions.add_theme_constant_override("separation", 20)
	col.add_child(actions)
	var next_room: VBoxContainer = VBoxContainer.new()
	next_room.add_theme_constant_override("separation", 9)
	actions.add_child(next_room)
	var continue_label: Label = UIKit.label("%s  ·  Room %02d" % [chapter["name"], int(target["index"]) + 1], 23, pal["muted"], 650)
	continue_label.name = "Continue"
	next_room.add_child(continue_label)
	_play = UIKit.action_button("Play" if SaveSystem.total_stars() == 0 else "Continue playing", "play", pal, "solid", 96, 32)
	_play.name = "Play"
	_play.pressed.connect(func() -> void: app.open_game(str(target["chapter"]), int(target["index"])))
	next_room.add_child(_play)
	var chapters: Button = UIKit.action_button("Browse chapters", "layout-grid", pal, "outline", 76)
	chapters.name = "Chapters"
	chapters.pressed.connect(func() -> void: app.open_chapters())
	actions.add_child(chapters)
	_play.focus_neighbor_bottom = chapters.get_path()
	chapters.focus_neighbor_top = _play.get_path()


func focus_default() -> void:
	if _play != null:
		_play.grab_focus()
