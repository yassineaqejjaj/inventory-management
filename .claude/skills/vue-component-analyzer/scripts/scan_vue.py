#!/usr/bin/env python3
"""Structural scan of Vue 3 single-file components.

Prints a JSON report of mechanical facts (sizes, v-for keys, watchers,
template function calls, duplicated functions and style rules) so the
analysis starts from evidence instead of guesses. It is regex-based on
purpose: no Node toolchain is needed, and every finding is a lead to
confirm by reading the file, not a verdict.

Usage: python scan_vue.py <dir-or-file> [more ...] [--min-dup-lines N]
"""
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

BLOCK_RE = re.compile(r"<(template|script|style)(\s[^>]*)?>(.*?)</\1>", re.S)
VFOR_RE = re.compile(r"<([\w-]+)([^>]*?)\sv-for=\"([^\"]+)\"([^>]*)>", re.S)
KEY_RE = re.compile(r":key=\"([^\"]+)\"")
# Function definitions in <script setup> / setup(): `function x(` or `const x = (...) =>`
FUNC_RE = re.compile(
    r"^[ \t]*(?:async\s+)?function\s+(\w+)\s*\(|^[ \t]*const\s+(\w+)\s*=\s*(?:async\s*)?\([^)]*\)\s*=>",
    re.M,
)
WATCH_RE = re.compile(r"\bwatch(Effect)?\s*\(")
DEEP_RE = re.compile(r"deep\s*:\s*true")
COMPUTED_RE = re.compile(r"\bcomputed\s*\(")
REF_RE = re.compile(r"\b(ref|reactive|shallowRef)\s*\(")
FETCH_RE = re.compile(r"\b(api\.\w+|fetch|axios\.\w+)\s*\(")
# Interpolations and bound attributes that call a function, e.g. {{ formatDate(x) }}
TPL_CALL_RE = re.compile(r"(?:\{\{|=\")[^}\"]*?\b([a-z]\w*)\s*\(")
TPL_BUILTINS = {"t", "$t", "emit", "$emit", "String", "Number", "Math", "parseInt", "parseFloat"}
STYLE_RULE_RE = re.compile(r"([^{}]+)\{([^{}]+)\}")


def line_of(text, idx):
    return text.count("\n", 0, idx) + 1


def blocks(src):
    out = []
    for m in BLOCK_RE.finditer(src):
        out.append({
            "kind": m.group(1),
            "attrs": (m.group(2) or "").strip(),
            "body": m.group(3),
            "start": m.start(3),
            "lines": m.group(3).count("\n"),
        })
    return out


def norm_body(code):
    code = re.sub(r"//.*", "", code)
    return re.sub(r"\s+", " ", code).strip()


def extract_function_bodies(script, offset_line):
    """Return (name, line, normalized_body, n_lines) for top-level-ish functions."""
    out = []
    for m in FUNC_RE.finditer(script):
        name = m.group(1) or m.group(2)
        brace = script.find("{", m.end())
        # Arrow functions with expression bodies: skip, too short to matter.
        if brace == -1 or script[m.end():brace].count("\n") > 1:
            continue
        depth, i = 0, brace
        while i < len(script):
            if script[i] == "{":
                depth += 1
            elif script[i] == "}":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        body = script[brace:i + 1]
        out.append((name, offset_line + line_of(script, m.start()) - 1, norm_body(body), body.count("\n") + 1))
    return out


def scan_file(path, src):
    rep = {"file": str(path), "total_lines": src.count("\n") + 1, "blocks": {}, "issues": []}
    funcs, rules = [], []
    for b in blocks(src):
        base_line = line_of(src, b["start"])
        key = b["kind"] + (" setup" if "setup" in b["attrs"] else "") + (" scoped" if "scoped" in b["attrs"] else "")
        rep["blocks"][key] = rep["blocks"].get(key, 0) + b["lines"]
        body = b["body"]
        if b["kind"] == "template":
            for m in VFOR_RE.finditer(body):
                attrs = m.group(2) + m.group(4)
                ln = base_line + line_of(body, m.start()) - 1
                k = KEY_RE.search(attrs)
                expr = m.group(3)
                idx_var = re.match(r"\(\s*\w+\s*,\s*(\w+)", expr)
                if not k:
                    rep["issues"].append({"line": ln, "type": "v-for-no-key", "detail": expr})
                elif idx_var and k.group(1).strip() == idx_var.group(1):
                    rep["issues"].append({"line": ln, "type": "v-for-index-key", "detail": expr})
                if re.search(r"\sv-if=", attrs):
                    rep["issues"].append({"line": ln, "type": "v-if-with-v-for", "detail": expr})
                if re.search(r"\b(filter|sort|map|slice)\s*\(", expr):
                    rep["issues"].append({"line": ln, "type": "v-for-inline-transform", "detail": expr})
            calls = defaultdict(int)
            for m in TPL_CALL_RE.finditer(body):
                if m.group(1) not in TPL_BUILTINS:
                    calls[m.group(1)] += 1
            if calls:
                rep["template_calls"] = dict(sorted(calls.items(), key=lambda kv: -kv[1]))
        elif b["kind"] == "script":
            rep["counts"] = {
                "ref/reactive": len(REF_RE.findall(body)),
                "computed": len(COMPUTED_RE.findall(body)),
                "watch": len(WATCH_RE.findall(body)),
                "deep_watch": len(DEEP_RE.findall(body)),
                "api_calls": len(FETCH_RE.findall(body)),
            }
            if "setup" not in b["attrs"] and re.search(r"\bdata\s*\(\s*\)", body):
                rep["issues"].append({"line": base_line, "type": "options-api", "detail": "data() found"})
            for m in re.finditer(r"addEventListener|setInterval|setTimeout", body):
                rep.setdefault("side_effects", []).append({"line": base_line + line_of(body, m.start()) - 1, "call": m.group(0)})
            if rep.get("side_effects") and not re.search(r"onUnmounted|onBeforeUnmount", body):
                rep["issues"].append({"line": base_line, "type": "side-effect-without-cleanup",
                                      "detail": "listener/timer registered, no onUnmounted/onBeforeUnmount"})
            funcs = extract_function_bodies(body, base_line)
        elif b["kind"] == "style":
            for m in STYLE_RULE_RE.finditer(body):
                decl = norm_body(m.group(2))
                if decl.count(";") >= 3:
                    rules.append((m.group(1).strip(), base_line + line_of(body, m.start()) - 1, decl))
    return rep, funcs, rules


def main(argv):
    min_dup = 6
    if "--min-dup-lines" in argv:
        i = argv.index("--min-dup-lines")
        min_dup = int(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    targets = argv or ["."]
    files = []
    for t in targets:
        p = Path(t)
        files += [p] if p.is_file() else sorted(q for q in p.rglob("*.vue") if "node_modules" not in q.parts)

    reports = []
    func_index, rule_index, name_index = defaultdict(list), defaultdict(list), defaultdict(list)
    for f in files:
        rep, funcs, rules = scan_file(f, f.read_text(encoding="utf-8", errors="replace"))
        reports.append(rep)
        for name, ln, body, n in funcs:
            entry = {"file": str(f), "line": ln, "name": name, "lines": n}
            name_index[name].append(entry)
            if n >= min_dup:
                func_index[hashlib.sha1(body.encode()).hexdigest()].append(entry)
        for sel, ln, decl in rules:
            rule_index[hashlib.sha1(decl.encode()).hexdigest()].append({"file": str(f), "line": ln, "selector": sel})

    out = {
        "files_scanned": len(files),
        "largest": sorted(({"file": r["file"], "lines": r["total_lines"]} for r in reports), key=lambda x: -x["lines"])[:10],
        "files": reports,
        "duplicate_functions": [g for g in func_index.values() if len({x["file"] for x in g}) > 1],
        # Same name in several files often means copy-paste whose bodies have since drifted apart,
        # which the exact-body hash above cannot catch.
        "same_name_functions": {k: v for k, v in sorted(name_index.items())
                                if len({x["file"] for x in v}) > 1},
        "duplicate_style_rules": [g for g in rule_index.values() if len({x["file"] for x in g}) > 1],
    }
    json.dump(out, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main(sys.argv[1:])
