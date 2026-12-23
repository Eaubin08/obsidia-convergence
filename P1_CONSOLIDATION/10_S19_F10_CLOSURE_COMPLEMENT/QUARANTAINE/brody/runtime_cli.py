"""brody/runtime_cli.py — Point d'entrée exécutable et interactif du runtime natif Brody.

Permet de démarrer Brody localement sur CPU via :
    python -m brody

Modes supportés :
  - TEXT  : conversation multi-tours en terminal, 100% CPU, sans matériel audio.
  - VOICE : pipeline JarJar (Microphone -> STT -> Brody natif -> TTS -> Haut-parleur),
            activé uniquement si les dépendances et périphériques audio sont disponibles,
            avec repli propre vers TEXT si l'audio est indisponible.

Gouvernance :
  - decision_authority = KX108_ONLY
  - Qwen désactivé par défaut (--allow-qwen requis pour repli consultatif)
  - Aucune écriture automatique en mémoire protégée
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import sys
from typing import Any, Optional, Sequence

from brody.memory import get_native_memory_index_path
from brody.orchestration import (
    DECISION_AUTHORITY,
    BrodyConversationalPipeline,
    BrodyDialogueSession,
    TurnRecord,
)


@dataclass(frozen=True)
class VoiceReadinessReport:
    """Diagnostic réel de disponibilité des dépendances et périphériques vocaux."""
    voice_ready: bool
    stt_ready: bool
    tts_ready: bool
    mic_ready: bool
    missing_dependencies: tuple[str, ...]
    notes: str


def probe_voice_readiness() -> VoiceReadinessReport:
    """Vérifie sans plantage si les moteurs et périphériques audio réels sont disponibles."""
    missing: list[str] = []

    has_sounddevice = False
    mic_ready = False
    try:
        import sounddevice as sd  # type: ignore
        has_sounddevice = True
        try:
            devices = sd.query_devices()
            has_in = any(d.get("max_input_channels", 0) > 0 for d in devices)
            has_out = any(d.get("max_output_channels", 0) > 0 for d in devices)
            mic_ready = has_in and has_out
            if not has_in:
                missing.append("périphérique microphone d'entrée")
            if not has_out:
                missing.append("périphérique haut-parleur de sortie")
        except Exception as exc:
            missing.append(f"périphérique audio indisponible ({exc})")
    except ImportError:
        missing.append("sounddevice")

    stt_ready = False
    try:
        import faster_whisper  # type: ignore
        stt_ready = True
    except ImportError:
        missing.append("faster_whisper")

    tts_ready = False
    try:
        import kokoro  # type: ignore
        tts_ready = True
    except ImportError:
        try:
            import pyttsx3  # type: ignore
            tts_ready = True
        except ImportError:
            # NativeWavSynthesizer existe en Python pur mais ne produit pas de parole phonétique réelle
            missing.append("kokoro ou pyttsx3 (TTS vocal)")

    voice_ready = has_sounddevice and mic_ready and stt_ready and tts_ready
    notes = (
        "Pipeline vocal JarJar prêt (CPU)."
        if voice_ready
        else "Mode VOICE indisponible : dépendances ou périphériques manquants (" + ", ".join(missing) + ")."
    )
    return VoiceReadinessReport(
        voice_ready=voice_ready,
        stt_ready=stt_ready,
        tts_ready=tts_ready,
        mic_ready=mic_ready,
        missing_dependencies=tuple(missing),
        notes=notes,
    )


def format_turn_trace(turn: TurnRecord) -> str:
    """Formate la trace réelle des moteurs exécutés lors d'un tour."""
    cog = {}
    if isinstance(turn.structured_payload, dict):
        cog = turn.structured_payload.get("cognitive_packet") or {}
    trees = cog.get("dominant_trees") or []
    exec_ms = turn.receipt.execution_time_ms if turn.receipt else 0.0
    qwen_used = turn.is_qwen_recourse
    modules_str = ", ".join(turn.native_modules_invoked)
    lines = [
        f"  [TRACE] Tour #{turn.turn_index} | Statut: {turn.status} | Route: {turn.route_decision.route_class} ({turn.route_decision.canonical_topic or 'GENERAL'})",
        f"  [TRACE] Moteurs exécutés : {modules_str}",
        f"  [TRACE] Cognition P1 (34 Arbres) : {', '.join(trees) if trees else 'aucun arbre dominant'}",
        f"  [TRACE] Qwen utilisé : {'OUI' if qwen_used else 'NON'} | Durée : {exec_ms} ms | Autorité : {DECISION_AUTHORITY}",
    ]
    return "\n".join(lines)


def _print_banner(
    mode: str,
    language: str,
    allow_qwen: bool,
    memory_available: bool,
    voice_report: Optional[VoiceReadinessReport] = None,
) -> None:
    print("=" * 68)
    print("  OBSIDIA BRODY — RUNTIME NATIF CONVERSATIONNEL (100% CPU)")
    print(f"  Mode actif : {mode} | Langue : {language.upper()} | Autorité : {DECISION_AUTHORITY}")
    print(f"  Qwen fallback : {'AUTORISÉ (consultatif)' if allow_qwen else 'DÉSACTIVÉ (natif pur)'}")
    print(f"  Index mémoire native : {'PRÊT' if memory_available else 'ABSENT (mémoire de session active)'}")
    if voice_report is not None and not voice_report.voice_ready:
        print(f"  Info audio : {voice_report.notes}")
        print("  -> Bascule automatique sécurisée vers le mode TEXT.")
    print("  Commandes : /help, /trace, /status, /history, exit")
    print("=" * 68)


def run_voice_session(
    pipeline: BrodyConversationalPipeline,
    session: BrodyDialogueSession,
    *,
    language: str = "fr",
    allow_qwen: bool = False,
    show_trace: bool = False,
) -> int:
    """Exécute une session vocale JarJar raccordée au pipeline unifié Brody."""
    from brody.voice import (
        ConversationVoiceRuntime,
        FasterWhisperSTT,
        LocalTTS,
        KokoroEngine,
        SoundDeviceMicrophone,
        TranscriptWakeWordProvider,
        VoiceIngressRuntime,
        VoiceTurnOrchestrator,
    )

    try:
        mic = SoundDeviceMicrophone()
        stt = FasterWhisperSTT(model_size="tiny", device="cpu", compute_type="int8")
        tts = LocalTTS(KokoroEngine())
        wake = TranscriptWakeWordProvider(wake_words=("brody", "jarvis"))
        ingress = VoiceIngressRuntime(microphone=mic, wake_provider=wake, stt=stt)
        conversation = ConversationVoiceRuntime(tts=tts)

        def unified_cognition(query_text: str, *, native_response_request=None) -> str:
            turn = pipeline.process_turn(query_text, session=session, language=language, allow_qwen_fallback=allow_qwen, native_response_request=native_response_request)
            print(f'\nBrody> {turn.answer_text}')
            if show_trace:
                print(format_turn_trace(turn))
            return turn.answer_text

        orchestrator = VoiceTurnOrchestrator(
            ingress=ingress,
            conversation=conversation,
            cognition_fn=unified_cognition,
        )
        print("Mode VOICE JarJar actif. Dites 'Brody ...' (Ctrl+C pour quitter).")
        while True:
            try:
                res = orchestrator.run_once(duration_s=4.0, wait_tts=True)
                if not res.ok and res.error:
                    print(f"[Audio] {res.error}")
            except KeyboardInterrupt:
                print("\nArrêt propre du mode vocal Brody.")
                break
        return 0
    except Exception as exc:
        print(f"[Erreur VOICE] Impossible de démarrer l'orchestrateur vocal : {exc}")
        return 1


def run_text_repl(pipeline: BrodyConversationalPipeline, session: BrodyDialogueSession, *, language: str='fr', allow_qwen: bool=False, show_trace: bool=False, native_response_request=None) -> int:
    """Boucle conversationnelle interactive en terminal (mode TEXT)."""
    trace_enabled = show_trace
    exit_words = {'exit', 'quit', 'quitter', 'bye', '/exit', '/quit'}
    while True:
        try:
            raw_input = input('\nVous> ')
        except EOFError:
            print("\nFin du flux d'entrée. Arrêt propre de Brody.")
            break
        except KeyboardInterrupt:
            print('\nInterruption clavier. Arrêt propre de Brody.')
            break
        query = raw_input.strip()
        if not query:
            continue
        if query.lower() in exit_words:
            snapshot = session.get_snapshot()
            print(f'Au revoir ! Session {snapshot.session_id} terminée ({snapshot.total_turns} tour(s), {snapshot.qwen_recourse_count} appel(s) Qwen).')
            break
        if query.lower() == '/help':
            print('Commandes disponibles :')
            print('  /trace   - Activer/désactiver la trace des moteurs exécutés')
            print("  /status  - Afficher l'état de la session et de la mémoire")
            print('  /history - Afficher les tours précédents')
            print('  exit     - Quitter proprement')
            continue
        if query.lower() == '/trace':
            trace_enabled = not trace_enabled
            print(f"Trace des moteurs : {('ACTIVÉE' if trace_enabled else 'DÉSACTIVÉE')}")
            continue
        if query.lower() == '/status':
            snap = session.get_snapshot()
            mem_path = get_native_memory_index_path()
            print(f"Session: {snap.session_id} | Tours: {snap.total_turns} | Natifs réussis: {snap.native_correct_count} | Appels Qwen: {snap.qwen_recourse_count} | Index mémoire: {('PRÊT' if mem_path and mem_path.exists() else 'INDISPONIBLE')}")
            continue
        if query.lower() == '/history':
            if not session.turns:
                print('Aucun tour enregistré dans cette session.')
            else:
                for t in session.turns:
                    print(f'  [{t.turn_index}] Vous: {t.query} -> Brody ({t.status}): {t.answer_text[:100]}')
            continue
        try:
            turn = pipeline.process_turn(query, session=session, language=language, allow_qwen_fallback=allow_qwen, native_response_request=_f10_repl_request_for_query(native_response_request, query))
            print(f'\nBrody> {turn.answer_text}')
            if trace_enabled:
                print(format_turn_trace(turn))
        except Exception as exc:
            print(f"\n[Erreur d'exécution] {type(exc).__name__}: {exc}")
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m brody",
        description="Runtime natif conversationnel Brody (100% CPU, souveraineté KX108_ONLY).",
    )
    parser.add_argument(
        "--mode",
        choices=("text", "voice"),
        default="text",
        help="Mode d'interaction : text (défaut) ou voice (JarJar).",
    )
    parser.add_argument(
        "--language",
        choices=("fr", "en"),
        default="fr",
        help="Langue principale (défaut: fr).",
    )
    parser.add_argument(
        "--allow-qwen",
        action="store_true",
        default=False,
        help="Autoriser le repli consultatif Qwen en cas d'insuffisance (désactivé par défaut).",
    )
    parser.add_argument(
        "--trace",
        action="store_true",
        default=False,
        help="Afficher les moteurs natifs réellement exécutés à chaque tour.",
    )
    parser.add_argument(
        "--once",
        type=str,
        default=None,
        help="Exécuter une seule requête et quitter proprement.",
    )
    parser.add_argument(
        "--session-id",
        type=str,
        default=None,
        help="Identifiant de session personnalisé.",
    )
    parser.add_argument(
        "--method-contracts",
        action="store_true",
        default=False,
        help="Afficher le statut vérifié (lecture seule) des contrats de méthodes/formules et quitter.",
    )
    return parser



def _f10_repl_request_for_query(request, query):

    import hashlib

    from copy import deepcopy

    if request is None:
        return None

    if not isinstance(request, dict):
        raise ValueError("TYPED_REQUEST_MAPPING_REQUIRED")

    expected = hashlib.sha256(
        query.encode("utf-8")
    ).hexdigest()

    if request.get("source_query_sha256") != expected:
        return None

    return deepcopy(request)


def _f10_load_cli_native_request(filename, query):

    import hashlib
    import json

    from pathlib import Path

    if filename is None:
        return None

    if not isinstance(query, str) or not query.strip():
        raise ValueError("TYPED_REQUEST_REQUIRES_ONCE_QUERY")

    with Path(filename).open("rb") as stream:

        raw = stream.read(262145)

    if len(raw) > 262144:
        raise ValueError("TYPED_REQUEST_SIZE_LIMIT")

    def unique_keys(pairs):

        result = {}

        for key, value in pairs:

            if key in result:
                raise ValueError("DUPLICATE_REQUEST_KEY")

            result[key] = value

        return result

    def reject_constant(value):
        raise ValueError("NONFINITE_JSON_VALUE")

    request = json.loads(

        raw.decode("utf-8-sig"),

        object_pairs_hook=unique_keys,

        parse_constant=reject_constant,
    )

    if not isinstance(request, dict):
        raise ValueError("TYPED_REQUEST_MAPPING_REQUIRED")

    expected = hashlib.sha256(
        query.encode("utf-8")
    ).hexdigest()

    if request.get("source_query_sha256") != expected:
        raise ValueError("TYPED_REQUEST_QUERY_HASH_DIVERGENCE")

    return request


def main(argv: Optional[Sequence[str]]=None) -> int:
    parser = build_arg_parser()
    parser.add_argument('--native-response-request', default=None, help='Local JSON response contract for --once')
    args = parser.parse_args(argv)
    if args.native_response_request is not None:
        if not args.once:
            parser.error('--native-response-request requires --once')
        try:
            _f10_cli_request = _f10_load_cli_native_request(args.native_response_request, args.once)
        except (OSError, ValueError, TypeError) as exc:
            parser.error(str(exc))
    else:
        _f10_cli_request = None
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except Exception:
            pass
    if getattr(args, 'method_contracts', False):
        import json as _json
        from brody.memory.method_contract_registry import get_registry
        _reg = get_registry()
        print(_json.dumps({'contracts': _reg.verify_all(), 'summary': _reg.summary(), 'load_errors': list(_reg.load_errors), 'decision_authority': 'KX108_ONLY', 'readonly': True}, ensure_ascii=False, indent=2, default=str))
        return 0
    mem_path = get_native_memory_index_path()
    memory_available = bool(mem_path and mem_path.exists())
    pipeline = BrodyConversationalPipeline()
    session = BrodyDialogueSession(session_id=args.session_id)
    if args.once is not None:
        turn = pipeline.process_turn(args.once, session=session, language=args.language, allow_qwen_fallback=args.allow_qwen, native_response_request=_f10_cli_request)
        print(turn.answer_text)
        if args.trace:
            print(format_turn_trace(turn))
        return 0
    voice_report: Optional[VoiceReadinessReport] = None
    active_mode = args.mode.upper()
    if args.mode == 'voice':
        voice_report = probe_voice_readiness()
        if voice_report.voice_ready:
            _print_banner('VOICE', args.language, args.allow_qwen, memory_available, voice_report)
            status = run_voice_session(pipeline, session, language=args.language, allow_qwen=args.allow_qwen, show_trace=args.trace)
            if status == 0:
                return 0
            active_mode = 'TEXT'
        else:
            active_mode = 'TEXT'
    _print_banner(active_mode, args.language, args.allow_qwen, memory_available, voice_report)
    return run_text_repl(pipeline, session, language=args.language, allow_qwen=args.allow_qwen, show_trace=args.trace)
