extends Node
## Short handheld pulses scaled to the action. Respect the saved Vibration switch.


func tap(ms: int = 10) -> void:
	if not bool(SaveSystem.get_setting("haptics", true)):
		return
	if OS.has_feature("mobile") or OS.has_feature("web_android") or OS.has_feature("web_ios"):
		var strength: float = lerpf(0.45, 1.0, inverse_lerp(5.0, 40.0, clampf(float(ms), 5.0, 40.0)))
		Input.vibrate_handheld(maxi(16, ms), strength)
