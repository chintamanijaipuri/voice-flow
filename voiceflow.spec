# -*- mode: python ; coding: utf-8 -*-


from PyInstaller.utils.hooks import collect_data_files

_faster_whisper_datas = collect_data_files('faster_whisper')


def _find_silero_vad():
    """Locate faster-whisper's bundled silero_vad.onnx so it is always shipped."""
    import faster_whisper.vad as vad_mod
    from pathlib import Path
    base = Path(vad_mod.__file__).parent
    candidates = [
        base / "assets" / "silero_vad.onnx",
        Path(vad_mod.__file__).parent.parent / "assets" / "silero_vad.onnx",
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    raise FileNotFoundError("silero_vad.onnx not found in faster_whisper install")


# Guarantee the Silero VAD model ships with the bundle. Without it, the
# transcribe-time VAD filter fails with ONNXRuntimeError:NO_SUCHFILE inside
# the extracted _MEI temp directory.
_silero_vad = [(_find_silero_vad(), "faster_whisper/assets")]

a = Analysis(
    ['run_voiceflow.py'],
    pathex=[],
    binaries=[],
    datas=_faster_whisper_datas + _silero_vad,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['openai', 'groq', 'anthropic', 'tkinter'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='voiceflow',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['voiceflow.ico'],
)
