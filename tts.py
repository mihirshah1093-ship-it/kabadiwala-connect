"""Read-aloud helpers: browser SpeechSynthesis via js= plus gTTS audio fallback."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

GENERATED_AUDIO_DIR = Path(__file__).resolve().parent.parent / "generated" / "audio"

LANG_BCP47 = {
    "en": "en-IN",
    "hi": "hi-IN",
    "gu": "gu-IN",
}

GTTS_LANG = {
    "en": "en",
    "hi": "hi",
    "gu": "gu",
}


def strip_markdown_for_speech(text: str) -> str:
    """Clean markdown/HTML tags so read-aloud sounds natural."""
    cleaned = re.sub(r"<[^>]+>", " ", text or "")
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"[*_`#>|]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:900]


def speech_synthesis_js() -> str:
    """Return a Gradio js= function taking (text, lang_code) and speaking via Web Speech API.

    Returns a short status message passed into the Python fallback handler so if
    the browser has no voice for that language (or lacks SpeechSynthesis), Python
    can generate a gTTS MP3 automatically.
    """
    return """
    (text, lang, _prev) => {
        const clean = (text || "").replace(/<[^>]+>/g, " ").replace(/[*_`#>|]+/g, " ").replace(/\\s+/g, " ").trim().slice(0, 900);
        if (!clean) return [text || "", lang || "en", "empty"];
        const bcp = lang === "hi" ? "hi-IN" : (lang === "gu" ? "gu-IN" : "en-IN");
        try {
            if (!("speechSynthesis" in window)) {
                return [clean, lang, "no_api"];
            }
            const voices = window.speechSynthesis.getVoices ? window.speechSynthesis.getVoices() : [];
            const hasVoice = voices.length === 0 || voices.some(v => (v.lang || "").toLowerCase().startsWith(lang));
            window.speechSynthesis.cancel();
            const utter = new SpeechSynthesisUtterance(clean);
            utter.lang = bcp;
            utter.rate = 0.98;
            window.speechSynthesis.speak(utter);
            return [clean, lang, hasVoice ? "browser_ok" : "browser_no_native_voice"];
        } catch (err) {
            return [clean, lang, "browser_error"];
        }
    }
    """


def synthesize_gtts_fallback(
    text: str,
    lang: str = "en",
    output_dir: Path | str = GENERATED_AUDIO_DIR,
) -> tuple[str | None, str]:
    """Generate an MP3 file via gTTS as a fallback when browser voice is missing.

    Wrapped in try/except so offline/sandboxed environments never crash.
    """
    clean = strip_markdown_for_speech(text)
    if not clean:
        return None, "Nothing to read aloud yet."

    g_lang = GTTS_LANG.get(lang, "en")
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(f"{g_lang}:{clean}".encode("utf-8")).hexdigest()[:12]
    mp3_path = out_dir / f"tts_{g_lang}_{digest}.mp3"

    if mp3_path.exists() and mp3_path.stat().st_size > 0:
        return str(mp3_path), f"Audio ready ({LANG_BCP47.get(lang, 'en-IN')} via cached gTTS)."

    try:
        from gtts import gTTS

        tts = gTTS(text=clean, lang=g_lang, slow=False)
        tts.save(str(mp3_path))
        return str(mp3_path), f"Audio ready ({LANG_BCP47.get(lang, 'en-IN')} via gTTS fallback)."
    except Exception as exc:
        return None, (
            f"Browser SpeechSynthesis triggered for {LANG_BCP47.get(lang, 'en-IN')}. "
            f"(gTTS fallback needs internet: {type(exc).__name__})"
        )
