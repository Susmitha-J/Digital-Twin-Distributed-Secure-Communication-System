# comms_adapter/websocket_adapter.py
import asyncio
import json
import websockets
from websockets import WebSocketServerProtocol

from .base import CommsAdapter


class WebSocketAdapter(CommsAdapter):
    """
    Simple WebSocket adapter for send / receive.

    - For send(): set endpoint like 'ws://localhost:8765/dt/in'
    - For receive(): set listen_host, listen_port, and optionally receive_path
    """

    def __init__(self, endpoint=None, listen_host=None, listen_port=None, receive_path="/"):
        self.endpoint = endpoint
        self.listen_host = listen_host
        self.listen_port = listen_port
        self.receive_path = receive_path or "/"

        print(
            f"WebSocketAdapter initialized with endpoint={self.endpoint}, "
            f"listen_host={self.listen_host}, listen_port={self.listen_port}, "
            f"receive_path={self.receive_path}"
        )

    # ---------------------- SEND ---------------------- #

    def send(self, data: dict) -> dict:
        """
        Connect as a WebSocket client and send a JSON payload once.
        """
        if not self.endpoint:
            raise ValueError("WebSocketAdapter.send called without endpoint set")
        print(f"WebSocketAdapter sending to {self.endpoint} with keys: {list(data.keys())}")
        return asyncio.run(self._async_send(data))

    async def _async_send(self, data: dict) -> dict:
        payload = json.dumps(data)
        print(f"WebSocketAdapter payload: {payload}")

        try:
            async with websockets.connect(self.endpoint) as websocket:
                await websocket.send(payload)
                # Optional: try to receive a response, but we don't require it
                try:
                    reply = await asyncio.wait_for(websocket.recv(), timeout=1.0)
                    print(f"WebSocketAdapter received reply: {reply}")
                    return {"success": True, "sent": payload, "reply": reply}
                except asyncio.TimeoutError:
                    print("WebSocketAdapter: no reply (timeout), assuming fire-and-forget")
                    return {"success": True, "sent": payload, "reply": None}
        except Exception as e:
            print(f"WebSocketAdapter send error: {e}")
            return {"success": False, "error": str(e)}

    # --------------------- RECEIVE -------------------- #

    def receive(self, callback=None):
            """
            Start a WebSocket server and receive messages forever.

            callback(message_bytes: bytes) will be called for each text frame received.
            """
            if not self.listen_host or not self.listen_port:
                raise ValueError("WebSocketAdapter.receive requires listen_host and listen_port")

            async def handler(websocket: WebSocketServerProtocol):
                # path is now available as websocket.path instead of a second arg
                path = getattr(websocket, "path", "")
                print(f"WebSocket server got connection on path: {path}")
                async for message in websocket:
                    print(f"WebSocket server received message: {message}")
                    if callback:
                        callback(message.encode())
                    await websocket.send("ACK")

            async def run_server():
                print(
                    f"WebSocket server listening on {self.listen_host}:{self.listen_port}, "
                    f"path {self.receive_path}"
                )
                async with websockets.serve(
                    handler,
                    self.listen_host,
                    self.listen_port,
                ):
                    # Run forever
                    await asyncio.Future()

            print("Starting WebSocket server...")
            asyncio.run(run_server())
