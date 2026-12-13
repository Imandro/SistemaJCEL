# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files, collect_submodules
import sys

# Ensure psycopg and sqlalchemy are fully included
hiddenimports = collect_submodules('sqlalchemy') + collect_submodules('psycopg')
hiddenimports += ['app.core', 'app.models', 'app.ui', 'app.sync', 'keyring.backends']
hiddenimports += collect_submodules('qrcode') + collect_submodules('PIL')

datas = [
    ('app/i18n/*.json', 'app/i18n'),
    ('alembic.ini', '.'),
    ('alembic/*', 'alembic'),
    ('app/assets/*', 'app/assets'),
    ('.env', '.'),
]

# Specifically load SSL certs if needed (certifi)
import certifi
datas.append((certifi.where(), 'certifi'))

a = Analysis(
    ['app/main.py'],
    pathex=['.'],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='SistemaDashboard',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False, # Set to False for native Window mode
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='app/assets/icon.ico',
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='SistemaDashboard',
)

# MAC OS Setup - Note: requires a bundle for mac app
if sys.platform == 'darwin':
    app = BUNDLE(
        coll,
        name='SistemaDashboard.app',
        icon=None,
        bundle_identifier='com.mario.sistemadashboard',
        info_plist={
            'NSHighResolutionCapable': 'True'
        },
    )
