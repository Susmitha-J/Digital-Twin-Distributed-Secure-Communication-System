# tests/test_amqp_server.py
from amqp_adapter import AMQPAdapter


def handle_message(body: bytes):
    text = body.decode(errors="ignore")
    print(f"[Callback] AMQP message body: {text}")


def main():
    adapter = AMQPAdapter(
        host="localhost",
        port=5672,
        queue="dt_am_queue",
        username="dtuser",
        password="dtpass",
    )
    adapter.receive(callback=handle_message)


if __name__ == "__main__":
    main()
