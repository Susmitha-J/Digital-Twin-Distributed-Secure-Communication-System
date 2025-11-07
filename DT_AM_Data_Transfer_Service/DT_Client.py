#!/usr/bin/env python3
"""
DT Client for your Flask backend
--------------------------------
Features:
- register
- login (stores JWT in memory and optional file)
- list gcodes
- upload gcode (multipart, with material)
- send gcode to AM (by filename)

Usage examples:
  python dt_client.py register --username admin1 --password pass123 \
      --role admin --department MFG --clearance 3
  python dt_client.py login --username admin1 --password pass123 --save-token
  python dt_client.py list
  python dt_client.py upload path/to/file.gcode --material PLA
  python dt_client.py send --file-name file.gcode

Set a different backend URL with --base-url or BACKEND_BASE_URL env var.
"""
import argparse
import json
import os
import sys
from pathlib import Path
from typing import Optional

import requests

DEFAULT_BASE_URL = os.getenv("BACKEND_BASE_URL", "http://127.0.0.1:5000")
TOKEN_PATH = Path(os.getenv("DTCLIENT_TOKEN_FILE", ".dtclient_token"))


class DTClient:
    def __init__(self, base_url: str = DEFAULT_BASE_URL, token: Optional[str] = None):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self._token = token or self._load_token_from_disk()

    # -------------------- token helpers --------------------
    def _auth_header(self) -> dict:
        return {"Authorization": f"Bearer {self._token}"} if self._token else {}

    def _save_token_to_disk(self) -> None:
        if self._token:
            TOKEN_PATH.write_text(self._token.strip(), encoding="utf-8")

    def _load_token_from_disk(self) -> Optional[str]:
        if TOKEN_PATH.exists():
            return TOKEN_PATH.read_text(encoding="utf-8").strip()
        return None

    # -------------------- API calls --------------------
    def register(self, username: str, password: str, role: str, department: str, clearance_level: int):
        url = f"{self.base_url}/register"
        payload = {
            "username": username,
            "password": password,
            "role": role,
            "department": department,
            "clearance_level": clearance_level,
        }
        r = self.session.post(url, json=payload, timeout=30)
        self._print_response(r)

    def login(self, username: str, password: str, save: bool = False):
        url = f"{self.base_url}/login"
        r = self.session.post(url, json={"username": username, "password": password}, timeout=30)
        self._print_response(r)
        r.raise_for_status()
        data = r.json()
        token = data.get("token")
        if not token:
            raise SystemExit("Login did not return a token.")
        self._token = token
        if save:
            self._save_token_to_disk()
        print("\n✅ Logged in. Token set" + (" and saved to .dtclient_token" if save else "") + ".")

    def list_gcodes(self):
        self._require_token()
        url = f"{self.base_url}/gcodes"
        r = self.session.get(url, headers=self._auth_header(), timeout=30)
        self._print_response(r)
        if r.ok:
            items = r.json().get("gcodes", [])
            if not items:
                print("(no files)")
            for i, item in enumerate(items, start=1):
                print(f"{i:2d}. {item.get('filename')}  | hash={item.get('file_hash')} | material={item.get('material')} | uploaded_by={item.get('user')}")

    def upload_gcode(self, file_path: Path, material: str):
        self._require_token()
        url = f"{self.base_url}/upload-gcode"
        if not file_path.exists():
            raise SystemExit(f"File not found: {file_path}")
        files = {"file": (file_path.name, file_path.read_bytes())}
        data = {"material": material}
        headers = self._auth_header()
        r = self.session.post(url, files=files, data=data, headers=headers, timeout=120)
        self._print_response(r)
        if r.ok:
            j = r.json()
            print(f"\n✅ Uploaded & encrypted. IPFS hash: {j.get('file_hash')}, CP-ABE data_id: {j.get('data_id')}")

    def send_gcode(self, file_name: str):
        self._require_token()
        url = f"{self.base_url}/send-gcode"
        headers = self._auth_header()
        r = self.session.post(url, json={"file_name": file_name}, headers=headers, timeout=120)
        self._print_response(r)
        if r.ok:
            print("\n✅ Send request accepted by backend.")

    # -------------------- utils --------------------
    def _print_response(self, r: requests.Response):
        status = f"HTTP {r.status_code}"
        try:
            body = r.json()
            pretty = json.dumps(body, indent=2)
        except Exception:
            pretty = r.text
        print(f"\n{status} from {r.request.method} {r.url}\n{pretty}\n")

    def _require_token(self):
        if not self._token:
            raise SystemExit("No token found. Run `login` first or provide --token.")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="DT Client for Flask backend")
    p.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"Backend base URL (default: {DEFAULT_BASE_URL})")
    p.add_argument("--token", default=None, help="JWT token to use (overrides saved token)")

    sub = p.add_subparsers(dest="cmd", required=True)

    # register
    sp = sub.add_parser("register", help="Create a user")
    sp.add_argument("--username", required=True)
    sp.add_argument("--password", required=True)
    sp.add_argument("--role", required=True, choices=["admin", "user"], help="Must be 'admin' for uploads/sends in current backend")
    sp.add_argument("--department", default="Engineering")
    sp.add_argument("--clearance", type=int, default=2, help="Integer clearance level; >=2 required for upload/send")

    # login
    sp = sub.add_parser("login", help="Authenticate and store token")
    sp.add_argument("--username", required=True)
    sp.add_argument("--password", required=True)
    sp.add_argument("--save-token", action="store_true", help=f"Save token to {TOKEN_PATH}")

    # list
    sub.add_parser("list", help="List available GCode files")

    # upload
    sp = sub.add_parser("upload", help="Upload a .gcode file")
    sp.add_argument("file", type=Path)
    sp.add_argument("--material", default="Unknown")

    # send
    sp = sub.add_parser("send", help="Send a GCode to AM by filename")
    sp.add_argument("--file-name", required=True, help="Filename as stored in DB (e.g., example.gcode)")

    return p


def main(argv=None):
    argv = argv or sys.argv[1:]
    args = build_parser().parse_args(argv)

    client = DTClient(base_url=args.base_url, token=args.token)

    if args.cmd == "register":
        client.register(
            username=args.username,
            password=args.password,
            role=args.role,
            department=args.department,
            clearance_level=args.clearance,
        )
    elif args.cmd == "login":
        client.login(args.username, args.password, save=args.save_token)
    elif args.cmd == "list":
        client.list_gcodes()
    elif args.cmd == "upload":
        client.upload_gcode(args.file, args.material)
    elif args.cmd == "send":
        client.send_gcode(args.file_name)
    else:
        raise SystemExit("Unknown command")


if __name__ == "__main__":
    main()
