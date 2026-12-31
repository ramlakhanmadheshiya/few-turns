class_name PlaygroundArt
extends Control
## The app icon come to life: Pip rolls along the violet route across a white,
## dotted tile and round the turn. Shared by the home screen and store graphics.

var pal: Dictionary
var animated: bool = true
var _clock: float = 0.0


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	set_process(animated)
	resized.connect(queue_redraw)


func _process(delta: float) -> void:
	_clock += delta
	queue_redraw()


func _draw() -> void:
	if pal.is_empty() or size.x < 1.0 or size.y < 1.0:
		return
	var dark: bool = pal["dark"]
	var card: Color = pal["card"]
	var accent: Color = Color("#8F78FF") if dark else Color("#7453F0")
	var deep: Color = Color("#5A3BD6")
	var pale: Color = card.lerp(accent, 0.22)
	# The tile, with a lip like every other raised surface.
	_tile(Rect2(Vector2(0, 10), size - Vector2(0, 10)), 44.0, pal["line"])
	_tile(Rect2(Vector2.ZERO, size - Vector2(0, 10)), 44.0, card)
	var k: float = minf(size.x / 650.0, (size.y - 10.0) / 430.0)
	var origin: Vector2 = (size - Vector2(0, 10) - Vector2(650, 430) * k) * 0.5
	draw_set_transform(origin, 0.0, Vector2.ONE * k)
	for gy: int in 4:
		for gx: int in 6:
			draw_circle(Vector2(75 + gx * 100, 65 + gy * 100), 8.0, card.lerp(accent, 0.13), true, -1.0, true)
	# The route: along the floor, up the turn, out through the arrowhead.
	var route: PackedVector2Array = _route()
	draw_polyline(_shift(route, Vector2(0, 9)), pale, 58.0, true)
	_caps(_shift(route, Vector2(0, 9)), pale, 29.0)
	draw_polyline(route, accent, 56.0, true)
	_caps(route, accent, 28.0)
	var head: PackedVector2Array = [Vector2(396, 150), Vector2(465, 78), Vector2(534, 150)]
	draw_polyline(_shift(head, Vector2(0, 9)), pale, 58.0, true)
	_caps(_shift(head, Vector2(0, 9)), pale, 29.0)
	draw_polyline(head, accent, 56.0, true)
	_caps(head, accent, 28.0)
	draw_polyline(_shift(route, Vector2(-7, -9)).slice(0, 12), Color(1, 1, 1, 0.16), 10.0, true)
	# Home waits at the end of the arrow; three dots mark the way.
	for p: Vector2 in [Vector2(250, 322), Vector2(340, 322)]:
		draw_circle(p, 9.0, Color(1, 1, 1, 0.75), true, -1.0, true)
	_star(Vector2(300, 118), 30.0, Color("#F2457F"))
	_star(Vector2(566, 300), 17.0, Color("#FFC53D"))
	_star(Vector2(96, 96), 15.0, Color("#35C9A8"))
	_star(Vector2(580, 60), 11.0, deep.lerp(card, 0.4))
	# Pip rolls the route, pauses at the tip, and starts again.
	var t: float = fmod(_clock, 5.2) / 5.2 if animated else 0.0
	var along: float = smoothstep(0.08, 0.72, t)
	var fade: float = 1.0 - smoothstep(0.82, 0.92, t) + smoothstep(0.97, 1.0, t)
	var at: Vector2 = _along(route, along) if animated else Vector2(170, 322)
	if along <= 0.0:
		at = route[0]
	var r: float = 86.0 * (0.55 + 0.45 * clampf(fade, 0.0, 1.0))
	var bob: float = sin(_clock * 2.4) * 4.0 * (1.0 - smoothstep(0.08, 0.2, t)) if animated else 0.0
	draw_set_transform(origin, 0.0, Vector2.ONE * k)
	draw_circle(at + Vector2(4, 74), 58.0 * r / 86.0, Color(deep, 0.16 * clampf(fade, 0.0, 1.0)), true, -1.0, true)
	if fade > 0.02:
		OrbStyles.draw_orb(self, "classic", at + Vector2(0, bob - 10), r, pal, _clock, along > 0.0 and along < 1.0)
	draw_set_transform(Vector2.ZERO)


func _route() -> PackedVector2Array:
	var pts: PackedVector2Array = [Vector2(170, 322)]
	for i: int in 13:
		var a: float = PI * 0.5 - (PI * 0.5) * float(i) / 12.0
		pts.append(Vector2(375, 232) + Vector2(cos(a), sin(a)) * 90.0)
	pts.append(Vector2(465, 84))
	return pts


func _along(pts: PackedVector2Array, f: float) -> Vector2:
	var total: float = 0.0
	for i: int in pts.size() - 1:
		total += pts[i].distance_to(pts[i + 1])
	var want: float = total * clampf(f, 0.0, 1.0)
	for i: int in pts.size() - 1:
		var seg: float = pts[i].distance_to(pts[i + 1])
		if want <= seg:
			return pts[i].lerp(pts[i + 1], want / maxf(seg, 0.001))
		want -= seg
	return pts[-1]


func _shift(pts: PackedVector2Array, by: Vector2) -> PackedVector2Array:
	var out: PackedVector2Array = []
	for p: Vector2 in pts:
		out.append(p + by)
	return out


func _caps(pts: PackedVector2Array, color: Color, radius: float) -> void:
	draw_circle(pts[0], radius, color, true, -1.0, true)
	draw_circle(pts[-1], radius, color, true, -1.0, true)


func _tile(rect: Rect2, radius: float, color: Color) -> void:
	var shape: StyleBoxFlat = StyleBoxFlat.new()
	shape.bg_color = color
	shape.set_corner_radius_all(int(radius))
	shape.corner_detail = 14
	draw_style_box(shape, rect)


func _star(center: Vector2, radius: float, color: Color) -> void:
	var star: PackedVector2Array = []
	var spin: float = sin(_clock * 1.3 + center.x) * 0.12
	for i: int in 16:
		var a: float = PI * float(i) / 8.0 + spin
		var rr: float = radius * (1.0 if i % 4 == 0 else (0.46 if i % 2 == 1 else 0.30))
		star.append(center + Vector2.from_angle(a) * rr)
	draw_colored_polygon(star, color)
