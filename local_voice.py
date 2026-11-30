import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

ROOT = Path(__file__).resolve().parent / ".storepal-voice"
RUNNING = Lock()


def local_voice_files():
    configured = os.getenv("STOREPAL_WHISPER_CLI")
    executable = Path(configured) if configured else next(ROOT.rglob("whisper-cli.exe"), None)
    model = Path(os.getenv("STOREPAL_WHISPER_MODEL", str(ROOT / "ggml-small-q5_1.bin")))
    if executable and executable.is_file() and model.is_file():
        return executable.resolve(), model.resolve()
    return None


def transcribe_local(data, language, files):
    executable, model = files
    if not RUNNING.acquire(blocking=False):
        raise RuntimeError("Voice input is busy. Try again in a moment.")
    try:
        with TemporaryDirectory(prefix="storepal-voice-") as directory:
            audio = Path(directory) / "clip.wav"
            audio.write_bytes(data)
            result = subprocess.run(
                [str(executable), "-m", str(model), "-f", str(audio), "-l", language,
                 "-nt", "-np", "-ng", "-nth", "0.60", "-et", "2.4"],
                capture_output=True, encoding="utf-8", errors="replace", timeout=60,
                cwd=executable.parent, check=True,
            )
            return " ".join(result.stdout.split())
    finally:
        RUNNING.release()
