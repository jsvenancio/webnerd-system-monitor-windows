# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Webnerd.pt / Joaquim Venâncio
"""Build a Windows x64 portable folder, source archives and distribution metadata."""
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys
from datetime import datetime, timezone
import zipfile

VERSION = '0.3.1-dev'
APP = 'WebnerdSystemMonitor'
ROOT = Path(__file__).resolve().parent
SOURCE_FILES = (
    'main.py', 'sensors.py', 'Widget.qml', 'build_portable.py', 'LICENSE',
    'requirements.txt', 'requirements-build.txt', 'README.md', 'PRIVACY.md',
    'THIRD_PARTY.md', 'TESTAR.pt-PT.md', 'FEEDBACK.md', 'CHANGELOG.md',
    '.gitignore', '.gitattributes', 'Abrir-Monitor.cmd',
    'assets/webnerd.ico', 'assets/webnerd.png',
)


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def copy_source(destination):
    for name in SOURCE_FILES:
        source = ROOT / name
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def copy_notices(bundle):
    notices = bundle / 'THIRD_PARTY_LICENSES'
    notices.mkdir()
    collected = []
    for name in ('PySide6-Essentials', 'shiboken6', 'psutil', 'pyinstaller', 'pyinstaller-hooks-contrib'):
        dist = metadata.distribution(name)
        for item in dist.files or []:
            parts = str(item).replace('\\', '/').split('/')
            leaf = parts[-1].lower()
            is_notice = any(token in leaf for token in ('license', 'licence', 'copying', 'notice', 'copyright'))
            # Retain all files below a distribution's licenses/ directory as well.
            is_notice = is_notice or any(part.lower() == 'licenses' for part in parts)
            source = Path(dist.locate_file(item))
            if not is_notice or not source.is_file():
                continue
            safe_parts = [part for part in parts if part not in ('', '.', '..')]
            target = notices / name / Path(*safe_parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            collected.append(target.relative_to(bundle).as_posix())
    for candidate in (Path(sys.base_prefix) / 'LICENSE.txt', Path(sys.base_prefix) / 'LICENSE'):
        if candidate.is_file():
            target = notices / 'CPython-LICENSE.txt'
            shutil.copy2(candidate, target)
            collected.append(target.relative_to(bundle).as_posix())
            break
    else:
        raise RuntimeError('CPython LICENSE not found in the build interpreter installation.')
    if not any('/PySide6-Essentials/' in '/' + item for item in collected):
        raise RuntimeError('Qt/PySide license notices were not found. Inspect the build environment.')
    return collected


def zip_folder(folder, target):
    with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(folder.rglob('*')):
            if path.is_file():
                archive.write(path, Path(folder.name) / path.relative_to(folder))
    target.with_name(target.name + '.sha256').write_text(sha256(target) + '  ' + target.name + '\n', encoding='ascii')


def build():
    if sys.platform != 'win32' or struct.calcsize('P') != 8:
        raise RuntimeError('Build this package using 64-bit Python on Windows.')
    missing = [name for name in SOURCE_FILES if not (ROOT / name).is_file()]
    if missing:
        raise RuntimeError('Missing source files: ' + ', '.join(missing))
    if (ROOT / 'assets' / 'webnerd.ico').read_bytes()[:4] != b'\x00\x00\x01\x00':
        raise RuntimeError('Invalid Windows icon file.')
    packages = {}
    for name in ('PySide6-Essentials', 'shiboken6', 'psutil', 'pyinstaller', 'pyinstaller-hooks-contrib'):
        packages[name] = metadata.version(name)
    if packages['PySide6-Essentials'] != '6.12.0' or packages['psutil'] != '7.2.2':
        raise RuntimeError('Use the pinned runtime dependencies in requirements-build.txt.')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-%fZ')
    release = ROOT / 'releases' / (VERSION + '-' + stamp)
    release.mkdir(parents=True)
    work = ROOT / 'build' / stamp
    work.mkdir(parents=True)
    arguments = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                 '--onedir', '--windowed', '--noupx', '--name', APP,
                 '--icon', str(ROOT / 'assets' / 'webnerd.ico'),
                 '--distpath', str(release), '--workpath', str(work / 'work'),
                 '--specpath', str(work), '--add-data', str(ROOT / 'Widget.qml') + ':.',
                 '--add-data', str(ROOT / 'assets') + ':assets',
                 '--hidden-import', 'PySide6.QtQuick',
                 '--hidden-import', 'PySide6.QtQuickControls2',
                 '--exclude-module', 'PySide6.QtWebEngineCore',
                 '--exclude-module', 'PySide6.QtWebEngineQuick',
                 '--exclude-module', 'PySide6.QtWebEngineWidgets', 'main.py']
    print('Building portable Windows x64 package...', flush=True)
    subprocess.run(arguments, cwd=ROOT, check=True)
    bundle = release / APP
    executable = bundle / (APP + '.exe')
    if not executable.is_file() or executable.read_bytes()[:2] != b'MZ':
        raise RuntimeError('PyInstaller did not produce a Windows executable.')
    if not (bundle / '_internal' / 'Widget.qml').is_file():
        raise RuntimeError('QML was not collected; do not distribute this incomplete package.')
    copy_source(bundle / 'source')
    for name in ('LICENSE', 'README.md', 'TESTAR.pt-PT.md', 'FEEDBACK.md', 'PRIVACY.md', 'THIRD_PARTY.md'):
        shutil.copy2(ROOT / name, bundle / name)
    collected = copy_notices(bundle)
    info = dict(application=APP, version=VERSION, created_utc=stamp,
                python=sys.version, architecture=platform.machine(), build_os=platform.platform(),
                packages=packages, targets=['Windows 10 1809+ x64', 'Windows 11 x64'],
                standalone_runtime_validated=False, physical_sensors_validated=False,
                licenses=collected, command=[arg.replace(sys.executable, '<build-python>').replace(str(ROOT), '<project>') for arg in arguments])
    (bundle / 'BUILD-INFO.json').write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding='utf-8')
    hashes = []
    for file in sorted(bundle.rglob('*')):
        if file.is_file():
            hashes.append(sha256(file) + '  ' + file.relative_to(bundle).as_posix())
    (bundle / 'MANIFEST.sha256').write_text('\n'.join(hashes) + '\n', encoding='utf-8')
    portable_zip = release / f'{APP}-{VERSION}-windows-x64-portable.zip'
    source_zip = release / f'{APP}-{VERSION}-application-source.zip'
    zip_folder(bundle, portable_zip)
    zip_folder(bundle / 'source', source_zip)
    shutil.copy2(bundle / 'BUILD-INFO.json', release / 'BUILD-INFO.json')
    result = dict(executable=str(executable), folder=str(bundle),
                  portable_zip=str(portable_zip), source_zip=str(source_zip), release=str(release))
    (ROOT / 'build' / 'latest-result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print('\nBuild complete. Open the EXE to validate it before sharing.\n' + json.dumps(result, indent=2), flush=True)
    return result


if __name__ == '__main__':
    try:
        build()
    except Exception as error:
        print('\nBUILD FAILED: ' + str(error), file=sys.stderr)
        sys.exit(1)
