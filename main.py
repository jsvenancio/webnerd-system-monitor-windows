# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Webnerd.pt / Joaquim Venâncio
import json
import logging
from logging.handlers import RotatingFileHandler
import os
import sys
import threading
import time
from collections import deque
from pathlib import Path

import psutil
from sensors import read_sensors, empty_sensors
from PySide6.QtCore import QObject, Property, Signal, Slot, QThread, QSettings, QUrl
from PySide6.QtGui import QAction, QColor, QDesktopServices, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QMessageBox
from PySide6.QtQml import QQmlApplicationEngine

VERSION = '0.3.1-dev'
DEFAULTS = dict(language='pt', interval=1, background=90, alwaysTop=False,
                showCpu=True, showRam=True, showDisk=True, showNetwork=True,
                showCharts=True, showNetworkChart=True, interface='', diskPath='',
                showGpu=True, showTemperatures=True, useLhm=True)

def size(n):
    for unit in ('B', 'KiB', 'MiB', 'GiB', 'TiB'):
        if abs(n) < 1024:
            return f'{n:.1f} {unit}'
        n /= 1024
    return f'{n:.1f} PiB'

def system_disk():
    return os.environ.get('SystemDrive', 'C:') + chr(92) if os.name == 'nt' else '/'


def disk_choices():
    choices = []
    seen = set()
    try:
        partitions = psutil.disk_partitions(all=False)
    except OSError:
        partitions = []
    for part in partitions:
        if not part.fstype or 'cdrom' in part.opts.lower() or not part.mountpoint:
            continue
        path = part.mountpoint
        # Windows: local fixed/removable volumes; omit mapped network shares.
        if os.name == 'nt' and ('remote' in part.opts.lower() or path.startswith(chr(92) * 2)):
            continue
        if path.casefold() not in seen:
            seen.add(path.casefold())
            choices.append(dict(path=path, label=path + ' · ' + part.fstype))
    default = system_disk()
    if default.casefold() not in seen:
        choices.append(dict(path=default, label=default))
    return sorted(choices, key=lambda item: item['path'].casefold())


def network_rates(current, previous, seconds):
    if previous is None or seconds <= 0:
        return None, None
    if current.bytes_recv < previous.bytes_recv or current.bytes_sent < previous.bytes_sent:
        return None, None
    return ((current.bytes_recv - previous.bytes_recv) / seconds,
            (current.bytes_sent - previous.bytes_sent) / seconds)


class Collector(QThread):
    sampled = Signal(dict)
    def __init__(self):
        super().__init__()
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.interval = 1
        self.interface = ''
        self.disk_path = ''
    def configure(self, interval, interface, disk_path=''):
        with self.lock:
            self.interval, self.interface, self.disk_path = interval, interface, disk_path
    def run(self):
        psutil.cpu_percent(None)
        previous = {}
        previous_time = time.monotonic()
        selected = ''
        selected_request = None
        drives = []
        last_scan = float('-inf')
        while True:
            with self.lock:
                interval, requested, disk_path = self.interval, self.interface, self.disk_path
            if self.stop_event.wait(interval):
                return
            now = time.monotonic()
            target_disk = disk_path or system_disk()
            if now - last_scan >= 15:
                drives, last_scan = disk_choices(), now
            result = {'cpu': None, 'ram': None, 'disk': None, 'download': '—',
                      'upload': '—', 'receivedRate': None, 'sentRate': None,
                      'ramText': '—', 'diskText': '—', 'interface': '—',
                      'diskPath': target_disk, 'drives': drives,
                      'uptime': '—', 'error': '', 'clock': time.strftime('%H:%M:%S')}
            errors = []
            try:
                result['cpu'] = psutil.cpu_percent(None)
                ram = psutil.virtual_memory()
                result.update(ram=ram.percent, ramText=f'{size(ram.used)} / {size(ram.total)}')
                total_minutes = max(0, int(time.time() - psutil.boot_time()) // 60)
                result['uptime'] = f'{total_minutes // 1440} d  {total_minutes // 60 % 24:02d} h  {total_minutes % 60:02d} min'
            except Exception as exc:
                errors.append(str(exc))
            try:
                disk = psutil.disk_usage(target_disk)
                result.update(disk=disk.percent, diskText=f'{size(disk.used)} / {size(disk.total)}')
            except (OSError, ValueError):
                # A removed/unreadable disk must not hide CPU, RAM or network data.
                result['diskText'] = '—'
            try:
                counters = psutil.net_io_counters(pernic=True, nowrap=False)
                states = psutil.net_if_stats()
                active = [n for n in counters if n in states and states[n].isup
                          and n.lower() != 'lo'
                          and not any(x in n.lower() for x in ('loopback', 'vethernet', 'docker', 'tailscale'))
                          and not n.lower().startswith(('tun', 'tap'))]
                name = requested or (selected if selected in active else (active[0] if active else ''))
                # Choose one adapter; do not add tunnel counters together.
                if name and name in counters and name in states and states[name].isup:
                    result['interface'] = name
                    old = previous.get(name) if name == selected and requested == selected_request else None
                    received, sent = network_rates(counters[name], old, now - previous_time)
                    result.update(receivedRate=received, sentRate=sent)
                    if received is not None:
                        result['download'], result['upload'] = size(received) + '/s', size(sent) + '/s'
                    selected = name
                else:
                    selected = ''
                selected_request = requested
                previous, previous_time = counters, now
            except Exception as exc:
                selected = ''
                previous = {}
                errors.append(str(exc))
            result['error'] = '; '.join(errors)
            self.sampled.emit(result)

class SensorCollector(QThread):
    sampled = Signal(dict)
    def __init__(self):
        super().__init__()
        self.stop_event = threading.Event()
        self.lock = threading.Lock()
        self.enabled = True
        self.use_lhm = True
    def configure(self, config):
        with self.lock:
            self.enabled = config['showGpu'] or config['showTemperatures']
            self.use_lhm = config['useLhm']
    def run(self):
        while not self.stop_event.is_set():
            with self.lock:
                enabled, use_lhm = self.enabled, self.use_lhm
            try:
                self.sampled.emit(read_sensors(use_lhm) if enabled else empty_sensors())
            except Exception:
                self.sampled.emit(empty_sensors('read_error'))
            if self.stop_event.wait(10):
                return

class Monitor(QObject):
    changed = Signal()
    sensorsChanged = Signal()
    configChanged = Signal()
    previewChanged = Signal()
    errorOccurred = Signal(str)
    def __init__(self, collector, sensor_collector=None):
        super().__init__()
        self.collector = collector
        self.sensor_collector = sensor_collector
        self._sensor_data = empty_sensors()
        self.settings = QSettings('Webnerd.pt', 'SystemMonitorWindows')
        try:
            saved = json.loads(str(self.settings.value('preferences', '{}')))
            self._config = self.validate({**DEFAULTS, **saved})
        except (ValueError, TypeError):
            self._config = DEFAULTS.copy()
        self._preview = self._config['background']
        self._metrics = dict(cpu=None, ram=None, disk=None, ramText='—', diskText='—',
                             download='—', upload='—', receivedRate=None, sentRate=None,
                             diskPath=system_disk(), drives=[], interface='—', uptime='—', clock='—', error='')
        self.history = deque(maxlen=300)
        collector.configure(self._config['interval'], self._config['interface'], self._config['diskPath'])
        if self.sensor_collector:
            self.sensor_collector.configure(self._config)
    @staticmethod
    def validate(config):
        data = DEFAULTS.copy()
        data['language'] = 'en' if config.get('language') == 'en' else 'pt'
        data['interval'] = max(1, min(60, int(config.get('interval', 1))))
        data['background'] = max(20, min(100, int(config.get('background', 90))))
        data['interface'] = str(config.get('interface', '')).strip()[:200]
        data['diskPath'] = str(config.get('diskPath', '')).strip()[:500]
        for key in ('alwaysTop', 'showCpu', 'showRam', 'showDisk', 'showNetwork', 'showCharts', 'showNetworkChart', 'showGpu', 'showTemperatures', 'useLhm'):
            data[key] = bool(config.get(key, DEFAULTS[key]))
        return data
    @Property('QVariantMap', notify=configChanged)
    def config(self):
        return self._config
    @Property('QVariantMap', notify=changed)
    def metrics(self):
        return self._metrics
    @Property('QVariantMap', notify=sensorsChanged)
    def sensorData(self):
        return self._sensor_data
    @Slot(dict)
    def updateSensors(self, values):
        self._sensor_data = values
        self.sensorsChanged.emit()
    @Property('QVariantList', notify=changed)
    def samples(self):
        return list(self.history)
    @Property(int, notify=previewChanged)
    def background(self):
        return self._preview
    @Property(str, constant=True)
    def version(self):
        return VERSION
    @Slot(dict)
    def update(self, values):
        if values['interface'] != self._metrics['interface']:
            for sample in self.history:
                sample['receivedRate'] = sample['sentRate'] = None
        self._metrics = values
        now = time.monotonic()
        self.history.append(dict(t=now, cpu=values['cpu'], ram=values['ram'],
                                 receivedRate=values['receivedRate'], sentRate=values['sentRate']))
        while self.history and now - self.history[0]['t'] > 300:
            self.history.popleft()
        self.changed.emit()
    @Slot(int)
    def preview(self, value):
        self._preview = max(20, min(100, value))
        self.previewChanged.emit()
    @Slot()
    def discard(self):
        self.preview(self._config['background'])
    @Slot('QVariantMap', result=bool)
    def apply(self, draft):
        try:
            data = self.validate(draft)
            self.settings.setValue('preferences', json.dumps(data))
            self.settings.sync()
            if self.settings.status() != QSettings.Status.NoError:
                raise OSError('Could not save preferences / Não foi possível guardar as preferências.')
            old_interface = self._config['interface']
            self._config = data
            if data['interface'] != old_interface:
                for sample in self.history:
                    sample['receivedRate'] = sample['sentRate'] = None
            self.collector.configure(data['interval'], data['interface'], data['diskPath'])
            if self.sensor_collector:
                self.sensor_collector.configure(data)
            self.preview(data['background'])
            self.configChanged.emit()
            self.changed.emit()
            return True
        except Exception as exc:
            self.errorOccurred.emit(str(exc))
            return False
    @Slot(str)
    def openLink(self, name):
        urls = dict(site='https://webnerd.pt/', portfolio='https://portfolio.jsvenancio.com/',
                    blog='https://webnerdept.wordpress.com/',
                    project='https://github.com/jsvenancio/webnerd-system-monitor-windows')
        if name in urls:
            QDesktopServices.openUrl(QUrl(urls[name]))

def main():
    app = QApplication(sys.argv)
    app.setApplicationName('Webnerd System Monitor')
    app.setOrganizationName('Webnerd.pt')
    app.setWindowIcon(QIcon(str(Path(__file__).with_name('assets') / 'webnerd.ico')))
    app.setQuitOnLastWindowClosed(True)
    collector = Collector()
    sensor_collector = SensorCollector()
    monitor = Monitor(collector, sensor_collector)
    monitor.setParent(app)
    engine = QQmlApplicationEngine()
    engine.warnings.connect(lambda errors: logging.warning('QML: %s', '; '.join(error.toString() for error in errors)))
    engine.rootContext().setContextProperty('monitor', monitor)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name('Widget.qml'))))
    if not engine.rootObjects():
        raise RuntimeError('Não foi possível carregar Widget.qml / Could not load Widget.qml')
    window = engine.rootObjects()[0]
    settings = monitor.settings
    screens = app.screens()
    x, y = int(settings.value('x', 80)), int(settings.value('y', 60))
    screen = next((s for s in screens if s.availableGeometry().contains(x + 40, y + 40)), app.primaryScreen())
    area = screen.availableGeometry()
    width = max(350, min(900, int(settings.value('width', 420)), area.width() - 16))
    height = max(645, min(1100, int(settings.value('height', 760)), area.height() - 16))
    window.setWidth(width)
    window.setHeight(height)
    window.setPosition(max(area.left(), min(x, area.right() - width + 1)),
                       max(area.top(), min(y, area.bottom() - height + 1)))
    collector.sampled.connect(monitor.update)
    sensor_collector.sampled.connect(monitor.updateSensors)
    tray = None
    if QSystemTrayIcon.isSystemTrayAvailable():
        pixmap = QPixmap(32, 32)
        pixmap.fill(QColor('#142236'))
        painter = QPainter(pixmap)
        painter.setPen(QColor('#56d8c5'))
        painter.drawText(pixmap.rect(), 0x84, 'W')
        painter.end()
        tray = QSystemTrayIcon(app.windowIcon(), app)
        tray.setToolTip('Webnerd System Monitor')
        menu = QMenu()
        def toggle():
            if window.isVisible():
                window.hide()
            else:
                window.show()
                window.raise_()
                window.requestActivate()
        action = QAction('Mostrar / Ocultar · Show / Hide', menu)
        action.triggered.connect(toggle)
        menu.addAction(action)
        quit_action = QAction('Sair · Quit', menu)
        quit_action.triggered.connect(app.quit)
        menu.addAction(quit_action)
        tray.setContextMenu(menu)
        tray.activated.connect(lambda reason: toggle() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
        tray.show()
    def shutdown():
        for key, value in dict(x=window.x(), y=window.y(), width=window.width(), height=window.height()).items():
            settings.setValue(key, value)
        settings.sync()
        collector.stop_event.set()
        sensor_collector.stop_event.set()
        collector.wait()
        sensor_collector.wait()
        if tray:
            tray.hide()
    app.aboutToQuit.connect(shutdown)
    collector.start()
    sensor_collector.start()
    return app.exec()

if __name__ == '__main__':
    log_path = None
    try:
        log_dir = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Webnerd.pt' / 'SystemMonitorWindows' / 'logs'
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / 'startup.log'
        handler = RotatingFileHandler(log_path, maxBytes=300000, backupCount=2, encoding='utf-8')
        logging.basicConfig(level=logging.WARNING, handlers=[handler], format='%(asctime)s %(levelname)s %(message)s')
    except OSError:
        logging.basicConfig(level=logging.WARNING)
    try:
        code = main()
    except Exception:
        logging.exception('Application startup failed')
        error_app = QApplication.instance() or QApplication(sys.argv)
        QMessageBox.critical(None, 'Webnerd System Monitor',
            'Não foi possível iniciar o widget / Could not start the widget.\n'
            + ('Registo / Log: ' + str(log_path) if log_path else 'Contacta o autor / Contact the author.'))
        code = 1
    sys.exit(code)
