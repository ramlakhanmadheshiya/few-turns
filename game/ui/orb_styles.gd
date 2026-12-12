class_name OrbStyles
extends RefCounted
## Colourful, glossy marble finishes. The IDs are also used by existing saves.

const STYLES: Dictionary = {
	"classic": {"name": "Pip", "body": "#FFB938", "mark": "#FFF5BB"},
	"comet": {"name": "Blue Swirl", "body": "#4B70F8", "mark": "#BCEBFF"},
	"pearl": {"name": "Ice Pop", "body": "#B7EDFF", "mark": "#4D66CA"},
	"ember": {"name": "Cherry", "body": "#FA5D55", "mark": "#FFF0A8"},
	"neon": {"name": "Sorbet", "body": "#F552AE", "mark": "#FFE6F5"},
	"planet": {"name": "Mint Ripple", "body": "#32CBB3", "mark": "#D8FFED"},
	"eclipse": {"name": "Moonbeam", "body": "#8866EF", "mark": "#EAD7FF"},
}


static func ids() -> Array:
	return STYLES.keys()


static func display_name(id: String) -> String:
	return str(STYLES.get(id, STYLES["classic"])["name"])


static func is_free(id: String) -> bool:
	return id == "classic"


static func trail_length(id: String) -> int:
	return 24 if id in ["comet", "planet"] else 16


static func draw_orb(c: CanvasItem, id: String, p: Vector2, r: float, _pal: Dictionary, clock: float, flying: bool, twin: bool = false) -> void:
	if r <= 0.1:
		return
	var style: Dictionary = STYLES.get(id, STYLES["classic"])
	var body: Color = Color(style["body"])
	var mark: Color = Color(style["mark"])
	if twin:
		body = body.lerp(Color("#45BDF5"), 0.78)
		mark = mark.lerp(Color("#DBECD9"), 0.42)
	var edge: Color = body.darkened(0.49).lerp(Color("#33204E"), 0.32)
	var shadow: Vector2 = Vector2(0.08, 0.19) * r
	c.draw_circle(p + shadow, r * 0.98, Color("#35255D", 0.28 if flying else 0.20), true, -1.0, true)
	c.draw_circle(p, r, body.darkened(0.28), true, -1.0, true)
	for layer: int in range(15):
		var gradient: float = float(layer) / 14.0
		var center: Vector2 = p - Vector2(0.18, 0.25) * r * gradient
		c.draw_circle(center, r * lerpf(0.965, 0.56, gradient), body.lerp(mark, gradient * 0.57), true, -1.0, true)
	if id == "classic":
		var wink: float = smoothstep(0.93, 0.995, sin(clock * 1.5))
		for x: float in [-0.26, 0.28]:
			var eye: Vector2 = p + Vector2(x, -0.02) * r
			c.draw_line(eye + Vector2(0, -0.11) * r * (1.0 - wink), eye + Vector2(0, 0.11) * r * (1.0 - wink), edge, maxf(1.1, r * 0.11), true)
		c.draw_arc(p + Vector2(0.02, 0.17) * r, r * 0.16, 0.26, PI - 0.26, 14, edge, maxf(1.1, r * 0.085), true)
		c.draw_circle(p + Vector2(-0.47, 0.2) * r, r * 0.10, Color("#FF786F", 0.76), true, -1.0, true)
		c.draw_circle(p + Vector2(0.49, 0.19) * r, r * 0.10, Color("#FF786F", 0.76), true, -1.0, true)
	else:
		_draw_finish(c, id, p, r, mark, edge)
	c.draw_arc(p - Vector2(0.04, 0.08) * r, r * 0.69, 3.82, 4.77, 14, Color.WHITE, maxf(1.0, r * 0.08), true)
	c.draw_circle(p + Vector2(-0.46, -0.43) * r, r * 0.08, Color.WHITE, true, -1.0, true)


static func _draw_finish(c: CanvasItem, id: String, p: Vector2, r: float, mark: Color, edge: Color) -> void:
	match id:
		"comet", "planet":
			var tilt: float = -0.49 if id == "comet" else 0.47
			for stripe: int in 3:
				var line: PackedVector2Array
				for i: int in 19:
					var x: float = (float(i) / 18.0 - 0.5) * 1.47
					var y: float = (stripe - 1) * 0.25 + sin(x * 3.4) * 0.12
					line.append(p + Vector2(x, y).rotated(tilt) * r)
				c.draw_polyline(line, Color(mark, 0.79), r * (0.09 if stripe != 1 else 0.16), true)
		"pearl", "neon":
			var petals: int = 5 if id == "pearl" else 7
			for i: int in petals:
				var point: Vector2 = p + Vector2.from_angle(TAU * i / petals - PI * 0.5) * r * 0.32
				c.draw_circle(point, r * 0.17, mark, true, -1.0, true)
			c.draw_circle(p, r * 0.12, edge, true, -1.0, true)
		"ember":
			for i: int in 14:
				var point: Vector2 = p + Vector2.from_angle(2.4 * i) * sqrt(float(i) / 14.0) * r * 0.72
				c.draw_circle(point, r * (0.04 + 0.025 * (i % 3)), Color(mark, 0.85), true, -1.0, true)
		_:
			var point: Vector2 = p + Vector2(r * 0.1, r * 0.08)
			c.draw_circle(point, r * 0.45, mark, true, -1.0, true)
			c.draw_circle(point - Vector2(0.16, 0.10) * r, r * 0.33, edge, true, -1.0, true)


static func draw_trail(c: CanvasItem, id: String, tr: Array, _pal: Dictionary, _clock: float, orb_r: float) -> void:
	var mark: Color = Color(STYLES.get(id, STYLES["classic"])["body"])
	for k: int in range(1, tr.size(), 2):
		var progress: float = float(k) / float(tr.size())
		c.draw_circle(tr[k], orb_r * (0.08 + 0.32 * progress), Color(mark, progress * 0.48), true, -1.0, true)
