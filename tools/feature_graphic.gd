extends Control
## The storefront artwork uses the same illustration as the game.

var _pal: Dictionary = Palette.themed(Palette.CHAPTERS["ch1"], "chapters")


func _ready() -> void:
	var art: PlaygroundArt = PlaygroundArt.new()
	art.pal = _pal
	art.animated = false
	art.position = Vector2(32, 37)
	art.size = Vector2(443, 423)
	add_child(art)


func _draw() -> void:
	var r: Rect2 = Rect2(Vector2.ZERO, size)
	var bottom: Color = _pal["bottom"]
	var top: Color = _pal["top"]
	draw_polygon(PackedVector2Array([r.position, Vector2(r.end.x, 0), r.end, Vector2(0, r.end.y)]),
		PackedColorArray([bottom, top, bottom, top]))
	draw_string(UIKit.font(850), Vector2(508, 240), "Few Turns", HORIZONTAL_ALIGNMENT_LEFT, -1, 86, _pal["ink"])
	draw_string(UIKit.font(650), Vector2(514, 303), "Place the arrows. Roll home!", HORIZONTAL_ALIGNMENT_LEFT, -1, 29, _pal["accent"])
