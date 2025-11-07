# comms_adapter/coap_adapter.py
import asyncio
import aiocoap
import aiocoap.resource as resource
from .base import CommsAdapter
from flask import jsonify

class CoAPAdapter(CommsAdapter):
    def __init__(self, endpoint=None, listen_port=None, receive_resource=None):
        """
        :param endpoint: The CoAP URI to send to, e.g. 'coap://localhost:5683/some/resource'
        :param listen_port: Port for the server to listen on, e.g. 5683 (int)
        :param receive_resource: Path for resource to listen for POSTs, e.g., '/dt/sensordata'
        """
        self.endpoint = endpoint 
        self.listen_port = listen_port
        self.receive_resource = receive_resource
        print(f"CoAPAdapter initialized with endpoint: {self.endpoint}")

    def send(self, data: dict) -> dict:
        """Send data via CoAP POST. Data can contain a 'file', 'command', or 'sensor' key."""
        print(f"CoAPAdapter sending data to {self.endpoint}")
        return asyncio.run(self._async_send(data))
        

    async def _async_send(self, data: dict):
        print(f"CoAPAdapter _async_send with data keys: {list(data.keys())}")
        context = await aiocoap.Context.create_client_context()
        # Encode payload for example as bytes
        # Detect what kind of data is being sent for clarity
        if "file" in data and hasattr(data["file"], "read"):
            payload = data["file"].read() if data["file"] else b''
        elif "file" in data and isinstance(data["file"], bytes):
            payload = data["file"]
        elif "command" in data:
            payload = str(data["command"]).encode()
        elif "sensor" in data:
            payload = str(data["sensor"]).encode()
        else:
            payload = str(data).encode()

        print(f"CoAPAdapter payload size: {len(payload)} bytes")

        request = aiocoap.Message(code=aiocoap.POST, uri=self.endpoint, payload=payload)
        print("Sending CoAP request...")
        response = await context.request(request).response
        print(f"CoAP send response: {response.code.is_successful()} {response.code} {response.payload.decode(errors='ignore')}")
        if response.code.is_successful():
            
            response_dict = {
                "message": "Success",
                "code": "2.04 Changed",
                "payload": "OK"
            }
            # To send HTTP 200 (OK) in the result:
            return jsonify(response_dict), 200
        else:
            response_dict = {
                "message": "Failed",
                "code": str(response.code),
                "payload": response.payload.decode(errors='ignore')
            }
            # To send HTTP 500 (Internal Server Error) in the result:
            return jsonify(response_dict), 500

    def receive(self, callback=None):
        """
        Receive incoming POSTs. The callback(payload: bytes) will be called on each message.
        Runs the CoAP server forever. Use from a separate process/thread!
        """
        async def _run_server():
            class GenericReceiver(resource.Resource):
                async def render_post(self, request):
                    print(f"CoAP receive: {request.payload.decode(errors='ignore')}")
                    if callback:
                        callback(request.payload)
                    return aiocoap.Message(payload=b"OK")

            root = resource.Site()
            # Strip leading slash from resource path for add_resource
            resource_path = [p for p in self.receive_resource.strip('/').split('/') if p]
            root.add_resource(resource_path, GenericReceiver())
            print(f"CoAP server listening on port {self.listen_port}, resource: {self.receive_resource}")
            await aiocoap.Context.create_server_context(root, bind=('localhost', self.listen_port))
            await asyncio.get_event_loop().create_future()  # Run forever
        print("Starting CoAP server...")
        asyncio.run(_run_server())


