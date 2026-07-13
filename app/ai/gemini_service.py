"""
Credit Pulse V2 - Isolated Gemini (Google AI) integration.

Same role as openai_service.py (Phase 5 kickoff rule #3): every other
file calls `call()` below, never the Gemini SDK directly. analyzer.py
imports THIS module now instead of openai_service - see analyzer.py's
import line if the provider ever needs to change again.

API key resolution order:
  1. AISettings row in the database (Super Admin entered it via the
     AI Settings screen) - decrypted through app.ai.crypto_utils.
  2. GEMINI_API_KEY environment variable (the .env fallback the
     original Phase 5 rules asked for).
  3. Neither set -> is_configured() returns False, call() raises
     AIServiceError with a clear message.
"""
import time
from flask import current_app

from app.models import AISettings
from app.ai.crypto_utils import decrypt_value

DEFAULT_MODEL = 'gemini-2.5-flash'


class AIServiceError(Exception):
    """Raised for any failure - missing key, network error, SDK error,
    rate limit. analyzer.py only ever needs to catch this one type."""
    pass


class AIResponse:
    def __init__(self, text, model, tokens_used, duration_ms):
        self.text = text
        self.model = model
        self.tokens_used = tokens_used
        self.duration_ms = duration_ms


def get_settings():
    """Returns the singleton AISettings row, or None if never created."""
    return AISettings.query.filter_by(id=1).first() or AISettings.query.first()


def _get_api_key():
    settings = get_settings()
    if settings and settings.api_key_encrypted:
        decrypted = decrypt_value(settings.api_key_encrypted)
        if decrypted:
            return decrypted
    return current_app.config.get('GEMINI_API_KEY')


def _get_model_name():
    settings = get_settings()
    if settings and settings.model_name:
        return settings.model_name
    return current_app.config.get('GEMINI_MODEL') or DEFAULT_MODEL


def is_configured():
    """UI uses this to show a clear 'not configured' state instead of
    letting every button fail with a confusing error."""
    return bool(_get_api_key())


def call(system_prompt, user_prompt, model=None, max_tokens=1200, temperature=0.4):
    """The one function every AI feature in this app goes through.
    Raises AIServiceError with a human-readable message on any failure
    - never a raw SDK exception."""
    api_key = _get_api_key()
    if not api_key:
        raise AIServiceError(
            'No Gemini API key configured. Add one in Admin -> AI Settings, '
            'or set GEMINI_API_KEY as an environment variable.'
        )

    model = model or _get_model_name()

    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise AIServiceError('The google-genai package is not installed. Run: pip install google-genai') from exc

    client = genai.Client(api_key=api_key)

    start = time.monotonic()
    try:
        response = client.models.generate_content(
            model=model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                max_output_tokens=max_tokens,
                temperature=temperature,
            ),
        )
    except Exception as exc:
        raise AIServiceError(f'Gemini request failed: {exc}') from exc
    duration_ms = (time.monotonic() - start) * 1000

    text = getattr(response, 'text', None)
    if text is None:
        raise AIServiceError('Unexpected Gemini response shape: no text content returned.')

    tokens_used = None
    usage = getattr(response, 'usage_metadata', None)
    if usage is not None:
        tokens_used = getattr(usage, 'total_token_count', None)

    return AIResponse(text=text, model=model, tokens_used=tokens_used, duration_ms=duration_ms)
