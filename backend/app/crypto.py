"""Encrypts mailbox tokens before they are saved in the database."""

from cryptography.fernet import Fernet, InvalidToken

from backend.app import config

_fernet = Fernet(config.TOKEN_KEY.encode())


def encrypt(text: str) -> str:
    return _fernet.encrypt(text.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _fernet.decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise ValueError("Stored token cannot be decrypted with TRUSTGAP_TOKEN_KEY.") from exc
