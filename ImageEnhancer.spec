# PyInstaller onedir build specification for 64-bit Windows.
from PyInstaller.utils.hooks import collect_all, copy_metadata


datas = [
    ("app.py", "."),
    ("enhancer.py", "."),
    (".streamlit/config.toml", ".streamlit"),
]
binaries = []
hiddenimports = [
    "streamlit.web.cli",
    "basicsr.archs.rrdbnet_arch",
    "realesrgan",
]

for package in (
    "streamlit",
    "torch",
    "torchvision",
    "numpy",
    "PIL",
    "cv2",
    "basicsr",
    "realesrgan",
):
    package_datas, package_binaries, package_hiddenimports = collect_all(package)
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hiddenimports

for distribution in ("streamlit", "torch", "torchvision", "basicsr", "realesrgan"):
    datas += copy_metadata(distribution)

a = Analysis(
    ["windows_launcher.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ImageEnhancer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="ImageEnhancer",
)
