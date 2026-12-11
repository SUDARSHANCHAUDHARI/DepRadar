#!/usr/bin/env python3
"""
dep_radar.py — DepRadar (SudarshanTechLabs)

Inventories declared dependency versions across all repos and flags DRIFT — the same
library pinned to different versions in different repos (the real portfolio-maintenance
pain). Offline, stdlib only.

Sources:
  Gradle version catalogs  (*/gradle/libs.versions.toml  [versions] block)
  npm                      (package.json dependencies + devDependencies)

Usage:
  python3 dep_radar.py                 # terminal: drift report
  python3 dep_radar.py --html
  python3 dep_radar.py --all           # include libs with a single version too
  python3 dep_radar.py --root PATH
"""
import os
import re
import sys
import json
import argparse
import subprocess
from pathlib import Path
from collections import defaultdict
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = Path.home() / "SUDARSHAN_CODE" / "sudarshan_repos"
PRUNE = {"node_modules", "build", ".gradle", "DerivedData", "graphify-out",
         "Pods", ".venv", "venv", "dist", ".next", "vendor"}

W, B, DIM, G, Y, R, CY = "\033[0m", "\033[1m", "\033[90m", "\033[32m", "\033[33m", "\033[31m", "\033[36m"
CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def clean(s: str) -> str:
    """Strip control chars (ANSI escapes) from scanned names before printing."""
    return CTRL.sub("", s)


def json_for_script(obj) -> str:
    """JSON safe to embed inside <script>: no </script> breakout from scanned data."""
    return (json.dumps(obj).replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("&", "\\u0026"))


def repo_of(path: Path, root: Path) -> str:
    p = path
    while p != root and p.parent != p:
        if (p / ".git").exists():
            return str(p.relative_to(root)) if str(p).startswith(str(root)) else p.name
        p = p.parent
    return str(path.parent.relative_to(root)) if str(path).startswith(str(root)) else path.parent.name


def walk_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in PRUNE
                       and d not in (".worktrees", ".claude") and not d.startswith(".git")]
        for fn in filenames:
            yield Path(dirpath) / fn


def parse_toml_versions(fp: Path) -> dict:
    out = {}
    try:
        text = fp.read_text(errors="ignore")
    except OSError:
        return out
    m = re.search(r'\[versions\](.*?)(\n\[|\Z)', text, re.S)
    if not m:
        return out
    for line in m.group(1).splitlines():
        mm = re.match(r'\s*([A-Za-z0-9_\-]+)\s*=\s*"([^"]+)"', line)
        if mm:
            out[f"gradle:{mm.group(1)}"] = mm.group(2)
    return out


def parse_package_json(fp: Path) -> dict:
    out = {}
    try:
        data = json.loads(fp.read_text(errors="ignore"))
    except (OSError, json.JSONDecodeError):
        return out
    if not isinstance(data, dict):
        return out
    for section in ("dependencies", "devDependencies"):
        deps = data.get(section, {})
        if isinstance(deps, dict):
            for name, ver in deps.items():
                if isinstance(ver, str):
                    out[f"npm:{name}"] = ver.lstrip("^~")
    return out


def collect(root: Path) -> dict:
    # lib -> {version -> set(repos)}
    libs = defaultdict(lambda: defaultdict(set))
    for fp in walk_files(root):
        if fp.name == "libs.versions.toml":
            parsed = parse_toml_versions(fp)
        elif fp.name == "package.json":
            parsed = parse_package_json(fp)
        else:
            continue
        repo = repo_of(fp, root)
        for lib, ver in parsed.items():
            libs[lib][ver].add(repo)
    return libs


def render_term(libs: dict, show_all: bool):
    drift = {k: v for k, v in libs.items() if len(v) > 1}
    single = len(libs) - len(drift)
    print(f"\n{B}  DepRadar — {len(libs)} libraries, {len(drift)} with version drift{W}")
    print(f"  {DIM}{single} pinned to a single version across the portfolio{W}\n")
    items = sorted(drift.items(), key=lambda x: (-len(x[1]), x[0]))
    for lib, vers in items:
        n = len(vers)
        col = R if n >= 4 else Y
        print(f"  {col}{clean(lib):<40}{W} {n} versions")
        for ver, repos in sorted(vers.items(), key=lambda x: -len(x[1])):
            print(f"      {clean(ver):<16} {DIM}{len(repos)} repo(s): "
                  f"{clean(', '.join(sorted(repos)[:3]))}"
                  f"{'…' if len(repos) > 3 else ''}{W}")
    if show_all:
        print(f"\n{B}  SINGLE-VERSION LIBS{W}")
        for lib, vers in sorted(libs.items()):
            if len(vers) == 1:
                ver = next(iter(vers))
                print(f"  {clean(lib):<40} {clean(ver)}")
    print()


def render_html(libs: dict, root: Path, open_after: bool = True):
    rows = []
    for lib, vers in libs.items():
        rows.append({"lib": lib, "count": len(vers),
                     "versions": [{"v": v, "repos": sorted(r)} for v, r in
                                  sorted(vers.items(), key=lambda x: -len(x[1]))]})
    rows.sort(key=lambda x: -x["count"])
    gen = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out = HERE / "dep-report.html"
    out.write_text("""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0"><title>DepRadar</title><style>
*{box-sizing:border-box;margin:0;padding:0}body{background:#0d0d0d;color:#e0e0e0;font-family:-apple-system,BlinkMacSystemFont,sans-serif;font-size:13px}
.header{background:#161616;border-bottom:1px solid #252525;padding:18px 28px}.header h1{font-size:18px;color:#fff}
.header .sub{font-size:12px;color:#666;margin-top:3px}.controls{margin-top:12px}
input{background:#1a1a1a;border:1px solid #2a2a2a;color:#e0e0e0;border-radius:8px;padding:8px 12px;width:280px}
.main{padding:16px 28px;max-width:1000px}
.lib{background:#161616;border:1px solid #222;border-radius:10px;padding:12px 16px;margin-bottom:10px}
.lib-top{display:flex;align-items:center;gap:10px}
.lname{font-weight:600;color:#ddd}.badge{margin-left:auto;font-size:11px;font-weight:700;padding:2px 8px;border-radius:5px}
.b1{background:#1e3a2e;color:#4ade80}.b2{background:#78350f;color:#fcd34d}.b4{background:#7f1d1d;color:#fca5a5}
.ver{display:flex;gap:10px;padding:5px 0 0 4px;font-size:12px}.vn{color:#93c5fd;width:150px;flex-shrink:0}.vr{color:#777}
</style></head><body>
<div class="header"><h1>DepRadar</h1><div class="sub">""" + f"{len(libs)} libraries · {gen}" + """</div>
<div class="controls"><input id="q" placeholder="Filter library…" oninput="render()"><label style="margin-left:12px;color:#888"><input type="checkbox" id="drift" checked onchange="render()"> drift only</label></div></div>
<div class="main" id="list"></div>
<script>
const DATA=""" + json_for_script(rows) + """;
function esc(s){const d=document.createElement('div');d.textContent=s;return d.innerHTML}
function render(){
const q=document.getElementById('q').value.toLowerCase();const driftOnly=document.getElementById('drift').checked;
let rows=DATA.filter(r=>r.lib.toLowerCase().includes(q)&&(!driftOnly||r.count>1));
document.getElementById('list').innerHTML=rows.map(r=>{
const bc=r.count>=4?'b4':r.count>1?'b2':'b1';
return `<div class="lib"><div class="lib-top"><span class="lname">${esc(r.lib)}</span><span class="badge ${bc}">${r.count} version${r.count>1?'s':''}</span></div>
${r.versions.map(v=>`<div class="ver"><span class="vn">${esc(v.v)}</span><span class="vr">${v.repos.length} repo(s): ${esc(v.repos.slice(0,4).join(', '))}${v.repos.length>4?'…':''}</span></div>`).join('')}</div>`;
}).join('')||'<div style="color:#444;text-align:center;padding:40px">No matches.</div>';
}
render();
</script>
<footer style="text-align:center;color:#555;font-size:11px;padding:20px 28px;border-top:1px solid #222;margin-top:12px">DepRadar v1.0 · Sudarshan Chaudhari · SudarshanTechLabs · © 2026 SudarshanTechLabs. All rights reserved. · <a href="mailto:sunny.sudarshan@gmail.com" style="color:#7c9cff">sunny.sudarshan@gmail.com</a></footer>
</body></html>""", encoding="utf-8")
    print(f"  wrote {out}  ({out.stat().st_size // 1024}KB, {len(libs)} libs)")
    if open_after:
        subprocess.run(["open", str(out)], check=False)


def main():
    if "--about" in sys.argv:
        print("\n  DepRadar v1.0\n  Author:  Sudarshan Chaudhari\n  Company: SudarshanTechLabs\n"
              "  © 2026 SudarshanTechLabs. All rights reserved.\n  sunny.sudarshan@gmail.com\n")
        return
    ap = argparse.ArgumentParser(description="DepRadar — dependency version drift")
    ap.add_argument("--html", action="store_true")
    ap.add_argument("--all", action="store_true", help="also list single-version libs (terminal)")
    ap.add_argument("--root", default=str(DEFAULT_ROOT))
    ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()
    libs = collect(Path(a.root))
    if a.html:
        render_html(libs, Path(a.root), open_after=not a.no_open)
    else:
        render_term(libs, a.all)


if __name__ == "__main__":
    main()
