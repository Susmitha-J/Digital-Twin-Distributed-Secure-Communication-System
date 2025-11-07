# backend/comms_adapter/http_adapter.py
import requests
from .base import CommsAdapter

class HTTPSAdapter(CommsAdapter):
    def __init__(self, endpoint, tls=None):
        self.endpoint = endpoint
        self.tls = tls

    def send(self, data: dict):
        files = {"file": data["file"]}
        payload = {
            "data_id": data.get("data_id"),
            "sender": data.get("sender")
        }

        cert = None
        if self.tls:
            cert = (self.tls.get("certfile"), self.tls.get("keyfile"))

        response = requests.post(
            self.endpoint,
            files=files,
            data=payload,
            cert=cert,
            verify=self.tls.get("certfile") if self.tls else True
        )
        print("HTTPSAdapter send response:", response.status_code, response.text)
        return response.json()

    def receive(self):
        return None
