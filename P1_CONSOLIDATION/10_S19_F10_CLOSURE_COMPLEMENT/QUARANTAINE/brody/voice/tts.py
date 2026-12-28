"""brody/voice/tts.py — Moteurs de synthèse vocale (Text-to-Speech).

Fournit le gestionnaire de parole annulable LocalSpeechHandle, l'adaptateur
Kokoro pour TTS neural sur CPU et le synthétiseur déterministe standard sans modèle lourd.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import io
import math
import struct
from threading import Event, Thread
from typing import Optional
import wave

from brody.voice.contracts import (
    SpeechEngine,
    SpeechHandle,
    TextToSpeechProvider,
)


@dataclass
class LocalSpeechHandle:
    """Poignée de contrôle sur une synthèse et lecture audio en cours d'exécution."""
    stop: Event
    thread: Thread
    errors: list[BaseException] = field(default_factory=list)

    def cancel(self) -> None:
        self.stop.set()

    def wait(self, timeout: Optional[float] = None) -> None:
        self.thread.join(timeout)
        if self.thread.is_alive():
            return
        if self.errors:
            raise RuntimeError(f"TTS playback failed: {self.errors[0]}") from self.errors[0]


class NativeWavSynthesizer(SpeechEngine):
    """Moteur de synthèse purement CPU basé sur la bibliothèque standard (wave + math).

    Génère un flux PCM16 WAV valide et audible sans exiger de GPU ni de modèle lourd.
    """
    def __init__(self, sample_rate: int = 16000, base_frequency: float = 220.0):
        self.sample_rate = sample_rate
        self.base_freq = base_frequency
        self.last_audio: Optional[bytes] = None

    def synthesize(self, text: str) -> bytes:
        clean = text.strip()
        if not clean:
            raise ValueError("text must not be empty")

        # Modifie la fréquence et la durée en fonction de la longueur du texte
        duration_per_char = 0.05
        total_duration = max(0.4, min(10.0, len(clean) * duration_per_char))
        num_samples = int(self.sample_rate * total_duration)

        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(self.sample_rate)

            # Modulation harmonique simple simulant une voix phonétique
            samples = []
            for i in range(num_samples):
                t = i / self.sample_rate
                f = self.base_freq + 20.0 * math.sin(2.0 * math.pi * 3.0 * t)
                val = 0.5 * math.sin(2.0 * math.pi * f * t) + 0.25 * math.sin(2.0 * math.pi * (2 * f) * t)
                # Atténuation en enveloppe
                envelope = min(1.0, t / 0.05) * min(1.0, (total_duration - t) / 0.05)
                val *= envelope
                ival = int(val * 16383.0)
                samples.append(struct.pack("<h", ival))

            wav.writeframes(b"".join(samples))

        audio = buffer.getvalue()
        self.last_audio = audio
        return audio

    def play(self, audio: bytes, stop: Event) -> None:
        """Lecture audio non bloquante ou silencieuse si sounddevice n'est pas installé."""
        if stop.is_set():
            return
        try:
            import sounddevice as sd
            import soundfile as sf
            data, fs = sf.read(io.BytesIO(audio))
            sd.play(data, fs)
            # Attente cooperative avec vérification de l'arrêt
            duration = len(data) / fs
            elapsed = 0.0
            while elapsed < duration and not stop.is_set():
                import time
                time.sleep(0.05)
                elapsed += 0.05
            if stop.is_set():
                sd.stop()
        except ImportError:
            # Environnement sans driver audio physique : la synthèse est validée sans échec
            pass


class LocalTTS(TextToSpeechProvider):
    """Fournisseur TTS Jarvis/Brody avec gestion d'annulation (barge-in)."""
    def __init__(self, engine: SpeechEngine):
        self.engine = engine

    def speak(self, text: str) -> LocalSpeechHandle:
        if not text.strip():
            raise ValueError("speech text must not be empty")
        stop = Event()
        errors: list[BaseException] = []

        def run() -> None:
            try:
                stream_speak = getattr(self.engine, "stream_speak", None)
                if callable(stream_speak):
                    stream_speak(text, stop)
                    return

                audio = self.engine.synthesize(text)
                if not stop.is_set():
                    self.engine.play(audio, stop)
            except BaseException as exc:
                errors.append(exc)

        thread = Thread(target=run, name="brody-tts", daemon=True)
        thread.start()
        return LocalSpeechHandle(stop, thread, errors)


class KokoroEngine(SpeechEngine):
    """Adaptateur Kokoro TTS optionnel pour synthèse neurale haute fidélité sur CPU."""
    def __init__(
        self,
        *,
        lang_code: str = "f",
        voice: str = "ff_siwis",
        sample_rate: int = 24000,
        speed: float = 1.0,
    ):
        if speed <= 0:
            raise ValueError("speed must be positive")
        self.lang_code = lang_code
        self.voice = voice
        self.sample_rate = sample_rate
        self.speed = speed
        self._pipeline = None

    def _load(self):
        if self._pipeline is None:
            try:
                from kokoro import KPipeline
            except ImportError as exc:
                raise RuntimeError(
                    "kokoro is not installed; install kokoro for neural voice synthesis"
                ) from exc
            self._pipeline = KPipeline(lang_code=self.lang_code)
        return self._pipeline

    def warmup(self) -> None:
        self._load()

    def synthesize(self, text: str) -> bytes:
        clean = text.strip()
        if not clean:
            raise ValueError("text must not be empty")
        import numpy as np

        chunks = []
        for _, _, audio in self._load()(clean, voice=self.voice, speed=self.speed):
            if audio is not None:
                chunks.append(np.asarray(audio, dtype=np.float32))
        if not chunks:
            raise RuntimeError("Kokoro produced no audio")
        audio = np.concatenate(chunks)
        pcm = np.clip(audio, -1.0, 1.0)
        pcm = (pcm * 32767.0).astype("<i2").tobytes()

        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(self.sample_rate)
            wav.writeframes(pcm)
        return buffer.getvalue()

    def play(self, audio: bytes, stop: Event) -> None:
        if stop.is_set():
            return
        try:
            import sounddevice as sd
            import soundfile as sf
            data, fs = sf.read(io.BytesIO(audio))
            sd.play(data, fs)
            sd.wait()
        except ImportError:
            pass


# T09B23_NATIVE_VOICE_PROJECTION

def synthesize_final_brody_response(
    response,
    *,
    engine,
    engine_id,
):
    """Render an existing final answer without rewriting it.

    Speech generation is not cognitive inference.
    No automatic playback or persistent storage.
    """

    import hashlib
    import io
    import wave
    import base64

    result = {
        "schema_version": "BRODY_VOICE_PROJECTION_V1",
        "status": "HOLD",
        "engine_id": engine_id,
        "audio_base64": None,
        "audio_sha256": None,
        "text_sha256": None,
        "response_rewritten": False,
        "automatic_playback": False,
        "persistent_audio_write": False,
        "decision_authority": "KX108_ONLY",
        "advisory_only": True,
        "execution_authorized": False,
        "memory_write": False,
        "kernel_mutation": False,
        "emits_act": False,
    }

    def hold(reason):

        result["hold_reason"] = reason
        return result

    if not isinstance(response, str):

        return hold("FINAL_BRODY_TEXT_REQUIRED")

    if not response.strip():

        return hold("FINAL_BRODY_TEXT_EMPTY")

    if len(response) > 4000:

        return hold("VOICE_TEXT_BOUND_EXCEEDED")

    if isinstance(engine, NativeWavSynthesizer):

        return hold(
            "NATIVE_SIGNAL_IS_NOT_INTELLIGIBLE_SPEECH"
        )

    if engine_id not in (
        "KOKORO_LOCAL",
        "QWEN3_TTS_LOCAL",
    ):

        return hold("VOICE_ENGINE_NOT_ADMITTED")

    if not callable(
        getattr(engine, "synthesize", None)
    ):

        return hold("NATIVE_SPEECH_CONTRACT_REQUIRED")

    result["text_sha256"] = hashlib.sha256(
        response.encode("utf-8")
    ).hexdigest()

    try:

        # Pass the actual final answer unchanged.
        audio = engine.synthesize(response)

        if not isinstance(audio, bytes):

            return hold("WAV_BYTES_REQUIRED")

        if not 44 < len(audio) <= 16000000:

            return hold("VOICE_AUDIO_BOUND_EXCEEDED")

        with wave.open(
            io.BytesIO(audio), "rb"
        ) as stream:

            rate = stream.getframerate()
            channels = stream.getnchannels()
            frames = stream.getnframes()
            width = stream.getsampwidth()

            if not 8000 <= rate <= 48000:

                return hold("SAMPLE_RATE_INVALID")

            if channels not in (1, 2):

                return hold("AUDIO_CHANNELS_INVALID")

            if width not in (1, 2, 3, 4):

                return hold("SAMPLE_WIDTH_INVALID")

            if not 0 < frames <= rate * 180:

                return hold("VOICE_DURATION_INVALID")

            samples = stream.readframes(frames)

            if len(samples) != (
                frames * channels * width
            ):

                return hold("TRUNCATED_WAV")

        result["status"] = (
            "LOCAL_SPEECH_AUDIO_GENERATED"
        )

        result["audio_sha256"] = (
            hashlib.sha256(audio).hexdigest()
        )

        result["audio_base64"] = (
            base64.b64encode(audio).decode("ascii")
        )

        result["audio_format"] = "audio/wav"
        result["sample_rate"] = rate
        result["channels"] = channels
        result["duration_seconds"] = frames / rate

        # No claim of semantic speech accuracy without
        # an independent verification campaign.

        result["speech_fidelity_verified"] = False

    except Exception as exc:

        result["status"] = "HOLD"
        result["audio_base64"] = None
        result["hold_reason"] = (
            "LOCAL_SPEECH_ENGINE_FAILURE:"
            + type(exc).__name__
        )

    return result


def build_configured_voice_projection(response):
    """Select an explicitly configured local speech engine.

    Never silently substitute a tone generator.
    Never automatically download model weights.
    """

    import os
    from pathlib import Path

    engine_id = os.getenv(
        "OBSIDIA_VOICE_ENGINE", ""
    ).strip().upper()

    def hold(reason):

        return {
            "status": "HOLD",
            "hold_reason": reason,
            "engine_id": engine_id,
            "response_rewritten": False,
            "execution_authorized": False,
            "decision_authority": "KX108_ONLY",
            "emits_act": False,
        }

    try:

        if engine_id == "KOKORO_LOCAL":

            # The existing Kokoro constructor may
            # resolve missing assets remotely.
            # Do not activate it automatically.

            return hold(
                "LOCAL_KOKORO_ASSETS_REQUIRE_EXPLICIT_BINDING"
            )

        if engine_id == "QWEN3_TTS_LOCAL":

            model_root = os.getenv(
                "OBSIDIA_QWEN3_TTS_MODEL_ROOT", ""
            )

            if not model_root:

                return hold(
                    "LOCAL_QWEN3_TTS_MODEL_ROOT_REQUIRED"
                )

            root = Path(model_root)

            if (
                not root.is_absolute()
                or not root.is_dir()
            ):

                return hold(
                    "LOCAL_QWEN3_TTS_MODEL_NOT_FOUND"
                )

            from brody.voice.qwen3_tts_engine import (
                Qwen3LocalEngine,
            )

            engine = Qwen3LocalEngine(
                model_root=root,
            )

        else:

            return hold(
                "EXPLICIT_LOCAL_VOICE_ENGINE_REQUIRED"
            )

        return synthesize_final_brody_response(
            response,
            engine=engine,
            engine_id=engine_id,
        )

    except ImportError:

        return hold(
            "NATIVE_QWEN3_TTS_ADAPTER_REQUIRED"
        )

    except Exception as exc:

        return hold(
            "VOICE_ENGINE_INITIALIZATION_FAILED:"
            + type(exc).__name__
        )
