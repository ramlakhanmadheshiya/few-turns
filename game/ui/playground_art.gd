class_name PlaygroundArt
extends Control
## A route through floating play tiles, shared by the home and store graphics.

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
	var wall: Color = pal["card"]
	var sky: Color = Color("#322864") if dark else Color("#E3F4DF")
	var tint: Color = Color("#6955B6") if dark else Color("#CAEBCD")
	var mint: Color = Color("#267A78") if dark else Color("#9FEBDA")
	var pink: Color = Color("#A34482") if dark else Color("#FFA9D5")
	var violet: Color = Color("#866AFF")
	_tile(Rect2(Vector2(0, 8), size - Vector2(0, 8)), 37.0, Color("#245A43", 0.18))
	_tile(Rect2(Vector2.ZERO, size - Vector2(0, 9)), 37.0, sky)
	var scale_factor: float = minf(size.x / 650.0, size.y / 450.0)
	var origin: Vector2 = (size - Vector2(650, 450) * scale_factor) * 0.5
	draw_set_transform(origin, 0.0, Vector2.ONE * scale_factor)

	draw_circle(Vector2(328, 216), 166.0, tint, true, -1.0, true)
	draw_circle(Vector2(328, 216), 133.0, sky.lerp(tint, 0.43), true, -1.0, true)
	draw_circle(Vector2(535, 76), 32, Color(pink, 0.7), true, -1.0, true)
	draw_circle(Vector2(94, 338), 30, Color(mint, 0.8), true, -1.0, true)
	draw_circle(Vector2(562, 356), 12, Color(violet, 0.45), true, -1.0, true)
	draw_circle(Vector2(141, 132), 8, violet, true, -1.0, true)

	var route: PackedVector2Array = [Vector2(114, 275), Vector2(232, 275), Vector2(232, 177), Vector2(404, 177), Vector2(404, 267), Vector2(524, 267)]
	draw_polyline(route, Color("#27614E", 0.20), 28.0, true)
	for i: int in range(1, route.size()):
		draw_dashed_line(route[i - 1], route[i], wall, 8.0, 11.0, true, true)
	_sticker(Vector2(155, 260), -0.21, Color("#54D7C0"), Color("#186E69"), 0)
	_sticker(Vector2(407, 173), 0.14, Color("#F77EBC"), Color("#9C3B81"), 1)
	_sticker(Vector2(522, 267), -0.12, Color("#9F86FF"), Color("#6346CA"), 2)
	_star(Vector2(125, 102), 23.0, Color("#FFCC53"))
	_star(Vector2(528, 142), 19.0, Color("#FFDA6D"))
	_star(Vector2(486, 344), 14.0, pink)
	_star(Vector2(200, 350), 15.0, violet)
	_star(Vector2(373, 73), 10.0, wall)
	var bounce: float = sin(_clock * 2.05) * 7.0
	draw_circle(Vector2(309, 315), 57.0 - bounce * 0.55, Color("#483178", 0.16), true, -1.0, true)
	OrbStyles.draw_orb(self, "classic", Vector2(308, 212 + bounce), 79.0, pal, _clock, false)
	draw_set_transform(Vector2.ZERO)


func _tile(rect: Rect2, radius: float, color: Color) -> void:
	var shape: StyleBoxFlat = StyleBoxFlat.new()
	shape.bg_color = color
	shape.set_corner_radius_all(int(radius))
	shape.corner_detail = 14
	draw_style_box(shape, rect)


func _sticker(center: Vector2, angle: float, fill: Color, shade: Color, symbol: int) -> void:
	var tile: Rect2 = Rect2(center - Vector2(42, 42), Vector2(84, 84))
	_tile(Rect2(tile.position + Vector2(0, 8), tile.size), 23.0, shade)
	_tile(tile, 23.0, fill)
	var shape: PackedVector2Array
	if symbol < 2:
		shape = [Vector2(-18, 0), Vector2(18, 0), Vector2(5, -13), Vector2(18, 0), Vector2(5, 13)]
		angle += PI * 0.5 if symbol == 1 else 0.0
	else:
		shape = [Vector2(-21, -2), Vector2(0, -21), Vector2(21, -2), Vector2(15, -2), Vector2(15, 18),
			Vector2(-15, 18), Vector2(-15, -2), Vector2(-21, -2)]
	for i: int in shape.size():
		shape[i] = center + shape[i].rotated(angle)
	draw_polyline(shape, Color("#FFFFFF"), 5.0, true)


func _star(center: Vector2, radius: float, color: Color) -> void:
	var star: PackedVector2Array
	for i: int in 8:
		star.append(center + Vector2.from_angle(PI * i / 4.0) * radius * (1.0 if i % 2 == 0 else 0.29))
	draw_colored_polygon(star, color)
