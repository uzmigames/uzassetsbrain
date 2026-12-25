"""Model panel: the same prompt and the same images for several models, in parallel. A model named claude-* (Claude Fable
and Claude Opus, the default panel) is asked through the
local Claude Code command line with the Read tool alone; any other goes through the local router (9Router).

python model_panel.py prompt.md out_dir model [model ...] [--img a.jpg ...] [--max-tokens 6000] [--serial]

Reads NINEROUTER_BASE_URL and NINEROUTER_API_KEY from the environment or from the root .env (git-ignored); never prints the key.
Accepts the router's three response forms (Anthropic JSON, Anthropic SSE, OpenAI chat.completion), also with
"data: [DONE]" after the JSON. Retries up to 4 times with a growing wait (the router returns 503 under load and drops
connections near 250 s). Large images go over ~5 MB in total and the router refuses them: use JPEG ~760 px.
"""
import base64, json, os, pathlib, subprocess, sys, threading, time, urllib.request

ROOT = next(p for p in pathlib.Path(__file__).resolve().parents if (p / "AGENTS.md").exists())
sys.path.insert(0, str(ROOT / 'Pipeline/production'))
from directives import load as load_directives, save_snapshot  # noqa: E402

API_PANEL_ROLE = """API panel role and available evidence:
You are an API panel respondent, not a coordinator or filesystem worker. This request provides
the shared directives snapshot, task text and any attached images/evidence. No tools, filesystem,
shell, browser or follow-up execution are available in this call. Read the supplied snapshot
and evidence now; do not promise to search files, run status, inspect hidden artifacts or delegate.
Coordinator/producer execution duties in the shared directives remain their duties; your duty
here is the requested assessment from supplied evidence. Apply the assigned stage checklist,
owner decisions and explicit approval scope without inventing approvals or waiving gates.
Paths identify artifacts; they do not make file contents accessible. If evidence required for
your assessment is absent, state exactly what is missing in the requested response format;
never claim to have opened or measured an inaccessible file. Return the requested verdict or
answer now, in its requested format and language, without progress narration or tool plans.
"""

CLAUDE_ROLE = """
One exception to "no tools": the images of the request are files, listed first in it; open them with Read.
"""


def env(name):
    if os.environ.get(name):
        return os.environ[name]
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip()
    sys.exit(f"missing variable: {name}")


def blocks(bs):
    return "".join(b.get("text", "") for b in bs if b.get("type") == "text")


def parse(raw):
    raw = raw.strip()
    if raw.startswith(("event:", "data:")):
        out = []
        for line in raw.splitlines():
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if not payload or payload == "[DONE]":
                continue
            try:
                ev = json.loads(payload)
            except json.JSONDecodeError:
                continue
            if ev.get("type") == "content_block_delta" and ev.get("delta", {}).get("type") == "text_delta":
                out.append(ev["delta"].get("text", ""))
        return "".join(out)
    try:
        d, _ = json.JSONDecoder().raw_decode(raw)
    except json.JSONDecodeError:
        return raw
    if isinstance(d.get("content"), list):
        return blocks(d["content"])
    if "choices" in d:
        return "\n".join(c.get("message", {}).get("content") or "" for c in d["choices"])
    return json.dumps(d)[:4000]


def finish(model, text, status, t0, out_dir, results):
    slug = model.replace("/", "_").replace(".", "-")
    (out_dir / f"{slug}.md").write_text(text, encoding="utf-8")
    results[model] = {"status": status, "seconds": round(time.time() - t0, 1), "characters": len(text)}
    print(f"{model}: {status} in {time.time() - t0:.0f}s, {len(text)} characters", flush=True)


def claude_command(model, system):
    return ["claude", "-p", "--model", model, "--safe-mode", "--strict-mcp-config", "--no-session-persistence",
            "--tools", "Read", "--allowedTools", "Read", "--system-prompt-file", str(system)]


def ask_claude(model, prompt, images, system, out_dir, results):
    """One answer of a Claude model through `claude -p`: the images are read from their files, in the given order."""
    t0 = time.time()
    if images:
        prompt = "\n".join(["Images of this request, in order; open every one with Read before you answer, and open nothing else:",
                            *(f"{i}. {pathlib.Path(p).resolve().as_posix()}" for i, p in enumerate(images, 1)), "", prompt])
    try:
        run = subprocess.run(claude_command(model, system), input=prompt, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=1200, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        good = run.returncode == 0 and run.stdout.strip()
        text = run.stdout if good else f"FAILED: exit {run.returncode} {(run.stdout + run.stderr)[-800:]}".strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        good, text = False, f"FAILED: {exc}"
    finish(model, text, "ok" if good else "failed", t0, out_dir, results)


def ask(model, body, out_dir, results, url, key):
    req = urllib.request.Request(url, data=json.dumps(dict(body, model=model)).encode(),
                                 headers={"content-type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"})
    t0 = time.time(); text, status = "", "failed"
    for tent in range(4):
        try:
            with urllib.request.urlopen(req, timeout=1200) as r:
                text = parse(r.read().decode("utf-8", "replace")); status = "ok" if text.strip() else "empty"; break
        except Exception as exc:  # noqa: BLE001 - log and retry
            detail = exc.read().decode("utf-8", "replace")[:500] if hasattr(exc, "read") else ""   # the provider's reason
            text = f"FAILED: {exc} {detail}".strip(); print(f"  {model} attempt {tent + 1}: {text}", flush=True)
            if "usage limit" in text.lower() or "(actual/limit): 0/0" in text:
                break                                # a spent quota does not come back within the retries
            time.sleep(20 * (tent + 1))
    finish(model, text, status, t0, out_dir, results)


def main():
    a = sys.argv[1:]; imgs, maxt, serial = [], 6000, False
    if "--serial" in a: a.remove("--serial"); serial = True
    if "--max-tokens" in a: i = a.index("--max-tokens"); maxt = int(a[i + 1]); del a[i:i + 2]
    if "--img" in a: i = a.index("--img"); imgs = a[i + 1:]; a = a[:i]
    prompt, out, *models = a; out = pathlib.Path(out).resolve(); out.mkdir(parents=True, exist_ok=True)
    directives, hashes = load_directives()
    save_snapshot(out, directives, hashes, prefix='_directives')
    (out / '_api-role.md').write_text(API_PANEL_ROLE, encoding='utf8')
    content = []
    for p in imgs:
        fp = pathlib.Path(p); mt = "image/jpeg" if fp.suffix.lower() in (".jpg", ".jpeg") else "image/png"
        content.append({"type": "image", "source": {"type": "base64", "media_type": mt, "data": base64.b64encode(fp.read_bytes()).decode()}})
    content.append({"type": "text", "text": pathlib.Path(prompt).read_text(encoding="utf-8")})
    body = {"max_tokens": maxt, "stream": True, "system": directives + '\n\n' + API_PANEL_ROLE,
            "messages": [{"role": "user", "content": content}]}
    routed = [m for m in models if not m.startswith("claude-")]
    url, key = (env("NINEROUTER_BASE_URL").rstrip("/") + "/messages", env("NINEROUTER_API_KEY")) if routed else ("", "")
    system = out / "_claude-system.md"
    system.write_text(directives + "\n\n" + API_PANEL_ROLE + CLAUDE_ROLE, encoding="utf-8")
    text = pathlib.Path(prompt).read_text(encoding="utf-8")
    results = {}
    th = [threading.Thread(target=ask, args=(m, body, out, results, url, key)) if m in routed else
          threading.Thread(target=ask_claude, args=(m, text, imgs, system, out, results)) for m in models]
    for t in th:
        t.start()
        if serial: t.join()
    [t.join() for t in th]
    (out / "_status.json").write_text(json.dumps(results, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
