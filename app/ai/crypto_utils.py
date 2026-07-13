"""
Credit Pulse V2 - Basic at-rest encryption for secrets stored in the
database (e.g. an AI provider API key entered via the admin UI).

Not a replacement for "use environment variables for secrets" as a
general rule - it exists specifically because Phase 6 added a UI path
for a Super Admin to paste an API key without editing the server's
.env file. If that key is going to live in the database at all, it
should not sit there in plain text.

Key derivation: the app's SECRET_KEY is hashed into a Fernet key. This
means rotating SECRET_KEY invalidates previously-stored encrypted
values (see decrypt_value's handling of that case) - documented in the
AI Settings admin screen.
"""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from flask import current_app


def _fernet():
    secret = current_app.config['SECRET_KEY']
    key_material = hashlib.sha256(secret.encode('utf-8')).digest()
    fernet_key = base64.urlsafe_b64encode(key_material)
    return Fernet(fernet_key)


def encrypt_value(plaintext):
    if not plaintext:
        return None
    return _fernet().encrypt(plaintext.encode('utf-8')).decode('utf-8')


def decrypt_value(ciphertext):
    """Returns None (rather than raising) if ciphertext is empty or
    can't be decrypted with the current SECRET_KEY - callers treat that
    the same as "not configured" instead of crashing the AI Center."""
    if not ciphertext:
        return None
    try:
        return _fernet().decrypt(ciphertext.encode('utf-8')).decode('utf-8')
    except (InvalidToken, ValueError):
        return None


def mask_value(plaintext, keep=4):
    """For display only, e.g. 'AIzaSy...abcd' - never show a full
    secret back to the browser once saved."""
    if not plaintext:
        return ''
    if len(plaintext) <= keep:
        return '•' * len(plaintext)
    return '•' * 8 + plaintext[-keep:]
