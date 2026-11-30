"""Set up and run Storepal from a checkout."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import venv


ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--setup-only", action="store_true", help="Install dependencies without starting the server.")
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.exit(1, "Storepal requires Python 3.11 or later.\n")
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if not (ROOT / "web/dist/main.js").is_file():
        parser.exit(1, "Compiled frontend is missing. Restore web/dist from the checkout.\n")

    python = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        venv.EnvBuilder(with_pip=True).create(ENV)

    requirements = ROOT / "requirements.txt"
    stamp = ENV / "storepal-requirements.txt"
    wanted = requirements.read_bytes()
    if not stamp.exists() or stamp.read_bytes() != wanted:
        subprocess.run([str(python), "-m", "pip", "install", "-r", str(requirements)], check=True, cwd=ROOT)
        stamp.write_bytes(wanted)

    if args.setup_only:
        return 0
    try:
        return subprocess.call(
            [str(python), "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", str(args.port)],
            cwd=ROOT,
        )
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
