
"""Local speech engine bridge to the dedicated Qwen3-TTS environment."""

from pathlib import Path
import os
import subprocess
import tempfile
import json
import hashlib
from threading import Lock


class Qwen3LocalEngine:

    _lock = Lock()

    def __init__(self, *, model_root):

        self.model_root = Path(model_root).resolve(strict=True)

        configured = os.environ.get(
            "OBSIDIA_QWEN3_TTS_PYTHON", ""
        )

        reference = os.environ.get(
            "OBSIDIA_QWEN3_TTS_REFERENCE_WAV", ""
        )

        if not configured or not reference:
            raise ValueError("LOCAL_VOICE_CONFIGURATION_REQUIRED")

        self.python = Path(configured)
        self.reference = Path(reference)

        if not self.python.is_absolute():
            raise ValueError("ABSOLUTE_PYTHON_PATH_REQUIRED")

        if not self.reference.is_absolute():
            raise ValueError("ABSOLUTE_REFERENCE_PATH_REQUIRED")

        self.python = self.python.resolve(strict=True)
        self.reference = self.reference.resolve(strict=True)

        if not self.python.is_file():
            raise ValueError("DEDICATED_PYTHON_REQUIRED")

        if not self.reference.is_file():
            raise ValueError("REFERENCE_WAV_REQUIRED")

        if self.reference.suffix.lower() != ".wav":
            raise ValueError("REFERENCE_WAV_FORMAT_REQUIRED")

        if not (self.model_root / "config.json").is_file():
            raise ValueError("LOCAL_MODEL_CONFIGURATION_REQUIRED")

        self.worker = Path(__file__).with_name(
            "qwen3_tts_worker.py"
        ).resolve(strict=True)

    def synthesize(self, text: str) -> bytes:

        if not isinstance(text, str) or not text.strip():
            raise ValueError("FINAL_BRODY_TEXT_REQUIRED")

        if len(text) > 4000:
            raise ValueError("VOICE_TEXT_BOUND_EXCEEDED")

        payload = {
            "text": text,
            "text_sha256": hashlib.sha256(
                text.encode("utf-8")
            ).hexdigest(),
            "model_root": str(self.model_root),
            "reference_wav": str(self.reference),
        }

        env = os.environ.copy()

        env.update({
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_DATASETS_OFFLINE": "1",
            "HF_HUB_DISABLE_TELEMETRY": "1",
            "PYTHONUTF8": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        })

        with self._lock:

            with tempfile.TemporaryDirectory(
                prefix="OBSIDIA_TTS_"
            ) as directory:

                output = Path(directory) / "response.wav"

                payload["output_wav"] = str(output)

                process = subprocess.run(
                    [
                        str(self.python),
                        str(self.worker),
                    ],
                    input=json.dumps(
                        payload,
                        ensure_ascii=False,
                    ),
                    encoding="utf-8",
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=900,
                    env=env,
                    shell=False,
                    cwd=directory,
                )

                if process.returncode != 0:
                    raise RuntimeError(
                        "QWEN3_TTS_WORKER_FAILED"
                    )

                if not output.is_file():
                    raise RuntimeError(
                        "QWEN3_TTS_AUDIO_MISSING"
                    )

                if not 44 < output.stat().st_size <= 16000000:
                    raise ValueError(
                        "QWEN3_TTS_AUDIO_BOUND_EXCEEDED"
                    )

                return output.read_bytes()
