"""Cross-platform render driver (Windows / macOS / Linux). Uses the GPU automatically if present.
usage:  python scripts/render_all.py            all shots
        python scripts/render_all.py 05 06      some shots
env:    PCT=100 SAMPLES=32  for higher quality (default 40% size, 8 samples); GPU=0 to force CPU
"""
import os, subprocess, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = "01a 01b 02a 02b 02c 03 04a 04b 04c 05 06 07a 07b 07c 08a 08b 09a 09b 10 11".split()
for sid in sys.argv[1:] or SHOTS:
    t0 = time.time()
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "shots.py"), sid], cwd=ROOT,
                       capture_output=True, text=True)
    n = len(os.listdir(os.path.join(ROOT, "renders", "shots", sid))) if os.path.isdir(os.path.join(ROOT, "renders", "shots", sid)) else 0
    print(f"shot {sid}: {n} frames in {time.time() - t0:.0f}s" + ("" if r.returncode == 0 else "  FAILED:\n" + r.stderr[-1500:]), flush=True)
print("ALL_DONE")
