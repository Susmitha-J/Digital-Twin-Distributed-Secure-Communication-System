# comms_adapter/coap_adapter.py
import asyncio
import aiocoap
import aiocoap.resource as resource

from .base import CommsAdapter


class CoAPAdapter(CommsAdapter):
    def __init__(self, endpoint=None, listen_port=None, receive_resource=None):
        """
        :param endpoint: The CoAP URI to send to, e.g. 'coap://localhost:5683/dt/sensordata'
        :param listen_port: Port for the server to listen on, e.g. 5683 (int)
        :param receive_resource: Path for resource to listen for POSTs, e.g., '/dt/sensordata'
        """
        self.endpoint = endpoint
        self.listen_port = listen_port
        self.receive_resource = receive_resource
        print(f"CoAPAdapter initialized with endpoint: {self.endpoint}")

    # ------------------------------------------------------------------ #
    # SEND
    # ------------------------------------------------------------------ #

    def send(self, data: dict) -> dict:
        """Send data via CoAP POST. Returns a simple result dict."""
        if not self.endpoint:
            raise ValueError("CoAPAdapter.send called without endpoint set")
        print(f"CoAPAdapter sending data to {self.endpoint}")
        return asyncio.run(self._async_send(data))

    async def _async_send(self, data: dict) -> dict:
        print(f"CoAPAdapter _async_send with data keys: {list(data.keys())}")
        context = await aiocoap.Context.create_client_context()

        # Build payload
        if "file" in data and hasattr(data["file"], "read"):
            payload = data["file"].read() if data["file"] else b""
        elif "file" in data and isinstance(data["file"], bytes):
            payload = data["file"]
        elif "command" in data:
            payload = str(data["command"]).encode()
        elif "sensor" in data:
            payload = str(data["sensor"]).encode()
        else:
            payload = str(data).encode()

        print(f"CoAPAdapter payload size: {len(payload)} bytes")

        request = aiocoap.Message(
            code=aiocoap.POST,
            uri=self.endpoint,
            payload=payload,
        )

        print("Sending CoAP request...")
        response = await context.request(request).response
        text_payload = response.payload.decode(errors="ignore")
        print(
            f"CoAP send response: "
            f"success={response.code.is_successful()} "
            f"code={response.code} "
            f"payload='{text_payload}'"
        )

        return {
            "success": bool(response.code.is_successful()),
            "code": str(response.code),
            "payload": text_payload,
        }

    # ------------------------------------------------------------------ #
    # RECEIVE
    # ------------------------------------------------------------------ #

    def receive(self, callback=None):
        """
        Receive incoming POSTs. The callback(payload: bytes) will be called on each message.
        Runs the CoAP server forever. Use from a separate process or terminal.
        """
        if not self.listen_port or not self.receive_resource:
            raise ValueError("CoAPAdapter.receive requires listen_port and receive_resource")

        async def _run_server():
            class GenericReceiver(resource.Resource):
                async def render_post(inner_self, request):
                    msg = request.payload.decode(errors="ignore")
                    print(f"CoAP receive raw payload: {msg}")
                    if callback:
                        callback(request.payload)
                    return aiocoap.Message(payload=b"OK")

            root = resource.Site()
            resource_path = [p for p in self.receive_resource.strip("/").split("/") if p]
            root.add_resource(resource_path, GenericReceiver())

            print(
                f"CoAP server listening on port {self.listen_port}, "
                f"resource: {self.receive_resource}"
            )

            await aiocoap.Context.create_server_context(
                root, bind=("localhost", self.listen_port)
            )

            # Run forever
            await asyncio.get_event_loop().create_future()

        print("Starting CoAP server...")
        asyncio.run(_run_server())
