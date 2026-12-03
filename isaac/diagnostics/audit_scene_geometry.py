"""Read-only composed USD geometry and OAK camera inventory.

Run with Python plus usd-core, passing one or more scene paths.
"""
import sys
from collections import Counter

from pxr import Usd, UsdGeom, UsdPhysics

for path in sys.argv[1:]:
    stage = Usd.Stage.Open(path)
    if not stage:
        raise SystemExit(f"Cannot open {path}")
    meshes = []
    colliders = []
    products = []
    types = Counter()
    for prim in stage.Traverse():
        types[prim.GetTypeName()] += 1
        if prim.IsA(UsdGeom.Mesh):
            mesh = UsdGeom.Mesh(prim)
            faces = len(mesh.GetFaceVertexCountsAttr().Get() or [])
            points = len(mesh.GetPointsAttr().Get() or [])
            meshes.append((faces, points, str(prim.GetPath())))
            if prim.HasAPI(UsdPhysics.CollisionAPI):
                enabled = UsdPhysics.CollisionAPI(prim).GetCollisionEnabledAttr().Get()
                if enabled is not False:
                    colliders.append((faces, str(prim.GetPath())))
        if prim.GetTypeName() == "RenderProduct":
            products.append(str(prim.GetPath()))
    print(path)
    print("time codes/s", stage.GetTimeCodesPerSecond(), "prims", sum(types.values()))
    print("meshes", len(meshes), "faces", sum(m[0] for m in meshes), "points", sum(m[1] for m in meshes))
    print("colliders", len(colliders), "collider faces", sum(c[0] for c in colliders))
    print("top meshes", sorted(meshes, reverse=True)[:12])
    print("render products", products)
    camera = stage.GetPrimAtPath("/jackal/base_link/DM9098Pro_enclosure/OAK_D_Pro_RGB")
    for key in ("omni:sensor:tickRate", "omni:lensdistortion:opencvPinhole:imageSize"):
        attr = camera.GetAttribute(key)
        print(key, attr.Get() if attr else None)
    rp = stage.GetPrimAtPath("/ActionGraph/CreateRP")
    for key in ("inputs:width", "inputs:height"):
        attr = rp.GetAttribute(key)
        print(key, attr.Get() if attr else None)
    print("tile meshes", sum("/RutCollisionTiles/" in m[2] for m in meshes))
    print()
