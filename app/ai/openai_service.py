"""
Credit Pulse V2 - Isolated OpenAI integration.

Per Phase 5 kickoff rule #3: every other file in this project calls
`call()` below, never the OpenAI SDK directly. If the provider changes
(different vendor, different SDK version, self-hosted model), this is
the only file that should need to change.

Per rule #4: the API key is read from the OPENAI_API_KEY environment
variable only (via app.config, which itself is set from the
environment - see app/config.py) - it is never hardcoded.
"""
import time
from flask import current_app


class AIServiceError(Exception):
    """Raised for any failure - missing key, network error, SDK error,
    rate limit. analyzer.py only ever needs to catch this one type,
    never SDK-specific exceptions."""
    pass


class AIResponse:
    def __init__(self, text, model, tokens_used, duration_ms):
        self.text = text
        self.model = model
        self.tokens_used = tokens_used
        self.duration_ms = duration_ms


DEFAULT_MODEL = 'gpt-4o-mini'


def _get_api_key():
    return current_app.config.get('OPENAI_API_KEY')


def is_configured():
    """UI uses this to show a clear 'not configured' state instead of
    letting every button fail with a confusing error."""
    return bool(_get_api_key())


def call(system_prompt, user_prompt, model=DEFAULT_MODEL, max_tokens=1200, temperature=0.4):
    """The one function every AI feature in this app goes through.

    Raises AIServiceError with a human-readable message on any failure.
    Never raises a raw SDK exception - analyzer.py depends on that to
    keep its own error handling simple.
    """
    api_key = _get_api_key()
    if not api_key:
        raise AIServiceError(
            'OPENAI_API_KEY is not configured. Set it as an environment variable and restart the app.'
        )

    try:
        from openai import OpenAI  # imported lazily - the rest of the app can boot without this package installed
    except ImportError as exc:
        raise AIServiceError('The openai package is not installed. Run: pip install openai') from exc

    client = OpenAI(api_key=api_key)

    start = time.monotonic()
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_prompt},
            ],
            max_tokens=max_tokens,
            temperature=temperature,
        )
    except Exception as exc:
        raise AIServiceError(f'OpenAI request failed: {exc}') from exc
    duration_ms = (time.monotonic() - start) * 1000

    try:
        text = response.choices[0].message.content
    except (IndexError, AttributeError) as exc:
        raise AIServiceError(f'Unexpected OpenAI response shape: {exc}') from exc

    tokens_used = None
    usage = getattr(response, 'usage', None)
    if usage is not None:
        tokens_used = getattr(usage, 'total_tokens', None)

    return AIResponse(text=text, model=model, tokens_used=tokens_used, duration_ms=duration_ms)
