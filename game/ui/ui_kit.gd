class_name UIKit
extends RefCounted
## Shared typography, rounded buttons, and elevated panels.

const FONT_PATH: String = "res://assets/fonts/DM-Sans-Variable.ttf"
const ICON_DIR: String = "res://assets/icons/"

static var _fonts: Dictionary = {}
static var _icons: Dictionary = {}


static func font(weight: int = 400) -> Font:
	if _fonts.has(weight):
		return _fonts[weight]
	var base: FontFile = load(FONT_PATH) as FontFile
	var fv: FontVariation = FontVariation.new()
	fv.base_font = base
	var ts: TextServer = TextServerManager.get_primary_interface()
	fv.variation_opentype = {ts.name_to_tag("wght"): weight}
	_fonts[weight] = fv
	return fv


static func icon(name: String) -> Texture2D:
	if not _icons.has(name):
		_icons[name] = load(ICON_DIR + name + ".svg") as Texture2D
	return _icons[name]


static func label(text: String, size: int, color: Color, weight: int = 400, align: HorizontalAlignment = HORIZONTAL_ALIGNMENT_CENTER) -> Label:
	var l: Label = Label.new()
	l.text = text
	l.horizontal_alignment = align
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	l.add_theme_font_override("font", font(weight))
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


static func heading(text: String, size: int, color: Color, align: HorizontalAlignment = HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	return label(text, size, color, 850, align)


## The floating card used by every overlay (settings, shop, results...).
static func card_style(pal: Dictionary) -> StyleBoxFlat:
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = pal["card"]
	sb.set_corner_radius_all(34)
	sb.border_color = Color(pal["accent"], 0.16)
	sb.set_border_width_all(2)
	sb.corner_detail = 12
	sb.content_margin_left = 40
	sb.content_margin_right = 40
	sb.content_margin_top = 36
	sb.content_margin_bottom = 36
	sb.shadow_color = Color("#261B65", 0.22)
	sb.shadow_size = 24
	sb.shadow_offset = Vector2(0.0, 10.0)
	return sb


## Small uppercase caption with letter spacing, e.g. "MADE BY".
static func caption(text: String, pal: Dictionary, size: int = 18, align: HorizontalAlignment = HORIZONTAL_ALIGNMENT_LEFT) -> Label:
	var l: Label = label(text.to_upper(), size, pal["muted"], 600, align)
	var fv: FontVariation = (font(600) as FontVariation).duplicate()
	fv.spacing_glyph = 2
	l.add_theme_font_override("font", fv)
	return l


static func icon_rect(name: String, size: float, color: Color) -> TextureRect:
	var ic: TextureRect = TextureRect.new()
	ic.texture = icon(name)
	ic.custom_minimum_size = Vector2(size, size)
	ic.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	ic.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	ic.modulate = color
	ic.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return ic


static func _box(fill: Color, radius: int, border: Color = Color.TRANSPARENT, border_w: int = 0) -> StyleBoxFlat:
	var s: StyleBoxFlat = StyleBoxFlat.new()
	s.bg_color = fill
	s.set_corner_radius_all(mini(25, radius))
	s.corner_detail = 12
	s.anti_aliasing = true
	if border_w > 0:
		s.border_color = border
		s.set_border_width_all(border_w)
	s.content_margin_left = 28
	s.content_margin_right = 28
	s.content_margin_top = 10
	s.content_margin_bottom = 10
	return s


## A rounded "pill" button. style: "primary" (solid ink), "ghost" (outline) or "soft".
static func pill(text: String, pal: Dictionary, style: String = "primary", min_size: Vector2 = Vector2(280, 84), font_size: int = 30) -> Button:
	var b: Button = Button.new()
	b.text = text
	b.custom_minimum_size = min_size
	b.focus_mode = Control.FOCUS_ALL
	b.add_theme_font_override("font", font(600))
	b.add_theme_font_size_override("font_size", font_size)
	var ink: Color = pal["ink"]
	var bg: Color = pal["top"]
	var fill: Color
	var text_c: Color
	var border: Color = Color.TRANSPARENT
	var bw: int = 0
	match style:
		"primary", "accent":
			fill = pal["accent"]
			text_c = bg
		"soft":
			fill = Color(pal["bottom"], 0.76)
			border = Color(pal["accent"], 0.15)
			bw = 2
			text_c = ink
		"text":
			fill = Color(ink, 0.0)
			text_c = Color(ink, 0.6)
		_:
			fill = pal["card"]
			text_c = ink
			border = Color(pal["accent"], 0.28)
			bw = 3
	var radius: int = int(min_size.y * 0.5)
	b.add_theme_stylebox_override("normal", _box(fill, radius, border, bw))
	b.add_theme_stylebox_override("hover", _box(fill.lerp(bg, 0.08) if style in ["primary", "accent", "soft"] else Color(ink, 0.06), radius, border, bw))
	b.add_theme_stylebox_override("pressed", _box(fill.lerp(bg, 0.16) if style in ["primary", "accent", "soft"] else Color(ink, 0.11), radius, border, bw))
	var focus: StyleBoxFlat = _box(Color.TRANSPARENT, radius, Color(pal["accent"], 0.9), 3)
	focus.expand_margin_left = 6
	focus.expand_margin_right = 6
	focus.expand_margin_top = 6
	focus.expand_margin_bottom = 6
	b.add_theme_stylebox_override("focus", focus)
	b.add_theme_stylebox_override("disabled", _box(Color(ink, 0.06), radius))
	for key: String in ["font_color", "font_hover_color", "font_pressed_color", "font_focus_color", "font_hover_pressed_color"]:
		b.add_theme_color_override(key, text_c)
	b.add_theme_color_override("font_disabled_color", Color(ink, 0.35))
	add_press_feel(b)
	return b


## A labelled control for the home, appearance selector, and room actions.
static func action_button(text: String, symbol: String, pal: Dictionary, kind: String, height: int, font_size: int = 25) -> Button:
	var b: Button = pill(text, pal, "primary" if kind == "solid" else "ghost", Vector2(0, height), font_size)
	var accent: Color = pal["accent"]
	var ink: Color = pal["ink"]
	var surface: Color = pal["card"]
	var fill: Color = accent if kind == "solid" else surface
	if kind == "tinted":
		fill = surface.lerp(accent, 0.16 if pal["dark"] else 0.12)
	var edge: Color = accent if kind == "solid" else surface.lerp(accent, 0.35)
	var foreground: Color = Color("#19231F") if pal["dark"] else Color.WHITE
	if kind != "solid":
		foreground = ink
	b.icon = icon(symbol)
	b.alignment = HORIZONTAL_ALIGNMENT_CENTER
	b.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	b.add_theme_constant_override("icon_max_width", 29)
	b.add_theme_constant_override("h_separation", 10)
	for state: String in ["normal", "hover", "pressed", "hover_pressed", "focus", "disabled"]:
		var colour: Color = fill
		match state:
			"hover": colour = fill.lerp(ink, 0.07)
			"pressed", "hover_pressed": colour = fill.lerp(ink, 0.13)
			"focus": colour = Color.TRANSPARENT
			"disabled": colour = surface.lerp(accent, 0.12)
		var box: StyleBoxFlat = _box(colour, 20, accent if state == "focus" else edge, 3 if state == "focus" else 2)
		box.content_margin_left = 15
		box.content_margin_right = 15
		if state == "focus":
			box.set_expand_margin_all(4)
		b.add_theme_stylebox_override(state, box)
		var text_colour: Color = ink if state == "disabled" else foreground
		b.add_theme_color_override("font_color" if state == "normal" else "font_" + state + "_color", text_colour)
		b.add_theme_color_override("icon_" + state + "_color", text_colour)
	b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return b


## A round icon button with an optional soft backing circle.
static func icon_button(icon_name: String, pal: Dictionary, diameter: float = 72.0, backed: bool = true) -> Button:
	var b: Button = Button.new()
	b.icon = icon(icon_name)
	b.expand_icon = true
	b.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	b.vertical_icon_alignment = VERTICAL_ALIGNMENT_CENTER
	b.custom_minimum_size = Vector2(diameter, diameter)
	b.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	b.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	b.focus_mode = Control.FOCUS_ALL
	var ink: Color = pal["ink"]
	var fill: Color = Color(pal["bottom"], 0.62) if backed else Color.TRANSPARENT
	var r: int = int(diameter)
	var normal: StyleBoxFlat = _box(fill, r)
	var pad: float = diameter * 0.27
	for s: StyleBoxFlat in [normal]:
		s.content_margin_left = pad
		s.content_margin_right = pad
		s.content_margin_top = pad
		s.content_margin_bottom = pad
	var hover: StyleBoxFlat = normal.duplicate()
	hover.bg_color = fill.lerp(pal["accent"], 0.19) if backed else Color(pal["accent"], 0.15)
	var pressed: StyleBoxFlat = normal.duplicate()
	pressed.bg_color = fill.lerp(pal["accent"], 0.28) if backed else Color(pal["accent"], 0.26)
	var focus: StyleBoxFlat = normal.duplicate()
	focus.bg_color = Color.TRANSPARENT
	focus.border_color = Color(pal["accent"], 0.9)
	focus.set_border_width_all(3)
	b.add_theme_stylebox_override("normal", normal)
	b.add_theme_stylebox_override("hover", hover)
	b.add_theme_stylebox_override("pressed", pressed)
	b.add_theme_stylebox_override("focus", focus)
	b.add_theme_stylebox_override("disabled", normal)
	for key: String in ["icon_normal_color", "icon_hover_color", "icon_pressed_color", "icon_focus_color", "icon_hover_pressed_color"]:
		b.add_theme_color_override(key, ink)
	b.add_theme_color_override("icon_disabled_color", Color(ink, 0.3))
	b.add_theme_font_override("font", font(600))
	b.add_theme_font_size_override("font_size", 22)
	for key: String in ["font_color", "font_hover_color", "font_pressed_color", "font_focus_color"]:
		b.add_theme_color_override(key, ink)
	add_press_feel(b)
	return b


## Squash on press, springy release, and a soft tap sound.
static func add_press_feel(c: Control) -> void:
	c.resized.connect(func() -> void: c.pivot_offset = c.size * 0.5)
	if c is BaseButton:
		var b: BaseButton = c
		b.button_down.connect(func() -> void:
			var tw: Tween = b.create_tween()
			tw.tween_property(b, "scale", Vector2(0.93, 0.93), 0.07).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
			Haptics.tap(6)
		)
		b.button_up.connect(func() -> void:
			var tw: Tween = b.create_tween()
			tw.tween_property(b, "scale", Vector2.ONE, 0.28).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		)
		b.pressed.connect(func() -> void: AudioManager.play_ui("ui_tap"))


## A labelled on/off row used by the settings sheet.
## `on_info` (optional) makes the label tappable, with a small info mark, to explain
## what the setting does.
static func toggle_row(text: String, value: bool, pal: Dictionary, on_change: Callable, on_info: Callable = Callable()) -> HBoxContainer:
	var row: HBoxContainer = HBoxContainer.new()
	row.custom_minimum_size = Vector2(0, 76)
	if on_info.is_valid():
		var info: Button = Button.new()
		info.name = "Info"
		info.flat = true
		info.text = text
		info.icon = icon("info")
		info.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		info.alignment = HORIZONTAL_ALIGNMENT_LEFT
		info.add_theme_constant_override("icon_max_width", 22)
		info.add_theme_constant_override("h_separation", 10)
		info.add_theme_font_override("font", font(500))
		info.add_theme_font_size_override("font_size", 28)
		for key: String in ["font_color", "font_hover_color", "font_pressed_color", "font_focus_color"]:
			info.add_theme_color_override(key, pal["ink"])
		for key: String in ["icon_normal_color", "icon_hover_color", "icon_pressed_color", "icon_focus_color"]:
			info.add_theme_color_override(key, Color(pal["ink"], 0.4))
		var empty: StyleBoxEmpty = StyleBoxEmpty.new()
		for key: String in ["normal", "hover", "pressed", "focus"]:
			info.add_theme_stylebox_override(key, empty)
		info.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		info.pressed.connect(on_info)
		row.add_child(info)
	else:
		var l: Label = label(text, 28, pal["ink"], 500, HORIZONTAL_ALIGNMENT_LEFT)
		l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(l)
	var sw: CheckButton = CheckButton.new()
	sw.button_pressed = value
	sw.focus_mode = Control.FOCUS_ALL
	sw.add_theme_icon_override("checked", _switch_texture(true, pal))
	sw.add_theme_icon_override("unchecked", _switch_texture(false, pal))
	sw.add_theme_icon_override("checked_disabled", _switch_texture(true, pal))
	sw.add_theme_icon_override("unchecked_disabled", _switch_texture(false, pal))
	var empty: StyleBoxEmpty = StyleBoxEmpty.new()
	for key: String in ["normal", "hover", "pressed", "hover_pressed", "focus"]:
		sw.add_theme_stylebox_override(key, empty)
	sw.toggled.connect(func(on: bool) -> void:
		AudioManager.play_ui("ui_toggle")
		Haptics.tap(8)
		on_change.call(on)
	)
	row.add_child(sw)
	return row


## A volume control with a full-width track and an exact value.
static func slider_row(text: String, symbol: String, value: float, pal: Dictionary, on_change: Callable) -> PanelContainer:
	var card: PanelContainer = PanelContainer.new()
	var surface: Color = (pal["card"] as Color).lerp(pal["accent"], 0.07)
	var border: Color = (pal["card"] as Color).lerp(pal["accent"], 0.24)
	card.add_theme_stylebox_override("panel", _box(surface, 20, border, 2))
	var body: VBoxContainer = VBoxContainer.new()
	body.add_theme_constant_override("separation", 8)
	card.add_child(body)
	var heading_row: HBoxContainer = HBoxContainer.new()
	heading_row.add_theme_constant_override("separation", 13)
	body.add_child(heading_row)
	heading_row.add_child(icon_rect(symbol, 30.0, pal["accent"]))
	var title: Label = label(text, 24, pal["ink"], 650, HORIZONTAL_ALIGNMENT_LEFT)
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	heading_row.add_child(title)
	var value_label: Label = label("%d%%" % roundi(value * 100), 22, pal["ink"], 650)
	heading_row.add_child(value_label)
	var slider: HSlider = HSlider.new()
	slider.name = "Volume"
	slider.tooltip_text = text
	slider.max_value = 1.0
	slider.step = 0.05
	slider.set_value_no_signal(value)
	slider.custom_minimum_size.y = 46
	slider.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	var track: StyleBoxFlat = _box(Color(pal["ink"], 0.20), 8)
	track.content_margin_top = 7
	track.content_margin_bottom = 7
	var fill: StyleBoxFlat = track.duplicate()
	fill.bg_color = pal["accent"]
	slider.add_theme_stylebox_override("slider", track)
	slider.add_theme_stylebox_override("grabber_area", fill)
	slider.add_theme_stylebox_override("grabber_area_highlight", fill)
	slider.add_theme_stylebox_override("focus", _box(Color.TRANSPARENT, 12, pal["accent"], 2))
	var knob: Texture2D = _knob_texture(pal, false)
	slider.add_theme_icon_override("grabber", knob)
	slider.add_theme_icon_override("grabber_highlight", _knob_texture(pal, true))
	slider.add_theme_icon_override("grabber_disabled", knob)
	slider.value_changed.connect(func(v: float) -> void:
		value_label.text = "%d%%" % roundi(v * 100)
		on_change.call(v)
	)
	slider.drag_ended.connect(func(changed: bool) -> void:
		if changed and symbol == "speaker":
			AudioManager.play_ui("ui_toggle")
	)
	body.add_child(slider)
	return card


static func _knob_texture(pal: Dictionary, focused: bool) -> Texture2D:
	var d: int = 32
	var img: Image = Image.create(d, d, false, Image.FORMAT_RGBA8)
	var center: Vector2 = Vector2(d, d) * 0.5
	var edge: Color = pal["accent"]
	var core: Color = edge.lerp(pal["card"], 0.75 if focused else 0.94)
	for y: int in d:
		for x: int in d:
			var dist: float = Vector2(x + 0.5, y + 0.5).distance_to(center)
			var outer: float = clampf(d * 0.5 - dist + 0.5, 0.0, 1.0)
			var inner: float = clampf(d * 0.5 - 4.0 - dist + 0.5, 0.0, 1.0)
			img.set_pixel(x, y, Color(edge, outer).blend(Color(core, inner)))
	return ImageTexture.create_from_image(img)


## Draws a minimal switch into an image so CheckButton can use it as an icon.
static func _switch_texture(on: bool, pal: Dictionary) -> Texture2D:
	var w: int = 92
	var h: int = 52
	var img: Image = Image.create(w, h, false, Image.FORMAT_RGBA8)
	var track: Color = pal["accent"] if on else Color(pal["ink"], 0.18)
	var knob: Color = Color.WHITE
	var r: float = h * 0.5
	for y: int in h:
		for x: int in w:
			var px: Vector2 = Vector2(x + 0.5, y + 0.5)
			var cx: float = clampf(px.x, r, w - r)
			var d: float = px.distance_to(Vector2(cx, r))
			var a: float = clampf(r - d + 0.5, 0.0, 1.0)
			var c: Color = Color(track, track.a * a)
			var kc: Vector2 = Vector2(w - r if on else r, r)
			var kd: float = px.distance_to(kc)
			var ka: float = clampf(r - 5.0 - kd + 0.5, 0.0, 1.0)
			c = c.blend(Color(knob, ka))
			img.set_pixel(x, y, c)
	return ImageTexture.create_from_image(img)
