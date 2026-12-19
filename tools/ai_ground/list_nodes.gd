extends SceneTree
func _init() -> void:
	var p = load("res://scenes/Zone01_Full.tscn")
	var inst = p.instantiate()
	root.add_child(inst)
	for i in 4:
		await process_frame
	var hits := []
	for n in inst.find_children("*", "Node3D", true, false):
		var s := n.name.to_lower()
		if "boulder" in s or "rock" in s or "wuwa" in s or "prop" in s or "lantern" in s:
			hits.append("%s (%s) vis=%s" % [n.name, n.get_class(), str((n as Node3D).visible)])
	print("NODE_LIST_COUNT:", hits.size())
	for h in hits.slice(0, 40):
		print("NODE:", h)
	quit(0)
