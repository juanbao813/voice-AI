from PyInstaller.utils.hooks import collect_dynamic_libs, collect_data_files, collect_submodules
import os
import glob

# Get vosk package directory
vosk_dir = os.path.dirname(__import__('vosk').__file__)

# Collect ALL DLL files from vosk package root
binaries = []
for f in glob.glob(os.path.join(vosk_dir, "*.dll")):
    binaries.append((f, "vosk"))

# Collect transcriber subpackage
hiddenimports = collect_submodules("vosk")
datas = collect_data_files("vosk", include_py_files=True, subdir="transcriber")
