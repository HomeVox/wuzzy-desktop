"""Build Wuzzy as one single file for someone without Python: dist\\Wuzzy.exe.

Run: py -3 build.py   (needs: py -3 -m pip install pyinstaller)
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILD, DIST = ROOT / "build", ROOT / "dist"

SPEC = r'''
a = Analysis([{script!r}], pathex=[{root!r}], datas={datas!r},
             excludes=["matplotlib", "scipy", "pandas", "IPython", "pytest", "PyInstaller"])
# Wuzzy never reads video: leave OpenCV's 40 MB video module out.
a.binaries = [b for b in a.binaries if "opencv_videoio_ffmpeg" not in b[0]]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="Wuzzy", icon={icon!r},
          console=False, upx=False, runtime_tmpdir=None)
'''


def main():
    sys.path.insert(0, str(ROOT))
    import wuzzy
    icon = wuzzy.make_icon(BUILD / "wuzzy.ico")
    datas = [(str(ROOT / "assets"), "assets"), (str(ROOT / "animations.json"), ".")]
    datas += [(str(p), ".") for p in ROOT.glob("*.ps1")]
    spec = BUILD / "Wuzzy.spec"
    spec.write_text(SPEC.format(script=str(ROOT / "wuzzy.py"), root=str(ROOT), datas=datas, icon=str(icon)),
                    encoding="utf-8")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
                    "--distpath", str(DIST), "--workpath", str(BUILD / "work"), str(spec)],
                   check=True, cwd=ROOT)
    exe = DIST / "Wuzzy.exe"
    print(f"Klaar: {exe} ({exe.stat().st_size / 2**20:.0f} MB)")


if __name__ == "__main__":
    main()
