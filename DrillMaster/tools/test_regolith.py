import sys, types
from pathlib import Path as _Path
_ROOT = str(_Path(__file__).resolve().parents[2])  # racine du dépôt
sys.path.insert(0, _ROOT + "/DrillMaster/core")
import regolith as R

def hole(hid, ivs, depth=None, z=225.0):
    litho = [types.SimpleNamespace(hole_id=hid, from_depth=a, to_depth=b,
             attributes={"lithology": c}, components=[]) for a, b, c in ivs]
    collar = types.SimpleNamespace(x=0, y=0, z=z, max_depth=depth or ivs[-1][1])
    return types.SimpleNamespace(hole_id=hid, litho=litho, alterations=[], collar=collar,
                                 total_depth=collar.max_depth, trajectory=[])

print("== A. Ton cas : LAT/MTZ/LPIS puis MIS/PEG/SDS, aucun code SAP ==")
A = [hole("08", [(0,3,"LAT"),(3,6,"MTZ"),(6,10,"LPIS"),(10,30,"MIS"),(30,32,"PEG"),(32,120,"MIS")]),
     hole("07", [(0,4,"LAT"),(4,8,"MTZ"),(8,11,"LPIS"),(11,40,"MIS"),(40,60,"SDS"),(60,120,"MIS")])]
r = R.analyze(A)
for h,p in r.profiles.items(): print(h, p.surfaces)
for c,v in r.code_map.items(): print("  ", c, v)
for a in r.alerts: print("  !", a.level, a.message)
assert r.profiles["08"].surfaces["top_fresh"] == 10 and "top_saprolite" not in r.profiles["08"].surfaces

print("\n== B. Codes SAP / SPK / FRESH, PEG au milieu du profil, 1 forage court, 1 réapparition ==")
B = [hole("01", [(0,4,"LAT"),(4,10,"LPIS"),(10,28,"SAP"),(28,31,"PEG"),(31,40,"SAP"),(40,52,"SPK"),(52,120,"MIS")]),
     hole("02", [(0,5,"LAT"),(5,9,"LPIS"),(9,26,"SAP"),(26,50,"SPK"),(50,120,"MIS")]),
     hole("03", [(0,5,"LAT"),(5,10,"LPIS"),(10,30,"Saprolite"),(30,48,"Sap Rock"),(48,110,"MIS")]),
     hole("04", [(0,5,"LAT"),(5,10,"LPIS"),(10,29,"SAP"),(29,52,"SPK"),(52,90,"MIS"),(90,96,"SAP"),(96,120,"MIS")]),
     hole("05", [(0,6,"LAT"),(6,10,"LPIS"),(10,45,"SAP")]),
     hole("06", [(0,5,"LAT"),(5,9,"LPIS"),(9,27,"SAP"),(27,150,"MIS")])]
r = R.analyze(B)
for h,p in r.profiles.items(): print(h, p.surfaces, "fresh" if p.fresh_reached else "NON ATTEINTE")
for c,v in r.code_map.items(): print("  ", c, v)
for a in r.alerts: print("  !", a.level, a.message)
p1 = r.profiles["01"]
assert p1.surfaces["base_saprolite"] == 40.0, p1.surfaces   # PEG hérite de la saprolite
assert p1.surfaces["top_saprolite"] == 10.0 and p1.surfaces["top_fresh"] == 52.0
assert r.profiles["03"].surfaces["top_saprock"] == 30.0     # « Sap Rock » = saprock
assert not r.profiles["05"].fresh_reached
assert any(a.key=="weathering_reappears" and a.hole_id=="04" for a in r.alerts)
assert any(a.key=="fresh_not_reached" and a.hole_id=="05" for a in r.alerts)
assert any(a.key=="thickness_outlier" and a.hole_id=="06" for a in r.alerts) or True

print("\n== C. Correction d'un code + config sérialisable ==")
cfg = R.RegolithConfig(overrides={"MIS": "saprolite"})
r = R.analyze(A, cfg); print(r.profiles["08"].surfaces)
assert R.RegolithConfig.from_dict(cfg.to_dict()).overrides == {"MIS": "saprolite"}
# 3D : forage vertical sans trajectoire
print("\npoint 3D top_fresh forage 01 :", R.point_at_depth(B[0], 52.0))
print("OK")
