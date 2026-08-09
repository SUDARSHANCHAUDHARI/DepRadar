# DepRadar

Inventories declared dependency versions across all repos and flags **drift** — the same
library pinned to different versions in different repos. Offline, stdlib only.

```bash
python3 dep_radar.py            # terminal drift report
python3 dep_radar.py --html     # HTML (filter + drift-only toggle)
python3 dep_radar.py --all      # also list single-version libs
python3 dep_radar.py --root PATH
```

Sources: Gradle version catalogs (`libs.versions.toml [versions]`) and npm `package.json`
(dependencies + devDependencies). Skips `node_modules`, worktrees, hidden dirs.
