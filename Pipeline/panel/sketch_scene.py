"""The sketch of a creature (Docs/sketch/sketch.npz, the arrays of a stand-in of a map) as a GLB for UzCatalog: portal.py calls it as it calls props_scene.py.

  Tools/mesh-venv/Scripts/python.exe Pipeline/panel/sketch_scene.py --out SKETCH.glb SKETCH.npz
"""
import props_scene

if __name__ == '__main__':
    props_scene.SHEET = 1024   # its colours are flat
    props_scene.main()
