r"""Viewing the dashboard from a phone or tablet on the same Wi-Fi.

Shared by both editions (the Windows build copies this file from the Linux repo).
On/off switch:
  Linux:   ~/.config/pc-monitor/settings.json {"phone_access": true}, set by the installer.
           On by default (no file = on).
  Windows: HKLM\SOFTWARE\PC Monitor\PhoneAccess (1/0), set by the installer's checkbox,
           which also adds the firewall rule. Missing (no installer, e.g. testing): off.
When it's on, the app serves the page on all network interfaces instead of only on this
PC, and the dashboard's Phone button shows the address as a QR code to scan.
"""
import ipaddress
import os
import socket

import psutil

WINDOWS = os.name == "nt"
REG_KEY = r"SOFTWARE\PC Monitor"
REG_VALUE = "PhoneAccess"
# virtual interfaces for containers, VMs and VPNs: a phone can't reach these addresses
SKIP_IFACES = ("docker", "virbr", "veth", "br-", "lo", "vEthernet", "VirtualBox", "VMware", "Tailscale", "ZeroTier")

# shown in the Phone dialog when phone viewing is off (HTML)
HOW_TO_ENABLE = (
    "To turn it on, run <b>PC-Monitor-Setup.exe</b> again and tick "
    "<b>“Let me view PC Monitor on my phone”</b>. Your settings are kept."
    if WINDOWS else
    "To turn it on, run the PC Monitor installer again and answer <b>Yes</b> to "
    "“Allow phone viewing?”. Your settings are kept."
)


def enabled():
    """The user's choice, from the installer."""
    if WINDOWS:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, REG_KEY) as k:
                return bool(winreg.QueryValueEx(k, REG_VALUE)[0])
        except OSError:
            return False
    import settings
    return bool(settings.load().get("phone_access", True))


def _usable(ip):
    try:
        a = ipaddress.IPv4Address(ip)
    except ValueError:
        return False
    return a.is_private and not a.is_loopback and not a.is_link_local


def lan_addresses():
    """This PC's home-network IPv4 addresses, the one with the default route first."""
    found = []
    try:   # no packet is sent: connect() on UDP only picks the outgoing interface
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            ip = s.getsockname()[0]
            if _usable(ip):
                found.append(ip)
    except OSError:
        pass
    try:
        stats = psutil.net_if_stats()
        for name, addrs in psutil.net_if_addrs().items():
            if name.startswith(SKIP_IFACES) or (name in stats and not stats[name].isup):
                continue
            for a in addrs:
                if a.family == socket.AF_INET and _usable(a.address) and a.address not in found:
                    found.append(a.address)
    except (OSError, psutil.Error):
        pass
    return found


def qr_svg(text):
    """QR code as an inline SVG: black on white with the standard quiet zone, so
    phone cameras read it in any dashboard theme. None if segno isn't installed."""
    try:
        import segno
    except ImportError:
        return None
    return segno.make(text, error="m").svg_inline(border=4, dark="#000", light="#fff", omitsize=True)   # viewBox only: CSS sizes it


def info(bound_host, port):
    """What the Phone button shows. bound_host is the address the server listens on."""
    if bound_host in ("127.0.0.1", "localhost"):
        # setting on, but this server was started for this PC only (e.g. plain ./run.sh)
        return {"enabled": False, "reason": "local-server" if enabled() else "off",
                "how_to_enable": HOW_TO_ENABLE}
    addrs = lan_addresses()
    if not addrs:
        return {"enabled": True, "reason": "no-network", "urls": []}
    urls = [f"http://{ip}:{port}/" for ip in addrs]
    out = {"enabled": True, "reason": "", "urls": urls}
    qr = qr_svg(urls[0])
    if qr:
        out["qr"] = qr
    return out
