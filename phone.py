"""Viewing the dashboard from a phone or tablet on the same Wi-Fi.

On/off switch: ~/.config/pc-monitor/settings.json  {"phone_access": true}
On by default (no file = on). When it's on, app.py starts the server on all network
interfaces instead of only on this PC, and the dashboard's Phone button shows the
address as a QR code to scan with the phone's camera.
"""
import ipaddress
import socket

import psutil

import settings

# virtual interfaces for containers/VMs: a phone can't reach these addresses
SKIP_IFACES = ("docker", "virbr", "veth", "br-", "lo")


def enabled():
    """The user's choice in settings.json. Missing file or key: on."""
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
        return {"enabled": False, "reason": "local-server" if enabled() else "off"}
    addrs = lan_addresses()
    if not addrs:
        return {"enabled": True, "reason": "no-network", "urls": []}
    urls = [f"http://{ip}:{port}/" for ip in addrs]
    out = {"enabled": True, "reason": "", "urls": urls}
    qr = qr_svg(urls[0])
    if qr:
        out["qr"] = qr
    return out
