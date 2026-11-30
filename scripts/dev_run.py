"""Run the desktop app with live QSS/image refresh and Python auto-restart."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]


def source_snapshot():
    files = [ROOT / "main.py"]
    files.extend((ROOT / "src").rglob("*.py"))
    return {
        path: path.stat().st_mtime_ns
        for path in files
        if path.is_file()
    }


def run():
    environment = os.environ.copy()
    environment["NUTRITION_DEV_HOT_RELOAD"] = "1"
    snapshot = source_snapshot()
    process = None

    try:
        while True:
            process = subprocess.Popen(
                [sys.executable, str(ROOT / "main.py")],
                cwd=ROOT,
                env=environment,
            )
            restart = False

            while process.poll() is None:
                time.sleep(0.5)
                current = source_snapshot()
                if current != snapshot:
                    snapshot = current
                    restart = True
                    process.terminate()
                    process.wait(timeout=5)
                    break

            if restart:
                continue
            if process.returncode is not None and process.returncode != 0:
                return process.returncode
            return process.returncode or 0
    except KeyboardInterrupt:
        if process is not None and process.poll() is None:
            process.terminate()
            process.wait(timeout=5)
        return 0


if __name__ == "__main__":
    raise SystemExit(run())
