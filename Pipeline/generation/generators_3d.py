"""Client for the generators used on the reconstruction bench: balance, images (GPT) and image->3D (Tripo, Hitem3D).

Meshy image->3D stays in meshy_session.py. Keys come only from the environment or the root .env (git-ignored);
they are never printed or saved. Each generation writes a job.json with parameters, ids, costs and files.

python generators_3d.py balance
python generators_3d.py gpt-image [--ref A.png --ref B.png] --prompt-file p.md --out DIR [--aspect 1:1|2:3|3:2]   every image, always GPT, never Meshy
python generators_3d.py tripo --img front.png [--img left.png --img back.png --img right.png] --out DIR [--version v3.1-20260211] [--quality detailed]
python generators_3d.py hitem3d --img front.png [--img back.png --img left.png --img right.png] --out DIR [--model hi3dv3.0] [--resolution 2048quality]
"""
import argparse, base64, hashlib, json, mimetypes, os, sys, time, urllib.error, urllib.request, uuid
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").exists())
sys.path.append(str(ROOT / "Pipeline/panel"))
import now  # noqa: E402


def key(name):
    if os.environ.get(name):
        return os.environ[name]
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith(name + "="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    sys.exit(f"missing key: {name}")


def http(method, url, headers=None, body=None, timeout=120):
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"HTTP {e.code} {url}: {e.read().decode('utf-8', 'replace')[:400]}")
    try:
        return json.loads(raw)
    except ValueError:
        return raw


def multipart(fields, files):
    b = uuid.uuid4().hex; out = []
    for k, v in fields.items():
        out.append(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    for k, p in files:
        p = Path(p); ct = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        out.append(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{p.name}\"\r\nContent-Type: {ct}\r\n\r\n".encode()
                   + p.read_bytes() + b"\r\n")
    out.append(f"--{b}--\r\n".encode())
    return b"".join(out), f"multipart/form-data; boundary={b}"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def download(url, path):
    path = Path(path).resolve(); path.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=600) as r:
        path.write_bytes(r.read())
    return {"path": str(path.relative_to(ROOT)).replace("\\", "/"), "bytes": path.stat().st_size, "sha256": sha(path)}


def save_job(out, job):
    Path(out).mkdir(parents=True, exist_ok=True)
    (Path(out) / "job.json").write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------------- Meshy ----------------
MESHY = "https://api.meshy.ai/openapi/v1"


def meshy_h():
    return {"Authorization": f"Bearer {key('MESHY_API_KEY')}", "Content-Type": "application/json"}


def data_uri(p):
    p = Path(p); ct = mimetypes.guess_type(p.name)[0] or "image/png"
    return f"data:{ct};base64," + base64.b64encode(p.read_bytes()).decode()


def meshy_img2img(_a=None):
    raise SystemExit("REFUSED: images are made by GPT, never by Meshy; it is the last choice for a high ("
                     "AGENTS.override.md section 2). Use: generators_3d.py gpt-image")


# ---------------- GPT images through the local 9Router (the owner's ChatGPT account) ----------------
GPT_IMAGE = "cx/gpt-image-2.6-sunburst"
SIZES = {"1:1": "1024x1024", "2:3": "1024x1536", "3:2": "1536x1024"}


def gpt_image(a):
    prompt = Path(a.prompt_file).read_text(encoding="utf-8").strip(); url = key("NINEROUTER_BASE_URL").rstrip("/") + "/images/generations"
    settings = {"n": 1, "size": SIZES[a.aspect], "quality": "high", "background": "opaque", "output_format": "png"}
    body = dict(settings, model=GPT_IMAGE, prompt=prompt)
    if a.ref: body["images"] = [data_uri(r) for r in a.ref]
    job = {"generator": "gpt image, 9Router", "model": GPT_IMAGE, "settings": settings, "prompt": prompt,
           "refs": [{"path": str(Path(r)), "sha256": sha(r)} for r in a.ref]}
    now.sign(a.out, "concept", f"GPT makes a picture: {Path(a.out).name}", about=80)
    try:
        j = http("POST", url, {"Authorization": f"Bearer {key('NINEROUTER_API_KEY')}", "Content-Type": "application/json"}, json.dumps(body).encode(), timeout=600)
    except urllib.error.URLError as e:
        raise SystemExit(f"9Router does not answer ({e.reason}): start it with `9router`, or use the image tool of Codex (codex_run.py --image-gen). Never Meshy.")
    item = ((j.get("data") if isinstance(j, dict) else None) or [{}])[0]
    if not item.get("b64_json"): raise SystemExit("no image came back: " + str(j)[:400])
    png = base64.b64decode(item["b64_json"]); out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True); f = out / "image-0.png"; f.write_bytes(png)
    job["files"] = [{"path": f.relative_to(ROOT).as_posix(), "bytes": len(png), "sha256": sha(f)}]
    save_job(a.out, job); print("saved", job["files"][0]["path"])


# ---------------- Tripo v3 ----------------
TRIPO = "https://openapi.tripo3d.ai/v3"   # international account (.ai); the .com domain rejects the key


def tripo_h(json_ct=True):
    h = {"Authorization": f"Bearer {key('TRIPO_API_KEY')}"}
    if json_ct: h["Content-Type"] = "application/json"
    return h


def tripo_upload(p):
    body, ct = multipart({}, [("file", p)])
    h = tripo_h(False); h["Content-Type"] = ct
    return http("POST", f"{TRIPO}/files", h, body)["data"]["file_token"]


def tripo(a):
    toks = [tripo_upload(p) for p in a.img]
    body = {"model_version": a.version, "texture": False, "pbr": False}
    if a.quality and not a.version.startswith("P1"):
        body["geometry_quality"] = a.quality
    if len(toks) == 1:
        route = "image-to-model"; body["file"] = {"type": Path(a.img[0]).suffix[1:].lower(), "file_token": toks[0]}
    else:   # v3 order: front, left, back, right
        route = "multiview-to-model"
        body["files"] = [{"type": Path(p).suffix[1:].lower(), "file_token": t} for p, t in zip(a.img, toks)]
    job = {"generator": f"tripo {route}", "body": {k: v for k, v in body.items() if k not in ("file", "files")},
           "images": [{"path": str(Path(p)), "sha256": sha(p)} for p in a.img]}
    r = http("POST", f"{TRIPO}/generation/{route}", tripo_h(), json.dumps(body).encode())
    tid = r["data"]["task_id"]; job["task_id"] = tid; save_job(a.out, job); print("task", tid, flush=True)
    while True:
        t = http("GET", f"{TRIPO}/tasks/{tid}", tripo_h())["data"]
        if t["status"] in ("success", "failed", "cancelled"): break
        time.sleep(6)
    job.update(status=t["status"], credits_consumed=t.get("credits_consumed"),
               error=t.get("error_message"))
    if t.get("model_url"):
        job["files"] = [download(t["model_url"], Path(a.out) / "model.glb")]
    for k in ("rendered_image_url",):
        if t.get(k): job.setdefault("files", []).append(download(t[k], Path(a.out) / "preview.webp"))
    save_job(a.out, job); print(json.dumps({k: job.get(k) for k in ("status", "credits_consumed", "error")}))


# ---------------- Hitem3D ----------------
HI3D = "https://api.hitem3d.ai/open-api/v1"


def hi3d_token():
    basic = base64.b64encode(f"{key('HI3D_ACCESS_KEY')}:{key('HI3D_SECRET_KEY')}".encode()).decode()
    r = http("POST", f"{HI3D}/auth/token", {"Authorization": f"Basic {basic}", "Content-Type": "application/json"}, b"{}")
    return r["data"]["accessToken"]


def hitem3d(a):
    tok = hi3d_token()
    fields = {"request_type": "1", "model": a.model, "resolution": a.resolution, "format": "2"}
    if a.faces: fields["face"] = str(a.faces)
    if len(a.img) == 1:
        files = [("images", a.img[0])]
    else:   # hitem3d order: front, back, left, right; bits flag the views present
        files = [("multi_images", p) for p in a.img]; fields["multi_images_bit"] = a.bits
    body, ct = multipart(fields, files)
    r = http("POST", f"{HI3D}/submit-task", {"Authorization": f"Bearer {tok}", "Content-Type": ct}, body)
    if str(r.get("code")) != "200": sys.exit(f"hitem3d rejected: {r}")
    tid = r["data"]["task_id"]
    job = {"generator": "hitem3d image-to-3d", "fields": fields, "task_id": tid,
           "images": [{"path": str(Path(p)), "sha256": sha(p)} for p in a.img]}
    save_job(a.out, job); print("task", tid, flush=True)
    while True:
        t = http("GET", f"{HI3D}/query-task?task_id={tid}", {"Authorization": f"Bearer {tok}"})["data"]
        if t["state"] in ("success", "failed"): break
        time.sleep(8)
    job.update(status=t["state"], error=t.get("msg"))
    if t.get("url"):
        job["files"] = [download(t["url"], Path(a.out) / "model.glb")]
    if t.get("cover_url"):
        job.setdefault("files", []).append(download(t["cover_url"], Path(a.out) / "preview.webp"))
    save_job(a.out, job); print(json.dumps({"status": job["status"]}))


def balance(_a):
    out = {}
    try: out["meshy"] = http("GET", f"{MESHY}/balance", meshy_h()).get("balance")
    except SystemExit as e: out["meshy"] = str(e)[:120]
    try: out["tripo"] = http("GET", f"{TRIPO}/account/balance", tripo_h()).get("data", {})
    except SystemExit as e: out["tripo"] = str(e)[:120]
    try:
        tok = hi3d_token()
        out["hitem3d"] = http("GET", f"{HI3D}/balance", {"Authorization": f"Bearer {tok}"}).get("data", {})
    except (SystemExit, KeyError) as e: out["hitem3d"] = str(e)[:120]
    print(json.dumps(out, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("balance")
    m = sub.add_parser("gpt-image"); m.add_argument("--ref", action="append", default=[])
    m.add_argument("--prompt-file", required=True); m.add_argument("--out", required=True); m.add_argument("--aspect", default="1:1", choices=list(SIZES))
    t = sub.add_parser("tripo"); t.add_argument("--img", action="append", required=True); t.add_argument("--out", required=True)
    t.add_argument("--version", default="v3.1-20260211"); t.add_argument("--quality", default="detailed")
    h = sub.add_parser("hitem3d"); h.add_argument("--img", action="append", required=True); h.add_argument("--out", required=True)
    h.add_argument("--model", default="hi3dv3.0"); h.add_argument("--resolution", default="2048quality")
    h.add_argument("--faces", type=int, default=0); h.add_argument("--bits", default="1111")
    if sys.argv[1:2] == ["meshy-img2img"]: meshy_img2img()
    a = ap.parse_args()
    {"balance": balance, "gpt-image": gpt_image, "tripo": tripo, "hitem3d": hitem3d}[a.cmd](a)


if __name__ == "__main__":
    main()
