extends Node
## Cinematic camera director for the Sakura Harbour preview clip.
##
## Instanced by res://scenes/Zone01_Preview.tscn. Hides the mobile HUD,
## freezes the player controller so its camera follow cannot fight this
## script, and slowly orbits the player camera around the hero.
##
## The clip is recorded with Godot Movie Maker (--write-movie), so this
## script only needs to produce a smooth, deterministic camera move.

@export var orbit_seconds: float = 6.0
@export var start_yaw_deg: float = -20.0
@export var end_yaw_deg: float = 16.0
@export var start_pitch_deg: float = -9.0
@export var end_pitch_deg: float = -4.0
@export var start_distance: float = 6.8
@export var end_distance: float = 9.2

var _pivot: Node3D
var _spring_arm: SpringArm3D
var _camera: Camera3D
var _elapsed: float = 0.0


func _ready() -> void:
	var world := get_node_or_null("World")
	if world == null:
		push_error("Zone01_Preview: World instance is missing")
		return

	# Hide the touch HUD so the clip is pure scenery + hero.
	var hud := world.get_node_or_null("MobileHUD")
	if hud is CanvasLayer:
		hud.visible = false

	# Stop player physics so _update_camera_follow() cannot overwrite our move.
	var player := world.get_node_or_null("Player")
	if player is CharacterBody3D:
		player.set_physics_process(false)

	# Pre-warm particles so the clip does not start with an empty sky.
	for particle_path in [
		"ExteriorWorld/SakuraPetals",
		"ExteriorWorld/WaterfallMist",
		"ExteriorWorld/WaterfallMistMid",
	]:
		var particles := world.get_node_or_null(particle_path) as GPUParticles3D
		if particles != null:
			particles.preprocess = 4.0
			particles.restart()

	_pivot = world.get_node_or_null("Player/CameraPivot") as Node3D
	_spring_arm = world.get_node_or_null("Player/CameraPivot/SpringArm3D") as SpringArm3D
	_camera = world.get_node_or_null("Player/CameraPivot/SpringArm3D/Camera3D") as Camera3D
	if _pivot == null or _spring_arm == null or _camera == null:
		push_error("Zone01_Preview: Player/CameraPivot/SpringArm3D/Camera3D is missing")
		return

	_camera.current = true
	_apply(0.0)


func _process(delta: float) -> void:
	if _pivot == null:
		return
	_elapsed += delta
	var k := clampf(_elapsed / maxf(orbit_seconds, 0.001), 0.0, 1.0)
	# Smooth ease-in-out so the first and last frames are gentle.
	k = k * k * (3.0 - 2.0 * k)
	_apply(k)


func _apply(k: float) -> void:
	_pivot.rotation.y = deg_to_rad(lerpf(start_yaw_deg, end_yaw_deg, k))
	_pivot.rotation.x = deg_to_rad(lerpf(start_pitch_deg, end_pitch_deg, k))
	_spring_arm.spring_length = lerpf(start_distance, end_distance, k)
