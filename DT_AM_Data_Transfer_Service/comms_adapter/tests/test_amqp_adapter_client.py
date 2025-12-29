# tests/test_amqp_client.py
from amqp_adapter import AMQPAdapter


def main():
    adapter = AMQPAdapter(
        host="localhost",
        port=5672,
        queue="dt_am_queue",
        username="dtuser",
        password="dtpass",
    )

    payload = {
        "source": "dt",
        "target": "am",
        "msg": "Hello via AMQP",
        "value": 123,
    }

    result = adapter.send(payload)
    print("Send result:", result)


if __name__ == "__main__":
    main()
