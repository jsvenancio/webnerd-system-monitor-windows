# Privacy / Privacidade

No telemetry, account, remote upload, listener or mandatory external service.
CPU/RAM/disk/network/sensor readings are displayed locally. Histories are bounded
in-memory buffers and are discarded on exit.

Preferences and window geometry are stored per user with QSettings under
Webnerd.pt / SystemMonitorWindows. They may contain the chosen disk path and
network adapter name. Portable means no installer/Python setup, not that
preferences travel with the executable on a USB drive.

A local rotating startup error log is stored in
%LOCALAPPDATA%\Webnerd.pt\SystemMonitorWindows\logs\startup.log
It may contain local paths and exception details. It is never uploaded.
Maximum log size is 300 KB with two rotated backups. Review before sharing.

Existing NVIDIA driver utility and optional LibreHardwareMonitor WMI are queried
read-only. No driver, service or scheduled task is installed or reconfigured.
Project links open only when clicked, using the default browser and its policies.

Removing the extracted application folder removes the program; existing user
preferences and local error logs are deliberately preserved.
