extends Node
class_name MainEntry

@onready var hero_lobby: HeroLobby = $HeroLobby
@onready var loading_screen: LoadingScreen = $LoadingScreen


func _ready() -> void:
	if loading_screen and hero_lobby:
		loading_screen.finished.connect(func():
			pass
		)
