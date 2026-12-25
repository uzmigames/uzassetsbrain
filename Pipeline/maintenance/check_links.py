"""Counts Markdown links to missing text files (.md .py .json .txt .html) in living docs."""
import pathlib
import re
import subprocess
import sys
from urllib.parse import unquote

root = pathlib.Path(sys.argv[1]).resolve()
files = [f for f in subprocess.run(["git", "ls-files", "-z", "*.md"], cwd=root, capture_output=True).stdout.decode("utf-8").split("\0") if f]
skip = ("_tmp/",)
bad = []
for f in files:
    if f.startswith(skip):
        continue
    src = root / f
    if not src.exists():
        continue
    for target in re.findall(r"\]\(([^)\s#]+)(?:#[^)\s]*)?\)", src.read_text(encoding="utf-8", errors="replace")):
        if re.match(r"^[a-z]+:", target):
            continue
        dest = (src.parent / unquote(target)).resolve()
        if dest.suffix.lower() in (".md", ".py", ".json", ".txt", ".html") and not dest.exists():
            bad.append(f"{f} -> {target}")
print("\n".join(bad[:40]))
print(len(bad), "broken text links")
