"""Cloud-only AI routing for AURA: Groq, Gemini and OpenRouter. No local model."""
from __future__ import annotations
import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

@dataclass
class Provider:
    name: str
    model: str
    base_url: str
    api_key: str
    timeout: float = 25.0

_model_mode = os.getenv("AURA_MODEL_MODE", "fast").strip().lower()
if _model_mode not in ("fast", "advanced"):
    _model_mode = "fast"
_active_provider = os.getenv("AURA_PROVIDER", "auto").strip().lower() or "auto"
_last_provider = "not connected"
PROVIDER_ORDER = ["groq", "gemini", "openrouter"]


def _model(prefix: str, default_fast: str, default_advanced: str) -> str:
    mode = _model_mode.upper()
    specific = os.getenv(f"{prefix}_MODEL_{mode}", "").strip()
    if specific:
        return specific
    if _model_mode == "fast":
        legacy = os.getenv(f"{prefix}_MODEL", "").strip()
        # Ignore the old invalid placeholder that shipped in an earlier AURA build.
        if legacy and legacy != "gemini-3.8-flash":
            return legacy
        return default_fast
    return default_advanced


def _configs():
    return {
        "groq": Provider("groq", _model("GROQ", "openai/gpt-oss-20b", "openai/gpt-oss-120b"),
            "https://api.groq.com/openai/v1", os.getenv("GROQ_API_KEY", "")),
        "gemini": Provider("gemini", _model("GEMINI", "gemini-2.5-flash", "gemini-2.5-pro"),
            "https://generativelanguage.googleapis.com/v1beta/openai/", os.getenv("GEMINI_API_KEY", "")),
        "openrouter": Provider("openrouter", _model("OPENROUTER", "openrouter/free", "openrouter/free"),
            "https://openrouter.ai/api/v1", os.getenv("OPENROUTER_API_KEY", "")),
    }


def set_provider(name: str) -> str:
    global _active_provider
    name = str(name or "auto").strip().lower()
    if name not in ("auto", *PROVIDER_ORDER):
        return "Unknown provider. Choose auto, groq, gemini or openrouter."
    _active_provider = name
    return f"AURA cloud brain preference set to {name.upper()} (cloud providers only)."


def get_provider_preference() -> str:
    return _active_provider


def get_last_provider() -> str:
    return _last_provider


def set_model_mode(mode: str) -> str:
    global _model_mode
    mode = str(mode or "fast").strip().lower()
    if mode not in ("fast", "advanced"):
        return "Choose fast or advanced."
    _model_mode = mode
    return f"Cloud AI model mode changed to {mode.upper()}."


def get_model_mode() -> str:
    return _model_mode


def get_candidates():
    from openai import OpenAI
    configs = _configs()
    if _active_provider == "auto":
        order = PROVIDER_ORDER[:]
    else:
        order = [_active_provider] + [p for p in PROVIDER_ORDER if p != _active_provider]
    candidates = []
    for name in order:
        cfg = configs[name]
        if not cfg.api_key:
            continue
        try:
            client = OpenAI(api_key=cfg.api_key, base_url=cfg.base_url,
                            timeout=cfg.timeout, max_retries=0)
            candidates.append((cfg, client))
        except Exception:
            continue
    return candidates


def mark_provider(name: str):
    global _last_provider
    _last_provider = name


def provider_status() -> str:
    configs = _configs()
    rows = [f"Brain preference: {_active_provider.upper()}",
            f"Cloud model mode: {_model_mode.upper()}"]
    for name in PROVIDER_ORDER:
        rows.append(f"{name.upper()}: {'API key configured' if configs[name].api_key else 'API key missing'} | model: {configs[name].model}")
    rows.append(f"Last successful provider: {_last_provider}")
    rows.append("Local AI: disabled (cloud-only build)")
    return "\n".join(rows)
