# tests/test_ws_client.py
from web_socket_adapter import WebSocketAdapter


def main():
    adapter = WebSocketAdapter(
        endpoint="ws://localhost:8765/dt/in",
        listen_host=None,
        listen_port=None,
        receive_path=None,
    )

    data = {
        "source": "dt",
        "target": "am",
        "msg": "Hello via WebSocket",
        "value": 999,
    }

    result = adapter.send(data)
    print("Send result:", result)


if __name__ == "__main__":
    main()
