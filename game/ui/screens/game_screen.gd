extends Screen
## One room: lay your arrows, press Roll, and the orb rolls once. A miss puts the
## orb back at the start (your arrows and the missed path stay) and counts a try;
## getting home shows the result card.
## Stars: ★★★ first try, ★★ within three tries (or first try with a hint), ★ after.

const TIPS: Dictionary = {
	"ch1_02": "Tap a cell for an arrow, tap again to turn it",
	"ch1_03": "You can also swipe on a cell to point its arrow",
	"ch1_04": "One run per try  ·  get home first try for ★★★",
	"ch1_05": "Home opens once every dot is taken",
}
## Shown the first time a chapter's room uses an idea from an earlier chapter.
const NEW_THINGS: Dictionary = {
	"signs": "Printed signs turn the orb too",
	"bends": "Bends bank the orb round the corner",
	"gates": "Roll over the switch to flip the gates",
	"spinners": "Spinners turn a quarter after every pass",
	"portals": "In one portal, out the other",
	"cracks": "Cracked floor holds only once",
	"ordered": "Numbered dots count only in order",
}
const TITLES: Array = ["", "Home at last", "Pip made it home", "A clean route"]
## The finish chime and stars sit well under the in-game sounds: they come right
## after the final pop and were the loudest moment in the game.
const WIN_DB: float = -5.0
const STAR_DB: float = -5.0

var chapter_id: String = "ch1"
var index: int = 0
var level: Dictionary = {}

var board: Board
var _hud: _Hud
var _hint_btn: Button
var _toast: Label
var _toast_tween: Tween
var _sheet: Control
var _done: bool = false
var _sheet_focus: Control
var _tries: int = 0
var _hinted: bool = false
var _win_arrows: Dictionary = {}
var _go_btn: Button
var _stars: int = 0
var _intro: Control


func music_track() -> String:
	return chapter_id


func in_game() -> bool:
	return true


func _ready() -> void:
	level = Levels.level(chapter_id, index)
	SaveSystem.set_last_played(chapter_id, index)
	var lid: String = str(level.get("id", ""))
	_tries = 0 if SaveSystem.is_cleared(lid) else SaveSystem.misses(lid)
	var col: VBoxContainer = VBoxContainer.new()
	col.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	col.add_theme_constant_override("separation", 14)
	add_child(col)
	var options: Button = UIKit.icon_button("settings", pal, 72.0)
	options.name = "SettingsButton"
	options.tooltip_text = "Settings"
	options.custom_minimum_size.x = 72
	options.pressed.connect(func() -> void: app.open_settings(true))
	col.add_child(make_header("%s · %02d" % [pal["name"], index + 1], _open_rooms, options, "Rooms"))

	# Keep the counters readable while an instruction or miss reason is shown.
	_hud = _Hud.new()
	_hud.name = "Hud"
	_hud.pal = pal
	_hud.custom_minimum_size.y = 96
	col.add_child(_hud)

	_toast = UIKit.label("", 24, pal["ink"], 600)
	_toast.name = "Toast"
	_toast.custom_minimum_size.y = 60
	_toast.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_toast.modulate.a = 0.0
	col.add_child(_toast)

	var stage: Control = Control.new()
	stage.size_flags_vertical = Control.SIZE_EXPAND_FILL
	col.add_child(stage)
	board = Board.new()
	board.name = "Board"
	board.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	stage.add_child(board)
	board.setup(level, pal)
	board.run_started.connect(_on_run_started)
	board.run_finished.connect(_on_run_finished)
	board.edit_started.connect(func() -> void: _hide_toast())
	board.arrows_changed.connect(func(_left: int) -> void: _refresh())
	board.out_of_arrows.connect(func() -> void:
		_show_toast("No arrows left  ·  tap one to turn it, or use Restart", 2.2)
	)

	var dock: HBoxContainer = HBoxContainer.new()
	dock.name = "RoomActions"
	dock.add_theme_constant_override("separation", 16)
	col.add_child(dock)
	_hint_btn = UIKit.action_button("Hint", "lightbulb", pal, "tinted", 92, 25)
	_hint_btn.name = "Hint"
	_hint_btn.pressed.connect(_hint)
	dock.add_child(_hint_btn)
	var restart: Button = UIKit.action_button("Restart", "rotate-ccw", pal, "outline", 92, 25)
	restart.name = "Restart"
	restart.pressed.connect(_restart)
	dock.add_child(restart)
	_go_btn = UIKit.action_button("Roll", "play", pal, "solid", 92, 30)
	_go_btn.name = "Go"
	_go_btn.size_flags_stretch_ratio = 1.5
	_go_btn.pressed.connect(_go)
	dock.add_child(_go_btn)

	_refresh()
	if lid == "ch1_01" and not SaveSystem.flag("tutorial_done"):
		var tut: Tutorial = Tutorial.new()
		tut.name = "Tutorial"
		tut.board = board
		tut.pal = pal
		tut.go_button = _go_btn
		stage.add_child(tut)
		return
	if bool(level.get("intro", false)) and not SaveSystem.flag("intro_" + chapter_id):
		_show_intro(stage)
		return
	var tip: String = str(TIPS.get(lid, ""))
	if tip.is_empty():
		tip = _new_thing_tip()
	if not tip.is_empty():
		_show_toast(tip, 4.0)


## Chapter opener: a card that explains the new idea with a live demo, then the
## room itself with the new element spotlit and the solving path shown once.
func _show_intro(stage: Control) -> void:
	var intro: ChapterIntro = ChapterIntro.new()
	intro.name = "ChapterIntro"
	intro.chapter_id = chapter_id
	intro.pal = pal
	intro.board = board
	intro.done.connect(func() -> void:
		SaveSystem.set_flag("intro_" + chapter_id)
		board.show_hint()
	)
	stage.add_child(intro)
	_intro = intro


## A tip the first time this chapter mixes in an older chapter's idea.
func _new_thing_tip() -> String:
	var seen: Dictionary = {}
	for i: int in index:
		for f: Variant in Levels.level(chapter_id, i).get("uses", []):
			seen[str(f)] = true
	for f: Variant in level.get("uses", []):
		var key: String = str(f)
		if not seen.has(key) and NEW_THINGS.has(key) and not SaveSystem.flag("tip_" + key):
			SaveSystem.set_flag("tip_" + key)
			return str(NEW_THINGS[key])
	return ""


func focus_default() -> void:
	if _sheet != null and is_instance_valid(_sheet) and _sheet_focus != null:
		_sheet_focus.grab_focus()
	else:
		board.grab_focus()


## Stars still on offer for the next run.
func stars_now() -> int:
	var attempt: int = _tries + 1
	return 3 if attempt == 1 and not _hinted else (2 if attempt <= 3 else 1)


func _refresh() -> void:
	_hud.set_state(_tries + 1, stars_now(), board.arrows_left(), board.turns())
	var hints: int = SaveSystem.hints_left()
	_hint_btn.text = "Hint" if SaveSystem.is_supporter() or hints == 0 else "Hint · %d" % hints
	_hint_btn.tooltip_text = "Hint (%d remaining today)" % hints if not SaveSystem.is_supporter() else "Hint"
	_hint_btn.disabled = board.playing or _done
	_go_btn.disabled = board.playing or _done
	_go_btn.text = "Rolling…" if board.playing else "Roll"


func _go() -> void:
	if _done or board.playing or (_sheet != null and is_instance_valid(_sheet)):
		return
	board.go()


func _on_run_started() -> void:
	_hide_toast()
	_refresh()


func _on_run_finished(cleared: bool) -> void:
	var lid: String = str(level["id"])
	if cleared:
		_done = true
		_refresh()
		_win_arrows = board.arrows.duplicate()
		var attempt: int = _tries + 1
		_stars = 3 if attempt == 1 and not _hinted else (2 if attempt <= 3 else 1)
		SaveSystem.record_level(lid, _stars, attempt)
		Events.level_completed.emit(lid, _stars)
		AudioManager.play("win", 1.0, WIN_DB)
		await get_tree().create_timer(0.55).timeout
		if is_inside_tree() and _done:
			_show_result(attempt)
		return
	# Missed: count the try, say why, and reset the room for the next one.
	_tries += 1
	if not SaveSystem.is_cleared(lid):
		SaveSystem.add_miss(lid)
	_refresh()
	AudioManager.play("fail", 1.0)
	Haptics.tap(20)
	var why: String = board.miss_reason()
	if _tries == 3 and not _hinted:
		why += "\nStuck? Try a hint"
		_pulse(_hint_btn)
	_show_toast(why, 3.0)
	await get_tree().create_timer(0.25).timeout
	if is_inside_tree() and not _done and not board.playing:
		board.retry()
		_refresh()


func _pulse(c: Control) -> void:
	var tw: Tween = c.create_tween().set_loops(3)
	tw.tween_property(c, "scale", Vector2(1.15, 1.15), 0.22).set_trans(Tween.TRANS_SINE)
	tw.tween_property(c, "scale", Vector2.ONE, 0.22).set_trans(Tween.TRANS_SINE)


## Clears the current layout without changing this room's scoring.
func _restart() -> void:
	_close_sheet()
	_done = false
	board.reset()
	_refresh()
	_show_toast("Arrows cleared", 1.4)


## Again starts a new playthrough after the room has already been cleared.
func _play_again() -> void:
	_tries = 0
	_hinted = false
	_restart()


func _hint() -> void:
	if _done or board.playing:
		return
	if SaveSystem.is_supporter() or SaveSystem.hints_left() > 0:
		if _show_hint_now():
			SaveSystem.spend_hint()
			_refresh()
		return
	# Out of free hints: ask first. If no ad can be shown, the hint is free.
	if AdManager.rewarded_ready():
		_ask_for_ad()
	else:
		if _show_hint_now():
			_show_toast("Here's a free hint", 2.5)


## Shows the solving path and an outline where each arrow goes; arrows that are
## not part of it are taken back.
func _show_hint_now() -> bool:
	board.retry()
	var sol: Dictionary = RouteSim.solution_arrows(level)
	for c: Variant in board.arrows.keys():
		if not sol.has(c) or int(sol[c]) != int(board.arrows[c]):
			board.remove_arrow(int(c))
	if board.show_hint():
		_hinted = true
		_refresh()
		_show_toast("Lay an arrow on each outline, then Roll", 3.0)
		return true
	return false


func _ask_for_ad() -> void:
	var sheet: VBoxContainer = _open_sheet()
	sheet.add_child(UIKit.label("Out of hints", 44, pal["ink"], 600))
	var note: Label = UIKit.label("Watch a short video to get 1 hint?\nFree hints refill to 3 at midnight.", 24, pal["muted"], 400)
	note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	sheet.add_child(note)
	var watch: Button = UIKit.pill("Watch a video", pal, "primary", Vector2(0, 88), 30)
	watch.name = "WatchAd"
	watch.pressed.connect(func() -> void:
		_close_sheet()
		AdManager.show_rewarded(func(ok: bool) -> void:
			if ok:
				AudioManager.play("unlock", 1.0)
				_show_hint_now()
			_refresh()
		)
	)
	sheet.add_child(watch)
	var shop: Button = UIKit.pill("Every hint free · Supporter pack", pal, "soft", Vector2(0, 76), 22)
	shop.name = "HintShop"
	shop.pressed.connect(func() -> void:
		_close_sheet()
		app.open_product("supporter_pack")
	)
	sheet.add_child(shop)
	var close: Button = UIKit.pill("Not now", pal, "ghost", Vector2(0, 76), 24)
	close.name = "NotNow"
	close.pressed.connect(_close_sheet)
	sheet.add_child(close)
	_sheet_focus = watch


## How the clear went, in a few words.
func _verdict(attempt: int) -> String:
	if attempt == 1 and not _hinted:
		return "Straight home on the first try."
	if attempt == 1:
		return "First try, with a hint."
	if attempt <= 3:
		return "Cleared on try %d." % attempt
	return "It took %d tries. Pip is home." % attempt


func _show_result(attempt: int) -> void:
	var sheet: VBoxContainer = _open_sheet()
	sheet.add_theme_constant_override("separation", 14)
	sheet.add_child(UIKit.label("%s  ·  LEVEL %d" % [str(pal["name"]).to_upper(), index + 1], 20, pal["accent"], 700))
	var title: Label = UIKit.heading(TITLES[_stars], 49, pal["ink"], HORIZONTAL_ALIGNMENT_CENTER)
	title.name = "ResultTitle"
	sheet.add_child(title)
	var row: _Stars = _Stars.new()
	row.pal = pal
	row.custom_minimum_size = Vector2(0, 96)
	sheet.add_child(row)
	row.play(_stars)
	var verdict: Label = UIKit.label(_verdict(attempt), 28, pal["ink"], 500)
	verdict.name = "ResultVerdict"
	sheet.add_child(verdict)
	sheet.add_child(UIKit.label(_stats_line(), 22, pal["muted"], 500))
	var nxt: Dictionary = Levels.next_after(chapter_id, index)
	var next_btn: Button = UIKit.pill("Next room" if not nxt.is_empty() else "Chapters", pal, "primary", Vector2(0, 92), 32)
	next_btn.name = "Next"
	next_btn.pressed.connect(func() -> void:
		AdManager.between_levels(func() -> void:
			if nxt.is_empty():
				app.open_chapters()
			else:
				app.open_game(str(nxt["chapter"]), int(nxt["index"]))
		)
	)
	sheet.add_child(next_btn)
	var actions: HBoxContainer = HBoxContainer.new()
	actions.alignment = BoxContainer.ALIGNMENT_CENTER
	actions.add_theme_constant_override("separation", 18)
	sheet.add_child(actions)
	actions.add_child(_action("play", "WATCH", "Watch", func() -> void:
		_close_sheet()
		board.replay(_win_arrows)
		_show_toast("Your run", 1.5)
		await get_tree().create_timer(0.4).timeout
		while is_inside_tree() and board.playing:
			await get_tree().process_frame
		if is_inside_tree():
			await get_tree().create_timer(0.5).timeout
			if is_inside_tree():
				_show_result(attempt)
	))
	actions.add_child(_action("share-2", "SHARE", "Share", func() -> void: app.open_share(_share_info(attempt))))
	actions.add_child(_action("rotate-ccw", "AGAIN", "Replay", _play_again))
	actions.add_child(_action("layout-grid", "LEVELS", "Levels", _open_rooms))
	_sheet_focus = next_btn


func _stats_line() -> String:
	var b: int = board.turns()
	var n: int = (level.get("dots", []) as Array).size()
	return "%d %s  ·  %d %s" % [b, "turn" if b == 1 else "turns", n, "dot" if n == 1 else "dots"]


## Everything the share card needs.
func _share_info(attempt: int) -> Dictionary:
	return {
		"level": level, "pal": pal, "chapter": str(pal["name"]), "number": index + 1,
		"stars": _stars, "title": TITLES[_stars], "verdict": _verdict(attempt),
		"stats": _stats_line(), "arrows": _win_arrows,
	}


## A round icon button with a small caption under it.
func _action(icon_name: String, caption: String, node_name: String, cb: Callable) -> Control:
	var box: VBoxContainer = VBoxContainer.new()
	box.add_theme_constant_override("separation", 6)
	var b: Button = UIKit.icon_button(icon_name, pal, 80.0)
	b.name = node_name
	b.pressed.connect(cb)
	box.add_child(b)
	box.add_child(UIKit.label(caption, 16, pal["muted"], 600))
	return box


## Opens a centred card and returns its content column.
func _open_sheet() -> VBoxContainer:
	_close_sheet()
	var root: Control = Control.new()
	root.name = "Sheet"
	root.add_to_group("modal")
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(root)
	var shade: ColorRect = ColorRect.new()
	shade.color = Color(pal["ink"], 0.34)
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	# The screen sits inside the safe-area margins; the shade covers the whole window.
	for side: Side in [SIDE_LEFT, SIDE_TOP]:
		shade.set_offset(side, -2000.0)
	for side: Side in [SIDE_RIGHT, SIDE_BOTTOM]:
		shade.set_offset(side, 2000.0)
	root.add_child(shade)
	var panel: PanelContainer = PanelContainer.new()
	panel.add_theme_stylebox_override("panel", UIKit.card_style(pal))
	panel.custom_minimum_size = Vector2(600, 0)
	var center: CenterContainer = CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	center.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(center)
	center.add_child(panel)
	var col: VBoxContainer = VBoxContainer.new()
	col.add_theme_constant_override("separation", 22)
	panel.add_child(col)
	_sheet = root
	shade.modulate.a = 0.0
	var tw: Tween = create_tween().set_parallel(true)
	tw.tween_property(shade, "modulate:a", 1.0, 0.25)
	panel.modulate.a = 0.0
	tw.tween_property(panel, "modulate:a", 1.0, 0.2)
	# Pop in from slightly smaller once the card has measured itself.
	(func() -> void:
		panel.pivot_offset = panel.size * 0.5
		panel.scale = Vector2(0.85, 0.85)
		var pop: Tween = create_tween().set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		pop.tween_property(panel, "scale", Vector2.ONE, 0.42)
	).call_deferred()
	return col


func _close_sheet() -> void:
	if _sheet != null and is_instance_valid(_sheet):
		_sheet.queue_free()
	_sheet = null


## Shows a message in the strip over the room, in place of TRY / STARS.
func _show_toast(text: String, seconds: float) -> void:
	_toast.text = text
	if _toast_tween != null:
		_toast_tween.kill()
	_toast_tween = create_tween().set_parallel(true)
	_toast_tween.tween_property(_toast, "modulate:a", 1.0, 0.25)
	if seconds > 0.0:
		_toast_tween.chain().tween_interval(seconds)
		_toast_tween.chain().tween_property(_toast, "modulate:a", 0.0, 0.35)


func _hide_toast() -> void:
	if _toast.modulate.a > 0.0:
		if _toast_tween != null:
			_toast_tween.kill()
		_toast_tween = create_tween().set_parallel(true)
		_toast_tween.tween_property(_toast, "modulate:a", 0.0, 0.25)


func handle_back() -> bool:
	if _intro != null and is_instance_valid(_intro):
		_intro.call("dismiss")
		return true
	if _sheet != null and is_instance_valid(_sheet) and not _done:
		_close_sheet()
		return true
	_open_rooms()
	return true


func _open_rooms() -> void:
	app.open_levels(chapter_id, index)


func _unhandled_input(event: InputEvent) -> void:
	if not event is InputEventKey or not event.pressed:
		return
	var key: InputEventKey = event
	if _done or (_sheet != null and is_instance_valid(_sheet)):
		return
	match key.keycode:
		KEY_LEFT, KEY_A:
			board.move_cursor(-1, 0)
		KEY_RIGHT, KEY_D:
			board.move_cursor(1, 0)
		KEY_UP, KEY_W:
			board.move_cursor(0, -1)
		KEY_DOWN, KEY_S:
			board.move_cursor(0, 1)
		KEY_ENTER, KEY_KP_ENTER, KEY_E:
			if board.cursor >= 0 and not board.playing:
				board.tap_cell(board.cursor)
		KEY_BACKSPACE, KEY_DELETE, KEY_X:
			if board.cursor >= 0 and not board.playing:
				board.remove_arrow(board.cursor)
		KEY_SPACE, KEY_G:
			if board.playing:
				board.fast_forward()
			else:
				_go()
		KEY_R:
			_restart()
		KEY_H:
			_hint()
		_:
			return
	get_viewport().set_input_as_handled()


## Three stars that pop in one after another with rising notes.
class _Stars:
	extends Control
	var pal: Dictionary
	var _shown: Array[float] = [0.0, 0.0, 0.0]
	var _earned: int = 0

	func play(stars: int) -> void:
		_earned = stars
		for i: int in 3:
			var tw: Tween = create_tween()
			tw.tween_interval(0.25 + 0.22 * float(i))
			tw.tween_callback(func() -> void:
				if i < _earned:
					AudioManager.play("star", [1.0, 1.25, 1.5][i], STAR_DB)
					Haptics.tap(12)
			)
			tw.tween_method(func(v: float) -> void:
				_shown[i] = v
				queue_redraw(), 0.0, 1.0, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)

	func _draw() -> void:
		var tex: Texture2D = UIKit.icon("star-filled")
		for i: int in 3:
			var s: float = (78.0 if i == 1 else 64.0) * _shown[i]
			if s <= 1.0:
				continue
			var c: Vector2 = Vector2(size.x * 0.5 + (float(i) - 1.0) * 104.0, size.y * 0.5 - (8.0 if i == 1 else 0.0))
			var r: Rect2 = Rect2(c - Vector2(s, s) * 0.5, Vector2(s, s))
			if i < _earned:
				draw_texture_rect(tex, Rect2(r.position + Vector2(0, 5), r.size), false, Color("#E08A00"))
				draw_texture_rect(tex, r, false, pal["gold"])
			else:
				draw_texture_rect(tex, r, false, Color(pal["ink"], 0.10))


## TRY, TURNS and STARS over the room. TURNS are the arrows still to lay; the stars
## on offer drop as tries go up (and with a hint), with a little pulse.
class _Hud:
	extends Control
	var pal: Dictionary
	var attempt: int = 1
	var stars: int = 3
	var left: int = 0
	var total: int = 0
	var _bump: float = 0.0
	var _t: float = 0.0

	func set_state(a: int, s: int, arrows_left: int, turns: int) -> void:
		if s < stars and is_inside_tree():
			_bump = 1.0
			AudioManager.play("undo", 0.8, -6.0)
		attempt = a
		stars = s
		left = arrows_left
		total = turns
		queue_redraw()

	func _process(delta: float) -> void:
		_t += delta
		if _bump > 0.0:
			_bump = maxf(0.0, _bump - delta * 2.5)
			queue_redraw()

	func _draw() -> void:
		var caps_font: FontVariation = (UIKit.font(700) as FontVariation).duplicate()
		caps_font.spacing_glyph = 2
		var gap: float = 12.0
		var side: float = floorf((size.x - gap * 2.0) * 0.27)
		var boxes: Array = [Rect2(0, 0, side, size.y), Rect2(side + gap, 0, size.x - (side + gap) * 2.0, size.y), Rect2(size.x - side, 0, side, size.y)]
		var caps: Array = ["TRY", "ARROWS", "STARS"]
		for i: int in 3:
			var box: Rect2 = boxes[i]
			draw_style_box(UIKit.panel_style(pal, "raised", 24), box)
			var w: float = caps_font.get_string_size(caps[i], HORIZONTAL_ALIGNMENT_LEFT, -1, 15).x
			draw_string(caps_font, Vector2(box.get_center().x - w * 0.5, 27), caps[i], HORIZONTAL_ALIGNMENT_LEFT, -1, 15, pal["muted"])
		var mid_y: float = 60.0
		var num: String = str(attempt)
		var nf: Font = UIKit.font(800)
		var nw: float = nf.get_string_size(num, HORIZONTAL_ALIGNMENT_LEFT, -1, 40).x
		draw_string(nf, Vector2((boxes[0] as Rect2).get_center().x - nw * 0.5, mid_y + 14.0), num, HORIZONTAL_ALIGNMENT_LEFT, -1, 40, pal["ink"])
		# One little arrow tile per turn: bright while it's still yours to lay.
		var room: float = (boxes[1] as Rect2).size.x - 36.0
		var tile: float = minf(40.0, room / float(maxi(1, total)) - 6.0)
		var step: float = tile + 6.0
		for k: int in total:
			var c: Vector2 = Vector2((boxes[1] as Rect2).get_center().x + (float(k) - float(total - 1) * 0.5) * step, mid_y)
			var have: bool = k < left
			var sb: StyleBoxFlat = StyleBoxFlat.new()
			sb.set_corner_radius_all(int(tile * 0.30))
			sb.bg_color = pal["accent"] if have else pal["soft"]
			sb.border_color = pal["lip"] if have else pal["line"]
			sb.border_width_bottom = 4 if have else 0
			draw_style_box(sb, Rect2(c - Vector2(tile, tile) * 0.5, Vector2(tile, tile)))
			var col: Color = pal["on_accent"] if have else Color(pal["ink"], 0.22)
			var a: float = tile * 0.22
			var o: Vector2 = c + Vector2(0, -2.0 if have else 0.0)
			draw_line(o + Vector2(-a, 0), o + Vector2(a, 0), col, 3.5, true)
			draw_polyline(PackedVector2Array([o + Vector2(a * 0.15, -a * 0.85), o + Vector2(a, 0), o + Vector2(a * 0.15, a * 0.85)]), col, 3.5, true)
		for k: int in 3:
			var s: float = 34.0 * (1.0 + (0.35 * _bump if k == stars else 0.0))
			var c2: Vector2 = Vector2((boxes[2] as Rect2).get_center().x + (float(k) - 1.0) * 37.0, mid_y)
			var r: Rect2 = Rect2(c2 - Vector2(s, s) * 0.5, Vector2(s, s))
			if k < stars:
				draw_texture_rect(UIKit.icon("star-filled"), r, false, pal["gold"])
			else:
				draw_texture_rect(UIKit.icon("star-filled"), r, false, Color(pal["ink"], 0.12 + 0.5 * (_bump if k == stars else 0.0)))
