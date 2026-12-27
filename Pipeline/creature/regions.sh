# bash regions.sh HIGH BUILD.npz BUILD_LABELS.npy "dx,dy,dz" SETDIR OUT   (repository root; HIGH: .npz, .uzsource, .fbx, .glb, or a .blend; SETDIR holds legend.json and views.json; OUT is the stage's regions folder)
set -e; H="$(cd "$(dirname "$0")" && pwd)"; mkdir -p "$6"; PANEL="$H/../panel/now.py"; ITEM="$(python -c 'import sys; sys.path.append(sys.argv[1]); import now; print(now.home(sys.argv[2]) or "")' "$H/../panel" "$6")"
[ -z "$ITEM" ] || { python "$PANEL" "$ITEM" regions "the high is divided into its materials"; trap 'python "$PANEL" "$ITEM" regions --end' EXIT; }
cp "$5/legend.json" "$6/legend.json"
python "$H/region_views.py" "$1" "$5/legend.json" "$5/views.json" "$6" export
python "$H/map_labels.py" "$6/high.npz" "$2" "$3" "$5/legend.json" "$4" "$6"
python "$H/region_views.py" "$1" "$5/legend.json" "$5/views.json" "$6" views; rm "$6/high.npz"
