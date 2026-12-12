class_name Backdrop
extends Control
## Smooth chapter gradients with soft colour accents around the edge.

var _top: Color = Color("#FCFBFF"):
	set(value):
		_top = value
		queue_redraw()
var _bottom: Color = Color("#EBE5FF"):
	set(value):
		_bottom = value
		queue_redraw()
var _accent: Color = Color("#6351D8"):
	set(value):
		_accent = value
		queue_redraw()
var _tween: Tween


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	resized.connect(queue_redraw)


func set_palette(pal: Dictionary, animate: bool = true) -> void:
	if _tween != null:
		_tween.kill()
	if not animate:
		_top = pal["top"]
		_bottom = pal["bottom"]
		_accent = pal["accent"]
		return
	_tween = create_tween().set_parallel(true).set_trans(Tween.TRANS_SINE)
	_tween.tween_property(self, "_top", pal["top"], 0.4)
	_tween.tween_property(self, "_bottom", pal["bottom"], 0.4)
	_tween.tween_property(self, "_accent", pal["accent"], 0.4)


func _draw() -> void:
	var corners: PackedVector2Array = [Vector2.ZERO, Vector2(size.x, 0), size, Vector2(0, size.y)]
	draw_polygon(corners, PackedColorArray([_top, _top, _top.lerp(_bottom, 0.63), _bottom]))
	var wash: Color = Color(_accent, 0.045)
	draw_circle(Vector2(size.x * 0.97, size.y * 0.19), size.x * 0.34, wash, true, -1.0, true)
	draw_circle(Vector2(size.x * 0.05, size.y * 0.77), size.x * 0.40, wash, true, -1.0, true)
	for point: Vector2 in [Vector2(0.10, 0.26), Vector2(0.88, 0.44), Vector2(0.14, 0.94), Vector2(0.90, 0.90)]:
		draw_circle(point * size, 5.0, Color(_accent, 0.16), true, -1.0, true)
