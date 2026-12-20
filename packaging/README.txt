PC MONITOR FOR LINUX
====================
A live dashboard for watching your PC while you game: CPU and GPU usage and
temperatures, GPU power, clocks, VRAM, RAM, per-thread CPU load, and game FPS and
frametimes, with history and alerts. It uses very little CPU itself.

Works with NVIDIA GeForce and AMD Radeon graphics (also the Radeon built into Ryzen
CPUs and the Steam Deck), and with AMD Ryzen and Intel CPUs.

OPENING IT
----------
Open "PC Monitor" from your app menu (in System), or type  pc-monitor  in a terminal.
It opens in its own window. (If your system couldn't install the window parts, it opens
in your web browser instead; keep that tab open to keep the history and alerts.)
Its numbers are collected only while it's open, so leave it running while you play.
Close the window when you're done.

VIEWING IT ON YOUR PHONE
------------------------
Handy when you have no second screen: put your phone next to the keyboard while you play.
1. Open PC Monitor on the PC and click the "Phone" button at the top right.
2. Point your phone's camera at the QR code and tap the link that appears.
   (Or type the address shown under the code into your phone's browser.)
3. Optional: in your phone's browser, "Add to Home Screen" for one-tap access next time.

Good to know:
- The phone must be on the same Wi-Fi as the PC (not on mobile data). A guest Wi-Fi
  network is usually kept separate from the home network, so it won't work from there.
- PC Monitor must be open on the PC. Closing its window stops the phone view too.
- The address can change after your router restarts. If the phone page stops loading,
  click "Phone" on the PC again and rescan.
- Anyone on your home Wi-Fi could open the page too. It is read-only: nothing on the
  page can change anything on the PC.
- To turn phone viewing off (or on), run the installer again and answer the question.

GAME FPS AND FRAMETIMES
-----------------------
These come from MangoHud, a free overlay for Linux games. The installer sets it up.
Start each game with MangoHud: in Steam, right-click the game, Properties, and set
Launch Options to:   mangohud %command%
MangoHud's overlay must stay on while you play (hiding it also stops its logging).
Its logs older than 2 days are deleted automatically.

ALERTS
------
PC Monitor warns you (a banner and a short sound) when a part runs too hot, the GPU
slows itself down because of heat, or VRAM/RAM is nearly full. A problem must last
5 seconds before it alerts. Pick the sound mode in the Alerts panel.

UPDATING
--------
Run the newer installer the same way. It upgrades in place and keeps your settings.

UNINSTALLING
------------
Right-click PC Monitor in the app menu and pick "Uninstall PC Monitor", or run:
    ~/.local/share/pc-monitor/uninstall.sh

WHERE THINGS ARE
----------------
App:       ~/.local/share/pc-monitor
Settings:  ~/.config/pc-monitor/settings.json
Address:   http://localhost:8765 on this PC

Bundled libraries: psutil, nvidia-ml-py and segno (licenses in the licenses folder).
