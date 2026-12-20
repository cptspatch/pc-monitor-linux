# Changelog (Linux edition)

## 1.0.0 (2026-12-20)

First release for other people's PCs.
- **Installer:** one `PC-Monitor-Linux-Setup.run` for any x86_64 distro (`./build.sh`).
  Installs for the current user, offers the window packages, phone viewing, start at
  login and MangoHud setup; upgrades in place; uninstall from the menu.
- **Phone viewing** over Wi-Fi with a QR code (ported from the Windows edition's 2.0).
- **AMD and NVIDIA in one app:** NVIDIA GeForce through NVML, AMD Radeon through the
  amdgpu driver (graphics cards and built-in Radeon graphics). Picks the graphics card
  on PCs with two GPUs. Radeon: hot spot tile, chart line and alert.
- **Intel CPUs:** CPU temperature from coretemp. Alert limits now follow each CPU's TjMax
  instead of the 7800X3D's fixed 80/87 °C.
- **Browser mode** when the system can't have the window packages.
- The data service keeps running if one sample fails (an unexpected sensor), instead
  of stopping.
