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
	return label(text, size, color, 800, align)


## The floating card used by every overlay (settings, shop, results...).
static func card_style(pal: Dictionary) -> StyleBoxFlat:
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.bg_color = pal["card"]
	sb.set_corner_radius_all(38)
	sb.border_color = pal["line"]
	sb.set_border_width_all(2)
	sb.border_width_bottom = 8
	sb.corner_detail = 14
	sb.content_margin_left = 38
	sb.content_margin_right = 38
	sb.content_margin_top = 34
	sb.content_margin_bottom = 40
	sb.shadow_color = pal["shadow"]
	sb.shadow_size = 30
	sb.shadow_offset = Vector2(0.0, 14.0)
	return sb


## A flat rounded panel: a white card with a hairline, or a pale tinted well.
static func panel_style(pal: Dictionary, kind: String = "card", radius: int = 26) -> StyleBoxFlat:
	var sb: StyleBoxFlat = StyleBoxFlat.new()
	sb.set_corner_radius_all(radius)
	sb.corner_detail = 12
	sb.anti_aliasing = true
	match kind:
		"well":
			sb.bg_color = pal["soft"]
		"raised":
			sb.bg_color = pal["card"]
			sb.border_color = pal["line"]
			sb.set_border_width_all(2)
			sb.border_width_bottom = 6
		_:
			sb.bg_color = pal["card"]
			sb.border_color = pal["line"]
			sb.set_border_width_all(2)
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
	s.set_corner_radius_all(mini(26, radius))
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


## A raised face: `edge` is the hairline round it (0 for none) and `lip` the
## thicker band under it that makes the button look pressable.
static func _raised(fill: Color, rim: Color, radius: int, lip: int, edge: int = 0) -> StyleBoxFlat:
	var s: StyleBoxFlat = _box(fill, radius)
	s.border_color = rim
	s.set_border_width_all(edge)
	s.border_width_bottom = lip
	s.content_margin_bottom = 10 + lip
	return s


## Gives a button its five looks. A pressed button sinks: the lip shrinks and the
## label moves down with the face.
static func _dress(b: Button, fill: Color, rim: Color, text_c: Color, radius: int, lip: int, edge: int, pal: Dictionary, pad: float = 28.0) -> void:
	var mix: Color = pal["ink"] if fill.get_luminance() > 0.6 else Color.WHITE
	var looks: Dictionary = {
		"normal": _raised(fill, rim, radius, lip, edge),
		"hover": _raised(fill.lerp(mix, 0.06), rim, radius, lip, edge),
		"pressed": _raised(fill.lerp(pal["ink"], 0.07), rim, radius, maxi(edge, 2) if lip > 0 else edge, edge),
		"disabled": _raised((pal["card"] as Color).lerp(pal["ink"], 0.07), (pal["card"] as Color).lerp(pal["ink"], 0.16), radius, lip, edge),
	}
	if lip > 0:
		var down: StyleBoxFlat = looks["pressed"]
		down.content_margin_top = 10 + lip - 2
		down.content_margin_bottom = 12
	looks["hover_pressed"] = looks["pressed"]
	for state: String in looks:
		var sb: StyleBoxFlat = looks[state]
		sb.content_margin_left = pad
		sb.content_margin_right = pad
		b.add_theme_stylebox_override(state, sb)
	var focus: StyleBoxFlat = _box(Color.TRANSPARENT, radius + 5, pal["accent"], 3)
	focus.set_expand_margin_all(6)
	b.add_theme_stylebox_override("focus", focus)
	for key: String in ["font_color", "font_hover_color", "font_pressed_color", "font_focus_color", "font_hover_pressed_color",
			"icon_normal_color", "icon_hover_color", "icon_pressed_color", "icon_focus_color", "icon_hover_pressed_color"]:
		b.add_theme_color_override(key, text_c)
	b.add_theme_color_override("font_disabled_color", Color(pal["ink"], 0.38))
	b.add_theme_color_override("icon_disabled_color", Color(pal["ink"], 0.38))
	b.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND


## A chunky rounded button. style: "primary" (the chapter colour), "ghost" (a white
## key), "soft" (a pale tinted key) or "text" (no face at all).
static func pill(text: String, pal: Dictionary, style: String = "primary", min_size: Vector2 = Vector2(280, 84), font_size: int = 30) -> Button:
	var b: Button = Button.new()
	b.text = text
	b.custom_minimum_size = min_size
	b.focus_mode = Control.FOCUS_ALL
	b.add_theme_font_override("font", font(700))
	b.add_theme_font_size_override("font_size", font_size)
	var radius: int = int(clampf(min_size.y * 0.34, 16.0, 26.0))
	var lip: int = 7 if min_size.y >= 80.0 else 5
	match style:
		"primary", "accent":
			_dress(b, pal["accent"], pal["lip"], pal["on_accent"], radius, lip, 0, pal)
		"soft":
			_dress(b, pal["soft"], pal["line"], pal["ink"], radius, lip - 1, 0, pal)
		"text":
			_dress(b, Color(pal["ink"], 0.0), Color.TRANSPARENT, Color(pal["ink"], 0.62), radius, 0, 0, pal)
			b.add_theme_stylebox_override("hover", _box(Color(pal["ink"], 0.05), radius))
			b.add_theme_stylebox_override("pressed", _box(Color(pal["ink"], 0.10), radius))
		_:
			_dress(b, pal["card"], pal["line"], pal["ink"], radius, lip - 1, 2, pal)
	add_press_feel(b)
	return b


## A labelled control with an icon, for the home, the room and the settings.
## kind: "solid", "tinted" or "outline". The icon sits right beside the label and
## the pair is centred together (a plain Button pins its icon to the left edge).
static func action_button(text: String, symbol: String, pal: Dictionary, kind: String, height: int, font_size: int = 25) -> Button:
	var b: Button = Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(0, height)
	b.focus_mode = Control.FOCUS_ALL
	b.add_theme_font_override("font", font(700))
	b.add_theme_font_size_override("font_size", font_size)
	b.alignment = HORIZONTAL_ALIGNMENT_CENTER
	var radius: int = int(clampf(height * 0.34, 16.0, 26.0))
	var lip: int = 7 if height >= 80 else 5
	var glyph: Color = pal["accent"]
	match kind:
		"solid":
			_dress(b, pal["accent"], pal["lip"], pal["on_accent"], radius, lip, 0, pal, 16.0)
			glyph = pal["on_accent"]
		"tinted":
			_dress(b, pal["soft"], pal["line"], pal["ink"], radius, lip - 1, 0, pal, 16.0)
		_:
			_dress(b, pal["card"], pal["line"], pal["ink"], radius, lip - 1, 2, pal, 16.0)
	var icon_px: float = clampf(font_size * 1.12, 24.0, 38.0)
	var gap: float = 10.0
	for state: String in ["normal", "hover", "pressed", "hover_pressed", "disabled"]:
		var sb: StyleBoxFlat = (b.get_theme_stylebox(state) as StyleBoxFlat).duplicate()
		sb.content_margin_left = 16.0 + icon_px + gap
		b.add_theme_stylebox_override(state, sb)
	var tex: Texture2D = icon(symbol)
	b.set_meta("symbol", symbol)
	var muted: Color = Color(pal["ink"], 0.38)
	b.draw.connect(func() -> void:
		var f: Font = b.get_theme_font("font")
		var text_w: float = f.get_string_size(b.text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x if not b.text.is_empty() else 0.0
		var sb: StyleBox = b.get_theme_stylebox("pressed" if b.get_draw_mode() in [BaseButton.DRAW_PRESSED, BaseButton.DRAW_HOVER_PRESSED] else "normal")
		var left: float = sb.get_margin(SIDE_LEFT)
		var top: float = sb.get_margin(SIDE_TOP)
		var bottom: float = sb.get_margin(SIDE_BOTTOM)
		var mid_x: float = (left + b.size.x - sb.get_margin(SIDE_RIGHT)) * 0.5
		var mid_y: float = (top + b.size.y - bottom) * 0.5
		var x: float = mid_x - text_w * 0.5 - gap - icon_px
		if b.text.is_empty():
			x = (b.size.x - icon_px) * 0.5
		b.draw_texture_rect(tex, Rect2(Vector2(x, mid_y - icon_px * 0.5), Vector2(icon_px, icon_px)), false, muted if b.disabled else glyph)
	)
	b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	add_press_feel(b)
	return b


## A square-ish icon key. `backed` gives it a white raised face; otherwise it is
## just the glyph with a soft touch highlight.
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
	b.add_theme_font_override("font", font(700))
	b.add_theme_font_size_override("font_size", 22)
	var radius: int = int(diameter * 0.32)
	var pad: float = diameter * 0.25
	if backed:
		_dress(b, pal["card"], pal["line"], pal["ink"], radius, 5, 2, pal, pad)
	else:
		_dress(b, Color(pal["ink"], 0.0), Color.TRANSPARENT, pal["ink"], radius, 0, 0, pal, pad)
		b.add_theme_stylebox_override("hover", _box(Color(pal["accent"], 0.12), radius))
		b.add_theme_stylebox_override("pressed", _box(Color(pal["accent"], 0.22), radius))
	for state: String in ["normal", "hover", "pressed", "hover_pressed", "disabled"]:
		var sb: StyleBoxFlat = b.get_theme_stylebox(state) as StyleBoxFlat
		sb.content_margin_top = pad - (2.0 if backed and state != "pressed" and state != "hover_pressed" else 0.0)
		sb.content_margin_bottom = pad + (3.0 if backed and state != "pressed" and state != "hover_pressed" else 0.0)
	add_press_feel(b)
	return b


## Squash on press, springy release, and a soft tap sound.
static func add_press_feel(c: Control) -> void:
	c.resized.connect(func() -> void: c.pivot_offset = c.size * 0.5)
	if c is BaseButton:
		var b: BaseButton = c
		b.button_down.connect(func() -> void:
			var tw: Tween = b.create_tween()
			tw.tween_property(b, "scale", Vector2(0.96, 0.96), 0.06).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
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
	var well: StyleBoxFlat = _box(pal["soft"], 22)
	well.content_margin_left = 22
	well.content_margin_right = 22
	well.content_margin_top = 14
	well.content_margin_bottom = 12
	card.add_theme_stylebox_override("panel", well)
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
