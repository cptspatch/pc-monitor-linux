"""Alert temperatures for this PC's CPU and GPU: [warning, critical] in °C.

Shared by both editions (the Windows build copies this file from the Linux repo).
alerts.py and the page both use the result, through /api/static "limits" (see API.md).
"""
import re


def cpu_tjmax(model, reported=None):
    """Highest safe CPU temperature (°C). Intel CPUs report theirs (pass it as reported);
    for AMD Ryzen it depends on the model."""
    if reported and 70 <= reported <= 115:
        return reported
    if re.search(r"\b7\d{3}X3D", model):
        return 89
    if "Ryzen" in model and re.search(r"\b5\d{3}(X3D|X|G|GE|GT)?\b", model):
        return 90
    return 95


def limits_for(cpu_model, cpu_tjmax_reported=None, gpu_vendor=None, gpu_integrated=False,
               gpu_has_hotspot=False, hotspot_crit=None):
    """CPU: 9 and 2 degrees below TjMax (7800X3D: 89 -> 80/87).
    GPU: GeForce 78/83 (it lowers its clocks from about 83 °C); Radeon edge 80/88;
    graphics built into the CPU: the CPU's limits. Radeon hot spot: 10 and 3 below the
    point where it slows down (110 -> 100/107)."""
    tj = cpu_tjmax(cpu_model, cpu_tjmax_reported)
    cpu = [round(tj - 9), round(tj - 2)]
    if gpu_vendor == "amd" and gpu_integrated:
        gpu_temp = cpu
    elif gpu_vendor == "amd":
        gpu_temp = [80, 88]
    else:
        gpu_temp = [78, 83]
    hot = crit = None
    if gpu_has_hotspot:
        crit = hotspot_crit if hotspot_crit and 90 <= hotspot_crit <= 125 else 110
        hot = [round(crit - 10), round(crit - 3)]
    return {"cpu_temp": cpu, "gpu_temp": gpu_temp, "hotspot": hot, "hotspot_crit": crit}
