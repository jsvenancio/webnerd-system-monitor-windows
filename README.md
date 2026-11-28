# Webnerd System Monitor for Windows

A configurable desktop system-monitor widget by Webnerd.pt.

Experimental **0.3.1-dev** · Copyright © 2026 Webnerd.pt / Joaquim Venâncio.
License: **GPL-3.0-or-later**, full text in LICENSE.

## Target platforms
Windows 10 1809+ x64 and Windows 11 x64. Script version and the 0.3.1-dev portable executable opened successfully in the
author’s Windows 11 VM. A clean Windows installation without Python, Windows 10,
and physical hardware sensors remain unvalidated.
Windows 8/8.1, 32-bit Windows and native ARM64 are not supported.

## Portable package
Extract the entire portable ZIP into a folder you can write to, then open
`WebnerdSystemMonitor.exe`. Keep `_internal` beside the EXE; do not copy only the
executable. No manual Python installation or administrator mode is required.
The app is not yet digitally signed. This is an experimental test package.

Settings remain per Windows user in QSettings (registry), not on the USB drive.
Exit from the widget menu or notification-area icon. The header moves the widget;
the bottom-right corner resizes it. The notification icon can show/hide it.
No auto-start entry, driver or service is installed.

## Features
CPU/RAM/disk/network/uptime, CPU/RAM and network charts, selected mounted disk,
PT/EN, background-only opacity with Apply/Cancel, visibility options, always-on-top,
remembered size/position, About and project links. Five-minute histories are RAM-only.
Network is throughput of one adapter including LAN traffic, not an Internet speed test.
Automatic network mode picks the first eligible active adapter. Set its exact name
in Settings if needed. USB storage discovery may take up to 15 seconds.

NVIDIA GPU: existing nvidia-smi driver utility, first reported GPU, 10-second reads.
CPU temperature and AMD/Intel GPU: optional LibreHardwareMonitor running with
accessible WMI export. No sensor tool is bundled/started/installed. Missing
sensors show a dash and do not prevent the other metrics working.
Hardware sensor readings still need testing on physical Windows computers.

## Development and build
Python 3.13 x64; runtime versions in requirements.txt. Create a virtual environment,
install requirements-build.txt (it contains the required Qt Essentials runtime), then run:

```powershell
.\.venv\Scripts\python.exe build_portable.py
```

Build on Windows x64. Output goes into `releases/` in a new timestamped directory:
portable ZIP, application-source ZIP, SHA-256 files and BUILD-INFO.json.
The portable folder also includes application source, licenses and tester notes.
The exact installed build/runtime versions and bundle inventory are recorded.
A build completing successfully is not proof of runtime compatibility: open the
EXE and validate it before sending it to testers. Windows 10 remains unvalidated.

## Project
- Official website: https://webnerd.pt/
- Blog: https://webnerdept.wordpress.com/
- Author portfolio: https://portfolio.jsvenancio.com/
- Repository: https://github.com/jsvenancio/webnerd-system-monitor-windows

See TESTAR.pt-PT.md for test steps, FEEDBACK.md for comments,
PRIVACY.md for local preferences/logging, and THIRD_PARTY.md for dependencies.
The build scripts do not publish anything. Experimental downloads, when uploaded,
are provided through GitHub Releases. Download the portable ZIP from the release
assets; GitHub’s automatic source archives do not contain the Windows executable.

## Still planned
Global hotkey, optional startup integration, local AI service checks, GPU graph,
installer, broader hardware support, signed binaries and multi-monitor behavior
validation. This preview is not the complete feature parity release of the Linux widget.

## Downloads
Experimental releases: https://github.com/jsvenancio/webnerd-system-monitor-windows/releases

The portable ZIP must be extracted in full. The application-source ZIP is for
development, not the executable. No Python installation is needed by testers.
