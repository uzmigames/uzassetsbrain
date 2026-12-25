"""Build the Preview level of one or more characters in the single Unreal project, headless.

  python Pipeline/engine/ue_preview_run.py NAME [--config Pipeline/engine/preview_scenes.json]

Each character runs in its own pythonscript commandlet (UnrealEditor-Cmd, -NullRHI). The old Preview map is removed
first: a map left on disk stays in the asset registry at startup and LevelEditorSubsystem.new_level refuses the path.
Report: <staging>/preview_<Char>_report.json; log: <staging>/logs/preview_<Char>.log.
"""
import argparse, json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
UE = os.path.join(os.path.dirname(os.environ.get("UZ_UNREAL_EDITOR") or "C:/Program Files/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe"), "UnrealEditor-Cmd.exe")
ap = argparse.ArgumentParser()
ap.add_argument("characters", nargs="+")
ap.add_argument("--config", default=os.path.join(ROOT, "Pipeline", "engine", "preview_scenes.json"))
a = ap.parse_args()
cfg = json.load(open(a.config, encoding="utf-8"))
project = os.path.join(ROOT, cfg["unreal_project"])
logdir = os.path.join(ROOT, cfg["staging"], "logs")
os.makedirs(logdir, exist_ok=True)
script = os.path.join(ROOT, "Pipeline", "engine", "ue_preview.py").replace("\\", "/")
rc_all = 0
for char in a.characters:
    if char not in cfg["characters"]:
        sys.exit(f"unknown character {char}; known: {list(cfg['characters'])}")
    umap = os.path.join(os.path.dirname(project), "Content", char, "Scenes", "Preview.umap")
    if os.path.exists(umap):
        os.remove(umap)
    env = dict(os.environ, UE_PREVIEW_ARGS=json.dumps({"config": os.path.abspath(a.config), "root": ROOT, "character": char}))
    cmd = [UE, project, "-run=pythonscript", f"-script={script}", "-unattended", "-nop4", "-nosplash", "-NullRHI",
           "-stdout", "-FullStdOutLogOutput"]
    log = os.path.join(logdir, f"preview_{char}.log")
    with open(log, "w", encoding="utf-8", errors="replace") as f:
        rc = subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT, env=env)
    rep_path = os.path.join(ROOT, cfg["staging"], f"preview_{char}_report.json")
    rep = json.load(open(rep_path, encoding="utf-8")) if os.path.exists(rep_path) else {"result": "no report"}
    print(json.dumps({"character": char, "rc": rc, "result": rep.get("result"), "steps": rep.get("steps"),
                      "error": (rep.get("error") or "")[-1500:], "log": log}, indent=1))
    rc_all = rc_all or (rep.get("result") != "ok")
sys.exit(1 if rc_all else 0)
