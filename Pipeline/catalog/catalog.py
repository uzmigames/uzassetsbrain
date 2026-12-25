"""Finds a script, a lesson, a material or a recipe by words, and checks that every lesson and every script header is well formed.

    python Pipeline/catalog/catalog.py search TERMS... [--stage S] [--status S] [--type tool|lesson|material|recipe] [--history] [--json]
    python Pipeline/catalog/catalog.py build            counts and problems; exit 1 when there is a problem

It reads the files as they are now, imports and runs nothing and writes nothing. A script may carry a header between the lines CATALOG_JSON_BEGIN and
CATALOG_JSON_END of its docstring (id, stages, status, runtime, inputs, outputs, effects, usage); one without it is found by its docstring, and its stage is
its folder. "candidate" does not mean validated; historical and superseded entries appear only with --history.
"""

from __future__ import annotations

import argparse
import ast
from datetime import date
import io
import json
from pathlib import Path
import re
import sys
import tokenize
import unicodedata


ROOT = Path(__file__).resolve().parents[2]
STATUSES = ("technically-validated", "candidate", "historical", "discontinued")
SEARCH_STATUSES = ("technically-validated", "candidate", "no-contract", "historical", "discontinued", "active", "superseded")
GROUPS = ("tools", "lessons", "materials", "recipes")
COSTS = ("cheap", "medium", "expensive")
SEARCH_FIELDS = ("id", "path", "stages", "usage", "inputs", "outputs", "limits", "archetypes", "title", "summary", "body", "checks")
REQUIRED = ("schema", "id", "stages", "status", "runtime", "inputs", "outputs", "effects", "usage")
LESSON_REQUIRED = ("schema", "id", "title", "stages", "archetypes", "cause", "fix",
                   "checks", "rule", "sources", "recurrences", "status", "author", "date")


def json_text(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"


def parse_json(source):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def constant(value):
        raise ValueError(f"invalid JSON number: {value}")

    return json.loads(source, object_pairs_hook=pairs, parse_constant=constant)


def read_json(path):
    return parse_json(path.read_text(encoding="utf-8-sig"))


def normalize(value):
    text = unicodedata.normalize("NFKD", str(value).casefold())
    return "".join(c for c in text if not unicodedata.combining(c))


def flattened(value):
    if isinstance(value, dict):
        return " ".join(f"{k} {flattened(v)}" for k, v in sorted(value.items()))
    if isinstance(value, list):
        return " ".join(flattened(v) for v in value)
    return "" if value is None else str(value)


def docstring(source):
    # AST and literal_eval only read literals; they do not import/execute the file.
    try:
        doc = ast.get_docstring(ast.parse(source), clean=False)
    except SyntaxError:
        doc = None
        try:
            for token in tokenize.generate_tokens(io.StringIO(source).readline):
                if token.type in (tokenize.NL, tokenize.NEWLINE, tokenize.COMMENT):
                    continue
                if token.type == tokenize.STRING:
                    value = ast.literal_eval(token.string)
                    doc = value if isinstance(value, str) else None
                break
        except (SyntaxError, ValueError, tokenize.TokenError):
            pass
    return doc.strip() if doc else ''


def contract_errors(contract):
    if not isinstance(contract, dict):
        return ["CATALOG_JSON must be an object"]
    errors = [f"missing required field: {key}" for key in REQUIRED if key not in contract]
    if "schema" in contract and (type(contract["schema"]) is not int or contract["schema"] != 2):
        errors.append("schema must be the integer 2")
    for field in ("id", "runtime", "usage"):
        if field in contract and (not isinstance(contract[field], str) or not contract[field].strip()):
            errors.append(f"{field} must be non-empty text")
    if "status" in contract and contract["status"] not in STATUSES:
        errors.append("status must be one of: " + ", ".join(STATUSES))
    for field in ("stages", "limits", "archetypes", "replaces"):
        if field not in contract:
            continue
        value = contract[field]
        if (not isinstance(value, list) or
                any(not isinstance(v, str) or not v.strip() for v in value) or
                (field == "stages" and not value)):
            errors.append(f"{field} must be a list of non-empty texts" + (" with at least one stage" if field == "stages" else ""))
        elif len(set(value)) != len(value):
            errors.append(f"{field} contains duplicate values")
    for field in ("inputs", "outputs", "effects"):
        if field in contract and not isinstance(contract[field], dict):
            errors.append(f"{field} must be a JSON object")
    return errors


def tool_record(path, relative):
    raw = path.read_bytes()
    record = {"type": "tool", "path": relative, "contract": "no-contract", "id": None, "status": None,
              "stages": [relative.split("/")[1]] if relative.count("/") > 1 else None}
    decoding_error = None
    try:
        encoding, _ = tokenize.detect_encoding(io.BytesIO(raw).readline)
        source = raw.decode(encoding)
    except (SyntaxError, UnicodeError, LookupError) as exc:
        source = raw.decode("utf-8", errors="replace")
        decoding_error = str(exc)
    text = docstring(source)
    record["summary"], record["body"] = (text.splitlines() or [None])[0], text.split("CATALOG_JSON_BEGIN")[0]
    # Delimiters are text lines, not the interpreted docstring content.
    begin = list(re.finditer(r"(?m)^[ \t]*CATALOG_JSON_BEGIN[ \t]*\r?$", source))
    end = list(re.finditer(r"(?m)^[ \t]*CATALOG_JSON_END[ \t]*\r?$", source))
    if not begin and not end:
        return record, []
    record["contract"] = "invalid"
    if decoding_error is not None:
        return record, [f"could not decode the header: {decoding_error}"]
    if len(begin) != 1 or len(end) != 1 or begin[0].end() >= end[0].start():
        return record, ["requires a single CATALOG_JSON_BEGIN/END pair, in that order"]
    try:
        contract = parse_json(source[begin[0].end():end[0].start()])
    except ValueError as exc:
        return record, [f"invalid CATALOG_JSON: {exc}"]
    errors = contract_errors(contract)
    if isinstance(contract, dict):
        record["metadata"] = contract
        if isinstance(contract.get("id"), str):
            record["id"] = contract["id"]
    if not errors:
        # Extra metadata is kept without overwriting inventory fields.
        record.update({key: contract[key] for key in set(REQUIRED) | set(SEARCH_FIELDS)
                       if key in contract and key not in ("path", "piece", "version")})
        record["contract"] = "valid"
    return record, errors


def source_path(source):
    """Path relative to the root; a selector/anchor/historical note is not a command."""
    return source.split(" -> ", 1)[0].split(" (", 1)[0].split("#", 1)[0].strip()


def rooted_path(root, name):
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or not name or "\\" in name:
        raise ValueError(f"path must be relative to the root: {name}")
    target = (root / path).resolve()
    if not target.is_relative_to(root):
        raise ValueError(f"path leaves the root: {name}")
    return target


def lesson_record(path, relative, known_checks):
    source = path.read_text(encoding="utf-8-sig")
    match = re.match(r"\A<!-- LESSON_JSON_BEGIN\s*\n(.*?)\nLESSON_JSON_END -->", source, re.S)
    if (match is None or source.count("LESSON_JSON_BEGIN") != 1 or source.count("LESSON_JSON_END") != 1):
        return None, ["requires a single HTML LESSON_JSON_BEGIN/END block at the start"]
    document = parse_json(match[1])
    if not isinstance(document, dict):
        return None, ["LESSON_JSON must be an object"]
    errors = [f"missing required field: {key}" for key in LESSON_REQUIRED if key not in document]
    if type(document.get("schema")) is not int or document["schema"] != 2:
        errors.append("schema must be the integer 2")
    for key in ("id", "title", "author"):
        if not isinstance(document.get(key), str) or not document[key].strip():
            errors.append(f"{key} must be non-empty text")
    if document.get("id") != path.stem or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)+", path.stem):
        errors.append("id must be a stage-subject slug equal to the file name")
    for key, choices in (("cause", ("confirmed", "hypothesis")), ("fix", ("validated", "pending")),
                         ("status", ("active", "superseded"))):
        if document.get(key) not in choices:
            errors.append(f"{key} must be one of: {', '.join(choices)}")
    for key in ("stages", "archetypes", "sources"):
        value = document.get(key)
        if not isinstance(value, list) or any(not isinstance(v, str) or not v.strip() for v in value):
            errors.append(f"{key} must be a list of non-empty texts")
        elif key == "stages" and not value:
            errors.append("stages must have at least one stage")
        elif len(set(value)) != len(value):
            errors.append(f"{key} contains duplicate values")
        elif key != "sources" and any(not re.fullmatch(r"[a-z0-9]+(?:[-_][a-z0-9]+)*", v) for v in value):
            errors.append(f"{key} must contain identifiers safe for page names")
    rule = document.get("rule")
    if rule is not None and (not isinstance(rule, str) or not re.fullmatch(r"[^#]+#[^#\s]+", rule)):
        errors.append("rule must be null or file#anchor")
    if type(document.get("recurrences")) is not int or document["recurrences"] < 0:
        errors.append("recurrences must be a non-negative integer")
    try:
        value = document.get("date")
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError()
        date.fromisoformat(value)
    except ValueError:
        errors.append("date must be a valid YYYY-MM-DD date")
    checks = document.get("checks")
    if not isinstance(checks, list) or not checks:
        errors.append("checks must be a non-empty list")
    else:
        for i, check in enumerate(checks):
            if not isinstance(check, dict) or any(k not in check for k in ("check", "scope", "cost")):
                errors.append(f"checks/{i} requires check, scope and cost")
                continue
            if not isinstance(check["check"], str) or check["check"] not in known_checks:
                errors.append(f"checks/{i}: unknown check: {check['check']}")
            if not isinstance(check["scope"], str) or not check["scope"].strip():
                errors.append(f"checks/{i}: scope must be non-empty text")
            if check["cost"] not in COSTS:
                errors.append(f"checks/{i}: cost must be one of: {', '.join(COSTS)}")
    record = {**document, "type": "lesson", "path": relative,
              "body": source[match.end():].strip(), "contract": "invalid" if errors else "valid"}
    return record, errors


def material_record(path, relative):
    document = read_json(path)
    return {"type": "material", "path": relative, "id": path.parent.name, "status": None, "contract": "valid", "stages": ["paint", "painting"],
            "title": document.get("title"), "usage": document.get("use"), "limits": document.get("not_for"),
            "body": flattened([document.get("group"), document.get("status"), document.get("note"), path.parent.parent.name])}


def recipe_record(path, relative):
    document = read_json(path)
    return {"type": "recipe", "path": relative, "id": path.stem, "status": None, "contract": "valid", "stages": ["production"],
            "title": document.get("title") or f"stages of a {path.stem.replace('_', ' ')}",
            "usage": f"python Pipeline/production/run.py init ... --recipe {path.stem}", "body": flattened(document.get("description"))}


def build(root=ROOT):
    """Every record and every problem; a bad file does not stop the others."""
    root = Path(root).resolve()
    catalog = {**{group: [] for group in GROUPS}, "problems": []}

    def problem(kind, path, message):
        catalog["problems"].append({"type": kind, "path": path, "message": message.replace(str(root), ".")})

    def each(kind, pattern, read):
        for path in sorted(root.glob(pattern), key=lambda p: p.relative_to(root).as_posix()):
            name = path.relative_to(root).as_posix()
            if path.name == "README.md":
                continue
            try:
                record, errors = read(path, name)
            except (OSError, ValueError, SyntaxError) as exc:
                problem(kind, name, str(exc))
                continue
            if record is not None:
                catalog[kind + "s"].append(record)
            for error in errors:
                problem(kind, name, error)

    def lesson(path, name):
        record, errors = lesson_record(path, name, known)
        for source in (record or {}).get("sources") or []:
            if isinstance(source, str) and "://" not in source and not rooted_path(root, source_path(source)).exists():
                errors.append(f"missing source: {source}")
        if record is not None and errors:
            record["contract"] = "invalid"
        return record, errors

    each("tool", "Pipeline/**/*.py", tool_record)
    known = {t["id"] for t in catalog["tools"] if t["contract"] == "valid"} | {"visual", "manual-measurement"}
    each("lesson", "Docs/Lessons/*.md", lesson)
    each("material", "SmartMaterials/*/*/material.json", lambda path, name: (material_record(path, name), []))
    each("recipe", "Pipeline/production/recipes/*.json", lambda path, name: (recipe_record(path, name), []))
    for group in ("tools", "lessons"):
        seen = {}
        for record in catalog[group]:
            if record["id"] is not None:
                seen.setdefault(record["id"], []).append(record)
        for name, records in sorted(seen.items()):
            if len(records) > 1:
                problem(group[:-1], records[0]["path"], f"duplicate id: {name}, also in {', '.join(r['path'] for r in records[1:])}")
                for record in records:
                    record["contract"] = "invalid"
    catalog["problems"].sort(key=lambda p: (p["type"], p["path"], p["message"]))
    return catalog


def display_status(record):
    return "no-contract" if record.get("contract") == "no-contract" else record.get("status")


def search(catalog, terms=(), *, stage=None, status=None, kind=None, history=False):
    terms = [normalize(term) for term in terms]
    results = []
    for group in GROUPS:
        for record in catalog.get(group, []):
            state = display_status(record)
            if record.get("contract") == "invalid":
                continue
            if state in ("historical", "superseded", "discontinued") and not history:
                continue
            if kind is not None and record["type"] != kind:
                continue
            if status is not None and normalize(state) != normalize(status):
                continue
            if stage is not None and normalize(stage) not in [normalize(e) for e in record.get("stages") or []]:
                continue
            haystack = normalize(" ".join(flattened(record.get(field)) for field in SEARCH_FIELDS))
            if all(term in haystack for term in terms):
                results.append(record)
    ranks = {state: i for i, state in enumerate(SEARCH_STATUSES)}
    return sorted(results, key=lambda r: (ranks.get(display_status(r), len(ranks)),
                                         r["type"], normalize(r.get("id") or ""), r["path"]))


def main(argv=None, *, root=ROOT):
    parser = argparse.ArgumentParser(description="Search of tools, lessons, materials and recipes.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build", help="counts and problems; writes nothing")
    finder = commands.add_parser("search", help="every term must occur; case and accents do not matter")
    finder.add_argument("terms", nargs="*")
    finder.add_argument("--stage")
    finder.add_argument("--status", help="declared status; no-contract selects scripts without a header")
    finder.add_argument("--type", dest="kind", choices=("tool", "lesson", "material", "recipe"))
    finder.add_argument("--history", action="store_true")
    finder.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    catalog = build(root)
    if args.command == "build":
        print("; ".join(f"{len(catalog[group])} {group}" for group in (*GROUPS, "problems")))
        for problem in catalog["problems"]:
            print(f"PROBLEM {problem['type']} {problem['path']}: {problem['message']}")
        return 1 if catalog["problems"] else 0
    results = search(catalog, args.terms, stage=args.stage, status=args.status, kind=args.kind, history=args.history)
    if args.json:
        print(json_text(results), end="")
        return 0
    for record in results:
        text = record.get("title") or record.get("summary") or record.get("usage") or ""
        print(" | ".join(flattened(value).replace("\n", " ").replace("\r", " ") for value in
                         (record["type"], display_status(record) or "-", record.get("id") or "-", record["path"], text)))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
