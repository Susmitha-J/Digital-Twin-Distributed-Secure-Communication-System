# backend/comms-adapter/http_adapter.py
import requests
from .base import CommsAdapter

class HTTPAdapter(CommsAdapter):
    def __init__(self, endpoint=None):
        self.endpoint = endpoint or "http://localhost:5002/receive"
        print(f"HTTPAdapter initialized with endpoint: {self.endpoint}")

    def send(self, data: dict) -> dict:
        files = {"file": data["file"]}
        payload = {
            "data_id": data.get("data_id"),
            "sender": data.get("sender"),
            "transaction_id": data.get("transaction_id"),
            "file_hash": data.get("file_hash"),
            "owner": data.get("owner"),
            "request_id": data.get("request_id"),
            "experiment_id": data.get("experiment_id"),
        }
        print(f"Sending data to {self.endpoint} with payload: {payload.keys()}")
        response = requests.post(self.endpoint, files=files, data=payload)
        print("HTTPAdapter send response:", response.status_code, response.text)
        result = response.json()
        result["_http_status"] = response.status_code
        return result

    def receive(self):
        # Not really needed for HTTP push style
        return None


