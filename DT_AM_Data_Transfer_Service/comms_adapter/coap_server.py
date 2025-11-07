import asyncio
import aiocoap.resource as resource
from aiocoap import Context, Message

class DTResource(resource.Resource):
    async def render_get(self, request):
        return Message(payload=b"Hello from DTResource")
    async def render_post(self, request):
        return Message(payload=b"Received data: " + request.payload)

def main():
    root = resource.Site()
    root.add_resource(['dt'], DTResource())
    # EXPLICITLY specify bind address (localhost, all IPv4 interfaces)
    asyncio.get_event_loop().run_until_complete(
        Context.create_server_context(root, bind=('localhost', 5683))
    )
    print("CoAP server running on coap://localhost:5683/dt")
    asyncio.get_event_loop().run_forever()

if __name__ == "__main__":
    main()
