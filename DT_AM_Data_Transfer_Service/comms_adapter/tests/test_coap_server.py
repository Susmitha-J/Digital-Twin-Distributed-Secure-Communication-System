# comms_adapter/coap_server_test.py
from coap_adapter import CoAPAdapter


def handle_payload(payload: bytes):
    text = payload.decode(errors="ignore")
    print(f"[Callback] Received payload: {text}")


if __name__ == "__main__":
    adapter = CoAPAdapter(
        endpoint=None,
        listen_port=5683,
        receive_resource="/dt/sensordata",
    )
    adapter.receive(callback=handle_payload)
