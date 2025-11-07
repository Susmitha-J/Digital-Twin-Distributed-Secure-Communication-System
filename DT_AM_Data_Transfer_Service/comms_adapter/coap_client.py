import asyncio
from aiocoap import Context, Message, GET

async def main():
    protocol = await Context.create_client_context()
    request = Message(code=GET, uri='coap://localhost:5683/dt')
    response = await protocol.request(request).response
    print(response.payload.decode())

if __name__ == "__main__":
    asyncio.run(main())
