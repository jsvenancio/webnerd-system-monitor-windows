# Third-party components

Application code: GPL-3.0-or-later. Copyright © 2026 Webnerd.pt / Joaquim Venâncio.
The application license does not relicense bundled third-party components.

| Component | Role | Upstream/source |
| --- | --- | --- |
| CPython | Embedded runtime | https://www.python.org/ / https://github.com/python/cpython |
| PySide6 / Shiboken6 / Qt | UI and bindings | https://doc.qt.io/qtforpython-6/ / https://code.qt.io/ |
| psutil | Local metrics | https://github.com/giampaolo/psutil |
| PyInstaller | Packaging and bootloader | https://github.com/pyinstaller/pyinstaller |

The build copies license/notice files available in installed distributions to
THIRD_PARTY_LICENSES, CPython's installed license, and Qt runtime notice files
when present. It records exact package versions and SHA-256 hashes of bundled
files. Qt licensing varies by module; retain its original notices. Do not remove
or replace the third-party DLLs/licenses when distributing the test package.

The matching application source and build scripts are included in source/ and
an adjacent application-source ZIP. For a public release, review the resulting
bundle, applicable dependency licenses and corresponding source requirements;
this automated collection is an inventory, not a completed licensing audit.

LibreHardwareMonitor and NVIDIA drivers are optional external providers, not
bundled. They remain under their respective licenses. The widget does not
install or redistribute them.
