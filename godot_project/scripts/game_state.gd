extends Node

signal hero_selection_changed(hero_id: int)

const HERO_CATALOG := [
	{
		"id": 0,
		"slot": "01",
		"name": "Raiden",
		"subtitle": "Electro",
		"node_name": "HeroSakura",
		"model_path": "res://assets/characters/hero_sakura_player.glb",
		"portrait_path": "res://assets/ui/hero_sakura_portrait.png",
		"ripple_amp": 0.036,
		"accent": Color(0.76, 0.56, 1.0, 1.0),
		"stats": {
			"Overview": [
				["hp", "HP", "16505"],
				["atk", "ATK", "2177"],
				["def", "DEF", "1399"],
				["er", "Energy Regen", "100.0%"],
				["cr", "Crit. Rate", "79.7%"],
				["cd", "Crit. DMG", "283.2%"],
			],
			"Weapon": [
				["atk", "Weapon", "Engulfing Sakura"],
				["cd", "Level", "Lv. 90/90"],
				["atk", "Base ATK", "587"],
				["er", "Energy Regen", "55.1%"],
				["cr", "Syntonize", "Rank 1"],
				["hp", "Passive", "Nine Seals Edge"],
			],
			"Echo": [
				["cd", "Main Echo", "Crownless Sakura"],
				["def", "Sonata Effect", "Void Thunder 5pc"],
				["er", "Cost", "4 • Electro"],
				["cd", "Main Stat", "Crit. DMG 44.0%"],
				["atk", "Bonus", "Electro DMG 30.0%"],
				["cr", "Substats", "CR / CD / ER"],
			],
			"Resonance Chain": [
				["cr", "S1", "Petal Reflection"],
				["atk", "S2", "Thunder Covenant"],
				["er", "S3", "Ninefold Seal"],
				["def", "S4", "Moonlit Guard"],
				["cd", "S5", "Storm Blossom"],
				["hp", "S6", "Eternal Horizon"],
			],
			"Forte": [
				["atk", "Normal ATK", "Sakura Iaido Lv.10"],
				["er", "Resonance Skill", "Thunder Petals Lv.10"],
				["cd", "Liberation", "Nine Seals Slash Lv.10"],
				["cr", "Forte Circuit", "Crescent Bloom Lv.10"],
				["hp", "Intro Skill", "Violet Flash Lv.10"],
				["def", "Outro Skill", "Storm Gale"],
			],
			"Archive": [
				["hp", "Affiliation", "Sakura Harbour"],
				["er", "Resonance", "Electro • Blade"],
				["cr", "Birthplace", "Nine Seals Coast"],
				["cd", "Voice", "Archive Unlocked"],
				["atk", "Story", "6 / 6 Chapters"],
				["def", "Intimacy", "Rank 5"],
			],
		},
	},
	{
		"id": 1,
		"slot": "02",
		"name": "Kira",
		"subtitle": "Fusion",
		"node_name": "HeroSlot02",
		"model_path": "res://assets/characters/hero_slot02.glb",
		"portrait_path": "res://assets/ui/hero_slot02_portrait.png",
		"ripple_amp": 0.014,
		"accent": Color(0.95, 0.42, 0.36, 1.0),
		"stats": {
			"Overview": [
				["hp", "HP", "15840"],
				["atk", "ATK", "2340"],
				["def", "DEF", "1285"],
				["er", "Energy Regen", "112.4%"],
				["cr", "Crit. Rate", "82.5%"],
				["cd", "Crit. DMG", "268.0%"],
			],
			"Weapon": [
				["atk", "Weapon", "Crimson Vanguard"],
				["cd", "Level", "Lv. 90/90"],
				["atk", "Base ATK", "608"],
				["er", "Crit. Rate", "24.3%"],
				["cr", "Syntonize", "Rank 1"],
				["hp", "Passive", "Ashen Oath"],
			],
			"Echo": [
				["cd", "Main Echo", "Inferno Rider"],
				["def", "Sonata Effect", "Molten Rift 5pc"],
				["er", "Cost", "4 • Fusion"],
				["cd", "Main Stat", "Crit. Rate 22.0%"],
				["atk", "Bonus", "Fusion DMG 30.0%"],
				["cr", "Substats", "CR / CD / ATK%"],
			],
			"Resonance Chain": [
				["cr", "S1", "Scarlet Edge"],
				["atk", "S2", "Cinder Guard"],
				["er", "S3", "Valkyrie Crest"],
				["def", "S4", "Ember Temper"],
				["cd", "S5", "Blazing Dawn"],
				["hp", "S6", "Crimson Eclipse"],
			],
			"Forte": [
				["atk", "Normal ATK", "Imperial Slash Lv.10"],
				["er", "Resonance Skill", "Scarlet Thrust Lv.10"],
				["cd", "Liberation", "Cinder Verdict Lv.10"],
				["cr", "Forte Circuit", "Aegis Flare Lv.10"],
				["hp", "Intro Skill", "Dawnstrike Lv.10"],
				["def", "Outro Skill", "Ember Oath"],
			],
			"Archive": [
				["hp", "Affiliation", "Crimson Vanguard"],
				["er", "Resonance", "Fusion • Sword"],
				["cr", "Birthplace", "Iron Citadel"],
				["cd", "Voice", "Archive Unlocked"],
				["atk", "Story", "6 / 6 Chapters"],
				["def", "Intimacy", "Rank 4"],
			],
		},
	},
	{
		"id": 2,
		"slot": "03",
		"name": "Ren",
		"subtitle": "Havoc",
		"node_name": "HeroSlot03",
		"model_path": "res://assets/characters/hero_slot03.glb",
		"portrait_path": "res://assets/ui/hero_slot03_portrait.png",
		"ripple_amp": 0.004,
		"accent": Color(0.68, 0.48, 0.96, 1.0),
		"stats": {
			"Overview": [
				["hp", "HP", "17420"],
				["atk", "ATK", "2265"],
				["def", "DEF", "1460"],
				["er", "Energy Regen", "118.0%"],
				["cr", "Crit. Rate", "76.4%"],
				["cd", "Crit. DMG", "274.5%"],
			],
			"Weapon": [
				["atk", "Weapon", "Eclipse Edge"],
				["cd", "Level", "Lv. 90/90"],
				["atk", "Base ATK", "587"],
				["er", "Crit. DMG", "48.6%"],
				["cr", "Syntonize", "Rank 1"],
				["hp", "Passive", "Void Resonance"],
			],
			"Echo": [
				["cd", "Main Echo", "Dreamless"],
				["def", "Sonata Effect", "Sun-Sinking 5pc"],
				["er", "Cost", "4 • Havoc"],
				["cd", "Main Stat", "Crit. DMG 44.0%"],
				["atk", "Bonus", "Havoc DMG 30.0%"],
				["cr", "Substats", "CR / CD / ER"],
			],
			"Resonance Chain": [
				["cr", "S1", "Dusk Walker"],
				["atk", "S2", "Obsidian Pulse"],
				["er", "S3", "Nightfall Step"],
				["def", "S4", "Shadow Aegis"],
				["cd", "S5", "Void Sever"],
				["hp", "S6", "Astral Reckoning"],
			],
			"Forte": [
				["atk", "Normal ATK", "Shadow Combo Lv.10"],
				["er", "Resonance Skill", "Rift Strike Lv.10"],
				["cd", "Liberation", "Void Collapse Lv.10"],
				["cr", "Forte Circuit", "Umbral Surge Lv.10"],
				["hp", "Intro Skill", "Phantom Step Lv.10"],
				["def", "Outro Skill", "Dark Resonance"],
			],
			"Archive": [
				["hp", "Affiliation", "Nine Seals Scout"],
				["er", "Resonance", "Havoc • Blade"],
				["cr", "Birthplace", "Astral Border"],
				["cd", "Voice", "Archive Unlocked"],
				["atk", "Story", "6 / 6 Chapters"],
				["def", "Intimacy", "Rank 4"],
			],
		},
	},
]

var selected_hero_id: int = 0


func set_selected_hero_id(hero_id: int) -> void:
	var clamped := clampi(hero_id, 0, HERO_CATALOG.size() - 1)
	if selected_hero_id == clamped:
		return
	selected_hero_id = clamped
	hero_selection_changed.emit(selected_hero_id)


func get_selected_hero_data() -> Dictionary:
	return HERO_CATALOG[clampi(selected_hero_id, 0, HERO_CATALOG.size() - 1)]


func get_hero_data(hero_id: int) -> Dictionary:
	return HERO_CATALOG[clampi(hero_id, 0, HERO_CATALOG.size() - 1)]
