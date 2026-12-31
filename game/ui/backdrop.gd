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
	draw_polygon(corners, PackedColorArray([_top, _top.lerp(_bottom, 0.25), _bottom, _top.lerp(_bottom, 0.8)]))
	# Two big soft shapes, like the pastel wash behind the app icon.
	draw_circle(Vector2(size.x * 1.02, size.y * 0.12), size.x * 0.42, Color(_accent, 0.055), true, -1.0, true)
	draw_circle(Vector2(size.x * -0.06, size.y * 0.80), size.x * 0.46, Color(_accent, 0.05), true, -1.0, true)
	# The icon's dot grid, very faint, so every screen sits on the same floor.
	var step: float = 72.0
	var dot: Color = Color(_accent, 0.085)
	var y: float = step * 0.5
	while y < size.y:
		var x: float = fmod(size.x * 0.5, step)
		while x < size.x:
			draw_circle(Vector2(x, y), 3.5, dot, true, -1.0, true)
			x += step
		y += step
