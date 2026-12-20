"""Read MangoHud's per-frame CSV logs while a game runs.

MangoHud (with output_folder + autostart_log set) writes one CSV per game launch:
    <game>_<YYYY-MM-DD_HH-MM-SS>.csv
    line 1-2: system info header + values, line 3: column names,
    then one row per frame: fps, frametime (ms), ..., elapsed (ns since log start).
The file grows live, so we tail it once a second and keep a frametime histogram
for cheap percentile (1% / 0.1% low) maths over the whole game session.
"""
import os
import re
import time
from pathlib import Path

NAME_RE = re.compile(r"^(?P<game>.+)_(?P<ts>\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2})(?P<summary>_summary)?\.csv$")
ACTIVE_SECS = 3          # file written within this many seconds = game running
BIN_MS = 0.05            # histogram resolution
MAX_MS = 250.0           # anything slower lands in the last bin
NBINS = int(MAX_MS / BIN_MS) + 1
MAX_CATCHUP = 64 << 20   # parse at most 64 MB when joining a running game


class MangoTail:
    def __init__(self, folder: Path):
        self.folder = folder
        self.path = None
        self._reset(None)
        self.last_game = None   # summary of the most recent finished game

    def _reset(self, path):
        self.path = path
        self.pos = 0
        self.buf = b""
        self.lines_seen = 0
        self.fps_col = 0
        self.ft_col = 1
        self.hist = [0] * NBINS
        self.frames = 0
        self.ft_sum = 0.0
        self.worst = 0.0
        self.game = None
        self.started = None
        if path:
            m = NAME_RE.match(path.name)
            self.game = m["game"] if m else path.stem
            try:
                self.started = time.mktime(time.strptime(m["ts"], "%Y-%m-%d_%H-%M-%S")) if m else None
            except ValueError:
                self.started = None
            size = path.stat().st_size
            if size > MAX_CATCHUP:   # very long session already running: skip to recent data
                self.pos = size - MAX_CATCHUP
                self.lines_seen = 3   # header already passed
                self.buf = b"\0"       # drop the partial first line

    def _newest_log(self):
        best, best_m = None, 0.0
        try:
            with os.scandir(self.folder) as it:
                for e in it:
                    if not e.name.endswith(".csv") or e.name.endswith("_summary.csv"):
                        continue
                    m = e.stat().st_mtime
                    if m > best_m:
                        best, best_m = Path(e.path), m
        except OSError:
            return None, 0.0
        return best, best_m

    def _percentile_ms(self, frac):
        """Frametime that the slowest `frac` of frames are at or above."""
        if not self.frames:
            return None
        target = self.frames * frac
        acc = 0
        for i in range(NBINS - 1, -1, -1):
            acc += self.hist[i]
            if acc >= target:
                return (i + 0.5) * BIN_MS
        return None

    def _session_summary(self):
        p99, p999 = self._percentile_ms(0.01), self._percentile_ms(0.001)
        return {
            "game": self.game,
            "started": self.started,
            "frames": self.frames,
            "avg_fps": round(self.frames / self.ft_sum * 1000, 1) if self.ft_sum else None,
            "low1_fps": round(1000 / p99, 1) if p99 else None,
            "low01_fps": round(1000 / p999, 1) if p999 else None,
            "worst_ms": round(self.worst, 1) if self.frames else None,
        }

    def poll(self):
        """Read whatever was appended since last call. Returns this second's stats."""
        now = time.time()
        newest, mtime = self._newest_log()
        active = newest is not None and now - mtime < ACTIVE_SECS

        if active and newest != self.path:
            if self.path and self.frames:
                self.last_game = {**self._session_summary(), "ended": now}
            self._reset(newest)
        elif not active and self.path:
            if self.frames:
                ended = mtime if newest == self.path else now   # log may have been deleted
                self.last_game = {**self._session_summary(), "ended": ended}
            self._reset(None)

        sec_frames, sec_ft, sec_max = 0, 0.0, 0.0
        if self.path:
            try:
                with open(self.path, "rb") as f:
                    f.seek(self.pos)
                    data = f.read()
                    self.pos = f.tell()
            except OSError:
                data = b""
            if self.buf == b"\0":   # resuming mid-file: discard partial line
                nl = data.find(b"\n")
                data = data[nl + 1:] if nl >= 0 else b""
                self.buf = b""
            data = self.buf + data
            lines = data.split(b"\n")
            self.buf = lines.pop()   # incomplete last line (or b"")
            for line in lines:
                self.lines_seen += 1
                if self.lines_seen <= 3:
                    if line.startswith(b"fps,"):
                        cols = line.decode(errors="replace").strip().split(",")
                        self.fps_col = cols.index("fps") if "fps" in cols else 0
                        self.ft_col = cols.index("frametime") if "frametime" in cols else 1
                    continue
                parts = line.split(b",")
                try:
                    ft = float(parts[self.ft_col])
                except (IndexError, ValueError):
                    continue
                if ft <= 0:
                    continue
                sec_frames += 1
                sec_ft += ft
                if ft > sec_max:
                    sec_max = ft
                self.hist[min(NBINS - 1, int(ft / BIN_MS))] += 1
            self.frames += sec_frames
            self.ft_sum += sec_ft
            self.worst = max(self.worst, sec_max)

        out = {"active": bool(self.path), "last_game": self.last_game}
        if self.path:
            out.update(self._session_summary())
            out.update({
                "fps": round(sec_frames / sec_ft * 1000, 1) if sec_ft else None,
                "ft_avg": round(sec_ft / sec_frames, 2) if sec_frames else None,
                "ft_max": round(sec_max, 2) if sec_frames else None,
            })
        return out


def prune_logs(folder: Path, keep_days: float):
    """Delete MangoHud logs older than keep_days from the dedicated log folder."""
    if keep_days <= 0:
        return 0
    cutoff = time.time() - keep_days * 86400
    removed = 0
    try:
        with os.scandir(folder) as it:
            for e in it:
                if e.is_file() and NAME_RE.match(e.name) and e.stat().st_mtime < cutoff:
                    try:
                        os.unlink(e.path)
                        removed += 1
                    except OSError:
                        pass
    except OSError:
        pass
    return removed


def folder_size_mb(folder: Path):
    total = 0
    try:
        with os.scandir(folder) as it:
            for e in it:
                if e.is_file():
                    total += e.stat().st_size
    except OSError:
        return None
    return round(total / 2**20, 1)
