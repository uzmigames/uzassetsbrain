"""Lists Markdown links whose #anchor does not exist in the target file (GitHub slug rules), in living docs.

python check_anchors.py <repo root>
"""
import pathlib
import re
import subprocess
import sys
from urllib.parse import unquote

root = pathlib.Path(sys.argv[1]).resolve()


def slug(text):
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"[`*_]|\[([^\]]*)\]\([^)]*\)", lambda m: m.group(1) or "", text)
    s = text.strip().lower()
    s = re.sub(r"[^\w\- ]", "", s, flags=re.UNICODE)
    return s.replace(" ", "-")


def anchors(path, cache={}):
    if path not in cache:
        found = set()
        counts = {}
        try:
            text = path.read_text(encoding="utf-8")
        except Exception:
            cache[path] = None
            return None
        in_code = False
        for line in text.splitlines():
            if line.strip().startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                continue
            m = re.match(r"^#{1,6}\s+(.*?)\s*#*\s*$", line)
            if m:
                s = slug(m.group(1))
                n = counts.get(s, 0)
                found.add(s if n == 0 else f"{s}-{n}")
                counts[s] = n + 1
            for a in re.findall(r'<a\s+(?:id|name)="([^"]+)"', line):
                found.add(a)
        cache[path] = found
    return cache[path]


files = [f for f in subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "*.md"], cwd=root, capture_output=True).stdout.decode("utf-8").split("\0") if f]
skip = ("_tmp/",)
bad = 0
for f in sorted(set(files)):
    if f.startswith(skip):
        continue
    src = root / f
    try:
        text = src.read_text(encoding="utf-8", errors="replace")
    except Exception:
        continue
    for target, anchor in re.findall(r"\]\(([^)\s#]*)#([^)\s]+)\)", text):
        dest = src if target == "" else (src.parent / unquote(target)).resolve()
        if dest.suffix.lower() != ".md" or not dest.exists():
            continue
        found = anchors(dest)
        if found is not None and unquote(anchor) not in found:
            bad += 1
            print(f"{f}: ({target}#{unquote(anchor)})")
print(f"{bad} broken anchors")
