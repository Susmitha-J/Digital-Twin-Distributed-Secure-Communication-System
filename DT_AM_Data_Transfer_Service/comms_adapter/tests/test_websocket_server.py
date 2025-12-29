# tests/test_ws_server.py
from web_socket_adapter import WebSocketAdapter  # same style as your MQTT tests


def handle_message(payload: bytes):
    text = payload.decode(errors="ignore")
    print(f"[Callback] WebSocket server received payload: {text}")


def main():
    adapter = WebSocketAdapter(
        endpoint=None,               # server doesn't need endpoint
        listen_host="localhost",
        listen_port=8765,
        receive_path="/dt/in",
    )
    adapter.receive(callback=handle_message)


if __name__ == "__main__":
    main()
