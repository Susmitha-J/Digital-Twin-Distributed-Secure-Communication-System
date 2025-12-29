# encryption_utils.py
import os
import json
from cryptography.fernet import Fernet, InvalidToken

FERNET_KEY = os.getenv("DT_AM_FERNET_KEY")

if not FERNET_KEY:
    FERNET_KEY = Fernet.generate_key().decode()
    print("[WARNING] DT_AM_FERNET_KEY not set, using ephemeral key (DT/AM won't match across restarts).")

_cipher = Fernet(FERNET_KEY.encode())


def encrypt_payload(inner: dict) -> str:
    data = json.dumps(inner).encode("utf-8")
    token = _cipher.encrypt(data)
    return token.decode("utf-8")


def decrypt_payload(token: str) -> dict:
    try:
        data = _cipher.decrypt(token.encode("utf-8"))
        return json.loads(data.decode("utf-8"))
    except InvalidToken as e:
        raise ValueError("Invalid encrypted payload") from e


def build_wire_message(msg_type: str, inner: dict) -> dict:
    encrypted = encrypt_payload(inner)
    return {
        "type": msg_type,
        "alg": "fernet",
        "payload": encrypted,
    }
