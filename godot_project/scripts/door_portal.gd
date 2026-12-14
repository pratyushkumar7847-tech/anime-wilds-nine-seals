extends Area3D
class_name DoorPortal

signal triggered(portal: DoorPortal)

@export var target_zone_key: String = "Cliff_Shrine_Interior"
@export var prompt_text: String = "Enter Cliff Shrine"
@export var return_position: Vector3 = Vector3.ZERO


func _ready() -> void:
	body_entered.connect(_on_body_entered)
	body_exited.connect(_on_body_exited)


func _on_body_entered(body: Node3D) -> void:
	if body is PlayerController:
		body.set_nearby_portal(self)
		var hud := get_tree().get_first_node_in_group("mobile_hud") as MobileHUD
		if hud:
			hud.show_interact_prompt(true, prompt_text)


func _on_body_exited(body: Node3D) -> void:
	if body is PlayerController:
		body.set_nearby_portal(null)
		var hud := get_tree().get_first_node_in_group("mobile_hud") as MobileHUD
		if hud:
			hud.show_interact_prompt(false)


func activate(player: Node3D) -> void:
	if player is PlayerController:
		triggered.emit(self)
