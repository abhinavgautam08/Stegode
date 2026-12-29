"""
Simple text encryption helper for Stegode.

Use these two functions whenever you need to save sensitive text
(like a user's 2FA secret key) safely in the database:

    from utils.encryption import encrypt_text, decrypt_text

    saved = encrypt_text("my-secret")
    original = decrypt_text(saved)

How it works (in plain English):
- DSA / Crypto used: SHA-256 hashing + Fernet symmetric encryption — O(n) time.
- We build an encryption key from Django's SECRET_KEY.
- We lock the text with Fernet (a standard, safe lock built into Python's
  `cryptography` library).
- We add "enc:" in front so we always know if a value is already encrypted.
- Old values saved before encryption still work without breaking anything.
"""

import base64
import hashlib

from django.conf import settings

try:
    from cryptography.fernet import Fernet, InvalidToken
    HAS_CRYPTO = True
except ImportError:
    HAS_CRYPTO = False

# A short label placed at the start of every encrypted value.
ENCRYPTED_PREFIX = "enc:"


def _get_lock():
    """Create the Fernet lock using Django's SECRET_KEY."""
    # Fernet needs a 32-byte URL-safe key, so we hash SECRET_KEY with SHA-256.
    key_bytes = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    fernet_key = base64.urlsafe_b64encode(key_bytes)
    return Fernet(fernet_key)


def encrypt_text(plain_text):
    """Encrypt a plain string before saving it to the database."""
    if not plain_text:
        return plain_text

    # Avoid encrypting the same value twice.
    if plain_text.startswith(ENCRYPTED_PREFIX):
        return plain_text

    # If the cryptography library is not installed yet, return as-is.
    if not HAS_CRYPTO:
        return plain_text

    lock = _get_lock()
    locked_bytes = lock.encrypt(plain_text.encode("utf-8"))
    return ENCRYPTED_PREFIX + locked_bytes.decode("utf-8")


def decrypt_text(stored_text):
    """Decrypt a value from the database back into readable text."""
    if not stored_text:
        return stored_text

    # Old values do not start with "enc:", so return them directly.
    if not stored_text.startswith(ENCRYPTED_PREFIX):
        return stored_text

    if not HAS_CRYPTO:
        return ""

    # Remove the "enc:" label and unlock the real value.
    token = stored_text[len(ENCRYPTED_PREFIX):].encode("utf-8")
    lock = _get_lock()
    try:
        return lock.decrypt(token).decode("utf-8")
    except InvalidToken:
        # Happens only if SECRET_KEY changed after this value was saved.
        return ""
