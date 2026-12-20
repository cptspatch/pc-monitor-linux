"""GPU readers: NVIDIA through NVML, AMD Radeon through the amdgpu driver's sysfs files.

pick() finds the GPUs in this PC and returns the one to show: a graphics card before
graphics built into the CPU, and the one with the most VRAM among those. The settings
key "gpu" can choose instead: "nvidia", "amd", "card0"... or an amdgpu device folder.

Every reader's read() returns the same keys (None when that GPU doesn't report it):
util, mem_util, temp, hotspot, vram_used_gb, clock_core, clock_mem, power_w,
power_limit_w, fan, pstate, throttle (a list on NVIDIA; None on AMD, whose driver
has no simple throttle reasons), asleep.
"""
import glob
import os
from pathlib import Path

try:
    import pynvml
except ImportError:   # dashboard still works without NVIDIA support
    pynvml = None

DRM = "/sys/class/drm"


def _read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def _int(path):
    try:
        return int(Path(path).read_text())
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- NVIDIA
THROTTLE_NAMES = {}
if pynvml:
    THROTTLE_NAMES = {
        pynvml.nvmlClocksEventReasonSwPowerCap: "Power limit",
        pynvml.nvmlClocksEventReasonHwSlowdown: "HW slowdown",
        pynvml.nvmlClocksEventReasonSwThermalSlowdown: "Thermal (SW)",
        pynvml.nvmlClocksEventReasonHwThermalSlowdown: "Thermal (HW)",
        pynvml.nvmlClocksEventReasonHwPowerBrakeSlowdown: "Power brake",
        pynvml.nvmlClocksEventReasonSyncBoost: "Sync boost",
        pynvml.nvmlClocksEventReasonApplicationsClocksSetting: "App clocks",
        pynvml.nvmlClocksEventReasonDisplayClockSetting: "Display clock",
    }


class NvidiaGpu:
    vendor = "nvidia"
    integrated = False

    def __init__(self, index=0):
        self.h = pynvml.nvmlDeviceGetHandleByIndex(index)   # raises NVMLError
        mem = pynvml.nvmlDeviceGetMemoryInfo(self.h)
        self.vram_total = mem.total
        self.card = f"nvidia:{index}"
        self.static = {
            "name": pynvml.nvmlDeviceGetName(self.h),
            "vendor": "nvidia",
            "integrated": False,
            "driver": pynvml.nvmlSystemGetDriverVersion(),
            "vram_total_gb": round(mem.total / 2**30, 2),
            "has_hotspot": False,
            "has_throttle": True,
        }

    def _try(self, fn, *a):
        try:
            return fn(self.h, *a)
        except pynvml.NVMLError:
            return None

    def read(self):
        n = pynvml
        util = self._try(n.nvmlDeviceGetUtilizationRates)
        mem = self._try(n.nvmlDeviceGetMemoryInfo)
        power = self._try(n.nvmlDeviceGetPowerUsage)
        limit = self._try(n.nvmlDeviceGetEnforcedPowerLimit)
        reasons = self._try(n.nvmlDeviceGetCurrentClocksEventReasons) or 0
        return {
            "util": util.gpu if util else None,
            "mem_util": util.memory if util else None,
            "temp": self._try(n.nvmlDeviceGetTemperature, n.NVML_TEMPERATURE_GPU),
            "hotspot": None,
            "vram_used_gb": round(mem.used / 2**30, 2) if mem else None,
            "clock_core": self._try(n.nvmlDeviceGetClockInfo, n.NVML_CLOCK_GRAPHICS),
            "clock_mem": self._try(n.nvmlDeviceGetClockInfo, n.NVML_CLOCK_MEM),
            "power_w": round(power / 1000, 1) if power is not None else None,
            "power_limit_w": round(limit / 1000) if limit is not None else None,
            "fan": self._try(n.nvmlDeviceGetFanSpeed),
            "pstate": self._try(n.nvmlDeviceGetPerformanceState),
            "throttle": [name for bit, name in THROTTLE_NAMES.items() if reasons & bit],
            "asleep": False,
        }


def nvidia_gpus():
    if not pynvml:
        return []
    try:
        pynvml.nvmlInit()
        count = pynvml.nvmlDeviceGetCount()
    except pynvml.NVMLError:   # no NVIDIA driver (or the open nouveau driver)
        return []
    out = []
    for i in range(count):
        try:
            out.append(NvidiaGpu(i))
        except pynvml.NVMLError:
            pass
    return out


# ---------------------------------------------------------------- AMD
def amd_name(dev):
    """Marketing name, e.g. "AMD Radeon RX 7900 XTX", from libdrm's amdgpu.ids
    (exact revision first, then any revision of the chip), else from pci.ids."""
    device = (_read(dev / "device") or "")[2:].upper()
    revision = (_read(dev / "revision") or "")[2:].upper()
    for ids in ("/usr/share/libdrm/amdgpu.ids", "/usr/share/hwdata/pci.ids.d/amdgpu.ids"):
        try:
            lines = Path(ids).read_text(errors="replace").splitlines()
        except OSError:
            continue
        rows = [[p.strip() for p in ln.split(",", 2)] for ln in lines
                if ln[:1] not in ("#", "") and ln.count(",") >= 2]
        for want_rev in (True, False):
            for r in rows:
                if r[0].upper() == device and (not want_rev or r[1].upper() == revision):
                    return r[2]
    for ids in ("/usr/share/hwdata/pci.ids", "/usr/share/misc/pci.ids", "/usr/share/pci.ids"):
        try:
            with open(ids, errors="replace") as f:
                in_amd = False
                for ln in f:
                    if not ln.startswith("\t"):
                        in_amd = ln.startswith("1002 ")
                    elif in_amd and ln[1:5].upper() == device:
                        name = ln[5:].strip()
                        if "[" in name and name.endswith("]"):   # "Navi 31 [Radeon RX 7900 XT/...]"
                            name = name[name.index("[") + 1:-1]
                        return "AMD " + name
        except OSError:
            continue
    return "AMD Radeon GPU"


class AmdGpu:
    vendor = "amd"

    def __init__(self, dev):
        self.dev = Path(dev)
        self.card = self.dev.parent.name if self.dev.name == "device" else str(self.dev)
        hw = sorted(self.dev.glob("hwmon/hwmon*"))
        self.hw = hw[0] if hw else None
        temps = {}
        if self.hw:
            for lbl in self.hw.glob("temp*_label"):
                temps[_read(lbl)] = Path(str(lbl).replace("_label", "_input"))
        self.temp_edge = temps.get("edge")
        self.temp_junction = temps.get("junction")
        h = self.hw or Path("/nonexistent")
        self.power_file = next((p for p in (h / "power1_average", h / "power1_input") if p.exists()), None)
        self.power_cap = h / "power1_cap"
        self.pwm = h / "pwm1" if (h / "pwm1").exists() else None
        self.pwm_max = _int(h / "pwm1_max") or 255
        self.fan_rpm, self.fan_max = h / "fan1_input", _int(h / "fan1_max")
        freqs = {_read(f): Path(str(f).replace("_label", "_input")) for f in h.glob("freq*_label")}
        self.sclk, self.mclk = freqs.get("sclk"), freqs.get("mclk")
        self.vram_total = _int(self.dev / "mem_info_vram_total") or 0
        self.integrated = self._is_integrated()
        if self.integrated:   # games use the small carve-out plus shared system RAM (GTT)
            self.vram_total += _int(self.dev / "mem_info_gtt_total") or 0
        self.static = {
            "name": amd_name(self.dev),
            "vendor": "amd",
            "integrated": self.integrated,
            "driver": "amdgpu (Linux " + os.uname().release + ")",
            "vram_total_gb": round(self.vram_total / 2**30, 2),
            "has_hotspot": self.temp_junction is not None,
            "has_throttle": False,
            "power_is_chip": self.integrated,   # built-in graphics report the whole chip's power
        }

    def _is_integrated(self):
        # gpu_metrics format 2.x is the APU layout; graphics cards use 1.x
        try:
            with open(self.dev / "gpu_metrics", "rb") as f:
                head = f.read(4)
            if len(head) == 4:
                return head[2] == 2
        except OSError:
            pass
        return not self.power_cap.exists() and self.vram_total < 2 * 2**30

    def read(self):
        # a sleeping graphics card (laptops) would be woken up by reading its sensors
        if _read(self.dev / "power/runtime_status") == "suspended":
            return {"util": 0, "mem_util": None, "temp": None, "hotspot": None, "vram_used_gb": None,
                    "clock_core": None, "clock_mem": None, "power_w": None, "power_limit_w": None,
                    "fan": None, "pstate": None, "throttle": None, "asleep": True}
        vram = _int(self.dev / "mem_info_vram_used")
        if vram is not None and self.integrated:
            vram += _int(self.dev / "mem_info_gtt_used") or 0
        power = _int(self.power_file) if self.power_file else None
        cap = _int(self.power_cap)
        fan = None
        p = _int(self.pwm) if self.pwm else None
        if p is not None:
            fan = round(p / self.pwm_max * 100)
        elif self.fan_max:   # some cards only report RPM
            rpm = _int(self.fan_rpm)
            fan = round(rpm / self.fan_max * 100) if rpm is not None else None
        sclk = _int(self.sclk) if self.sclk else None
        mclk = _int(self.mclk) if self.mclk else None
        edge = _int(self.temp_edge) if self.temp_edge else None
        junction = _int(self.temp_junction) if self.temp_junction else None
        return {
            "util": _int(self.dev / "gpu_busy_percent"),
            "mem_util": _int(self.dev / "mem_busy_percent"),
            "temp": round(edge / 1000, 1) if edge is not None else None,
            "hotspot": round(junction / 1000, 1) if junction is not None else None,
            "vram_used_gb": round(vram / 2**30, 2) if vram is not None else None,
            "clock_core": round(sclk / 1e6) if sclk else None,
            "clock_mem": round(mclk / 1e6) if mclk else None,
            "power_w": round(power / 1e6, 1) if power is not None else None,
            "power_limit_w": round(cap / 1e6) if cap else None,
            "fan": fan,
            "pstate": None,
            "throttle": None,
            "asleep": False,
        }


def amd_gpus(drm=DRM):
    out = []
    for card in sorted(glob.glob(f"{drm}/card[0-9]*")):
        if "-" in os.path.basename(card):   # connectors such as card0-DP-1
            continue
        dev = Path(card) / "device"
        if os.path.basename(os.path.realpath(dev / "driver")) == "amdgpu":
            out.append(AmdGpu(dev))
    return out


# ---------------------------------------------------------------- choice
def pick(pref="auto"):
    """The GPU to show, or None. pref: auto, nvidia, amd, cardN, or an amdgpu device folder."""
    pref = (pref or "auto").strip()
    if os.path.isdir(pref):   # e.g. a copy of a card's sysfs folder, for testing
        return AmdGpu(pref)
    found = nvidia_gpus() + amd_gpus()
    if pref in ("nvidia", "amd"):
        found = [g for g in found if g.vendor == pref] or found
    elif pref != "auto":
        found = [g for g in found if g.card == pref] or found
    if not found:
        return None
    best = max(found, key=lambda g: (not g.integrated, g.vram_total))
    if best.vendor != "nvidia" and pynvml:
        try:
            pynvml.nvmlShutdown()
        except pynvml.NVMLError:
            pass
    return best
