# dt_service/encryption_utils.py
import os
import json
from cryptography.fernet import Fernet, InvalidToken

# IMPORTANT: set this in env for both DT and AM so they share the same key
#   export DT_AM_FERNET_KEY="<base64-url-safe-key>"
#
# If not set, this will generate a new key each time, which is BAD for real use.
FERNET_KEY = os.getenv("DT_AM_FERNET_KEY")

if not FERNET_KEY:
    # TODO: remove this in real deployment and force env key
    FERNET_KEY = Fernet.generate_key().decode()
    print("[WARNING] DT_AM_FERNET_KEY not set. Generated ephemeral key, "
          "DT <-> AM will not be able to talk across restarts.")

cipher = Fernet(FERNET_KEY.encode())


def encrypt_payload(inner: dict) -> str:
    """
    Encrypts a Python dict into an opaque string using Fernet.
    """
    data = json.dumps(inner).encode("utf-8")
    token = cipher.encrypt(data)
    return token.decode("utf-8")


def decrypt_payload(token: str) -> dict:
    """
    Decrypts a Fernet token back into a dict.
    """
    try:
        data = cipher.decrypt(token.encode("utf-8"))
        return json.loads(data.decode("utf-8"))
    except InvalidToken as e:
        raise ValueError("Invalid encrypted payload") from e


def build_wire_message(msg_type: str, inner: dict) -> dict:
    """
    Wrap inner payload into a wire format to send via comms_adapter.
    """
    encrypted = encrypt_payload(inner)
    return {
        "type": msg_type,          # e.g. "command", "gcode", "sensor"
        "alg": "fernet",
        "payload": encrypted,
    }
