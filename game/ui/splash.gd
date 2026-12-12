class_name Splash
extends Control
## A short, skippable transition from the app icon to the home screen.

const ICON: Texture2D = preload("res://assets/icon.svg")

var _age: float = 0.0
var _closing: bool = false
var _pal: Dictionary


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	_pal = Palette.get_palette("ch1")


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		_finish()


func _process(delta: float) -> void:
	_age += delta
	if _age > 1.2:
		_finish()
	queue_redraw()


func _finish() -> void:
	if _closing:
		return
	_closing = true
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	var fade: Tween = create_tween()
	fade.tween_property(self, "modulate:a", 0.0, 0.28)
	fade.tween_callback(queue_free)


func _draw() -> void:
	if _pal.is_empty():
		return
	draw_rect(Rect2(Vector2.ZERO, size), _pal["top"])
	var center: Vector2 = size * Vector2(0.5, 0.43)
	var width: float = minf(size.x * 0.42, size.y * 0.30)
	var pop: float = lerpf(1.0, 1.05, sin(clampf(_age / 0.6, 0.0, 1.0) * PI))
	draw_circle(center, width * 0.68, Color(_pal["accent"], 0.10), true, -1.0, true)
	var extent: Vector2 = Vector2.ONE * width * pop
	draw_texture_rect(ICON, Rect2(center - extent * 0.5, extent), false)
	var font: Font = UIKit.font(850)
	var font_size: int = int(clampf(size.x * 0.105, 42.0, 78.0))
	var text_width: float = font.get_string_size("Few Turns", HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x
	draw_string(font, Vector2(center.x - text_width * 0.5, center.y + width * 0.81), "Few Turns", HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, _pal["ink"])
