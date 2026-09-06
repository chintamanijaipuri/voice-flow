import ast, sys
files = ["voice_flow/config.py","voice_flow/polish.py","voice_flow/audio.py",
         "voice_flow/transcription.py","voice_flow/hotkey.py","voice_flow/tray.py","voice_flow/main.py"]
for f in files:
    try:
        ast.parse(open(f, encoding="utf-8").read(), f)
        print(f"OK  {f}")
    except SyntaxError as e:
        print(f"FAIL {f}: {e}")
        sys.exit(1)
print("ALL_SYNTAX_OK")
