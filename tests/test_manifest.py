#!/usr/bin/env python3
import json
import pathlib

root = pathlib.Path(__file__).resolve().parents[1]
data = json.loads((root / "analysis/roms/manifest.json").read_text())
sets = {entry["set"]: entry for entry in data["revisions"]}
assert set(sets) == {"babypac", "babypac2"}
assert all(len(entry["roms"]) == 7 for entry in sets.values())
u9_1 = next(rom for rom in sets["babypac"]["roms"] if rom["socket"] == "Vidiot U9")
u9_2 = next(rom for rom in sets["babypac2"]["roms"] if rom["socket"] == "Vidiot U9")
assert u9_1["sha1"] != u9_2["sha1"]
for socket in ("MPU U2", "MPU U6", "Vidiot U10", "Vidiot U11", "Vidiot U12", "Vidiot U29"):
    one = next(rom for rom in sets["babypac"]["roms"] if rom["socket"] == socket)
    two = next(rom for rom in sets["babypac2"]["roms"] if rom["socket"] == socket)
    assert one["sha1"] == two["sha1"]
print("manifest checks passed")
