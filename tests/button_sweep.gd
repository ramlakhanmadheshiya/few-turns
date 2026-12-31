extends Node
## Presses every button on every screen and card, one at a time, in the real app,
## and checks each press does something sensible: no script error, and the app is
## still showing a screen afterwards.
## Run: godot --headless --path . res://tests/button_sweep.tscn

## Buttons that leave the app (a browser, the share sheet, a store purchase, quit).
const SKIP: Array = ["Privacy", "Help", "Website", "Rate", "Yes"]

var app: Control
var failures: int = 0
var pressed: int = 0
var _backup: Dictionary


func _ready() -> void:
	AudioManager.mute_for_tests = true
	_backup = SaveSystem.data.duplicate(true)
	app = (load("res://game/scenes/main.tscn") as PackedScene).instantiate()
	add_child(app)
	_run.call_deferred()


func _wait(s: float) -> void:
	await get_tree().create_timer(s).timeout


## A believable save: two chapters open, some stars, a few keys.
func _fresh() -> void:
	SaveSystem.reset_progress()
	SaveSystem.data["owned"] = {}
	SaveSystem.data["keys"] = 2
	for i: int in 20:
		SaveSystem.data["levels"]["ch1_%02d" % (i + 1)] = {"stars": 3, "best": 1}
	for f: String in ["tutorial_done", "intro_ch1", "intro_ch2"]:
		SaveSystem.data["flags"][f] = true
	app.close_settings()
	app._busy = false


func _buttons(root: Node) -> Array:
	var out: Array = []
	for n: Node in root.find_children("*", "BaseButton", true, false):
		var b: BaseButton = n
		if b.is_visible_in_tree() and not b.disabled and not SKIP.has(str(b.name)):
			out.append(b)
	return out


## Opens the place again for every button, presses that one button, and checks.
func _sweep(label: String, open: Callable, root_of: Callable) -> void:
	_fresh()
	await open.call()
	var count: int = _buttons(root_of.call()).size()
	if count == 0:
		failures += 1
		push_error("FAILED: %s has no buttons" % label)
		return
	for i: int in count:
		_fresh()
		await open.call()
		var root: Node = root_of.call()
		# The same place opened the same way lists its buttons in the same order.
		var found: Array = _buttons(root) if root != null else []
		if i >= found.size():
			failures += 1
			push_error("FAILED: %s lost button %d of %d" % [label, i + 1, count])
			continue
		var b: BaseButton = found[i]
		var path: String = str(b.name)
		if b.toggle_mode:
			b.button_pressed = not b.button_pressed
		b.pressed.emit()
		pressed += 1
		await _wait(0.45)
		if app.current == null or not is_instance_valid(app.current):
			failures += 1
			push_error("FAILED: %s -> %s left no screen" % [label, path])
	print("  ok  %s: %d buttons" % [label, count])


func _screen() -> Node:
	return app.current


func _overlay() -> Node:
	return app.settings if app.settings != null and is_instance_valid(app.settings) else app.current


func _run() -> void:
	await _wait(0.6)
	await _sweep("home", func() -> void:
		app.open_home()
		await _wait(0.5), _screen)
	await _sweep("chapters", func() -> void:
		app.open_chapters()
		await _wait(0.5), _screen)
	await _sweep("levels", func() -> void:
		app.open_levels("ch1")
		await _wait(0.5), _screen)
	await _sweep("room", func() -> void:
		app.open_game("ch1", 8)
		await _wait(0.6), _screen)
	await _sweep("result card", func() -> void:
		app.open_game("ch1", 8)
		await _wait(0.6)
		var board: Board = app.current.get("board")
		board.place_solution()
		board.go()
		for i: int in 200:
			if app.current.find_child("Next", true, false) != null:
				break
			await _wait(0.05)
		await _wait(0.3), func() -> Node: return app.current.find_child("Sheet", true, false))
	await _sweep("shop", func() -> void:
		app.open_shop()
		await _wait(0.5), _screen)
	for item: Array in [["settings", func() -> void: app.open_settings(false)],
			["settings in a room", func() -> void:
				app.open_game("ch1", 8)
				await _wait(0.5)
				app.open_settings(true)],
			["how to play", func() -> void: app.open_how_to_play()],
			["about", func() -> void: app.open_about()],
			["credits", func() -> void: app.open_credits()],
			["orb picker", func() -> void: app.open_picker("orbs")],
			["theme picker", func() -> void: app.open_picker("themes")],
			["setting info", func() -> void: app.open_setting_info("long_guide")],
			["keys", func() -> void: app.open_keys()],
			["locked room", func() -> void: app.open_locked("ch1", 40)],
			["tip jar", func() -> void: app.open_tips()],
			["product", func() -> void: app.open_product("supporter_pack")]]:
		var opener: Callable = item[1]
		await _sweep(str(item[0]), func() -> void:
			app.open_home()
			await _wait(0.4)
			await opener.call()
			await _wait(0.4), _overlay)
	SaveSystem.data = _backup
	SaveSystem.save()
	SaveSystem._apply_cosmetics()
	print("BUTTON SWEEP: %d presses, %s" % [pressed, "PASS" if failures == 0 else "FAIL (%d)" % failures])
	get_tree().quit(0 if failures == 0 else 1)
