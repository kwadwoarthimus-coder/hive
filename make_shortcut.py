"""Put a HIVE icon on the Windows desktop. Run once:  python make_shortcut.py"""
import shutil
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
pythonw = shutil.which("pythonw") or str(Path(sys.executable).with_name("pythonw.exe"))


def quoted(value):
    return "'" + str(value).replace("'", "''") + "'"


command = "; ".join([
    "$desktop = [Environment]::GetFolderPath('Desktop')",
    "$link = (New-Object -ComObject WScript.Shell).CreateShortcut("
    "(Join-Path $desktop 'HIVE.lnk'))",
    f"$link.TargetPath = {quoted(pythonw)}",
    f"$link.Arguments = {quoted(chr(34) + str(root / 'HIVE.pyw') + chr(34))}",
    f"$link.WorkingDirectory = {quoted(root)}",
    f"$link.IconLocation = {quoted(root / 'hive_app' / 'hive.ico')}",
    "$link.Save()",
])
subprocess.run(["powershell", "-NoProfile", "-Command", command], check=True)
print("Done. Look for HIVE on your desktop.")
