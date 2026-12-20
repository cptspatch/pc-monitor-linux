# PC Monitor for Linux: notes for Claude

This is the **main edition**. The Windows edition (`../pc-dashboard-windows`,
github.com/cptspatch/pc-monitor-windows) is built to match it.

## Shared files: edit them here, never in the Windows project

`static/index.html`, `static/companion.png`, `alerts.py`, `limits.py`, `phone.py`.
The Windows build copies them from a tagged release of this repo (`LINUX_VER` in its
`build.sh`).

- The page must not check the operating system. Anything that differs between PCs or
  editions comes from the data service as data: a field in `/api/static` (such as
  `has_cpu_power`, `gpu.has_hotspot`, `swap_label`) or in the samples. Document every
  new field in `API.md` and in `tools/check_api.py`.
- Shared Python files must run on Windows too: no Linux-only imports at the top
  (`phone.py` imports `settings` only on Linux, and `winreg` only on Windows).
- When a change needs data the Windows service doesn't send yet, add a "Windows:" line
  under the release in `CHANGELOG.md`.

## Checking a change

- `python3 tools/check_api.py http://localhost:PORT` against a running `server.py`.
- Test window next to the user's own PC Monitor: set `PCM_APP_ID=local.PCMonitorTest`,
  otherwise the app only raises their window (single instance).
- Measure CPU/RAM after changes to sampling or drawing (low overhead matters).
- After a release: bump `APP_VER` in `build.sh`, `./build.sh`, add to `CHANGELOG.md`.
  Only commit, push or release when the user asks.
