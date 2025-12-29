# amqp_adapter.py
import json
import pika

from base import CommsAdapter  # same style as your other adapters


class AMQPAdapter(CommsAdapter):
    """
    Simple AMQP (RabbitMQ) adapter using pika.BlockingConnection.

    - For send(): publish to a queue via default exchange ('')
    - For receive(): consume messages from a queue and call callback
    """

    def __init__(
        self,
        host: str,
        port: int,
        queue: str,
        username: str | None = None,
        password: str | None = None,
        durable: bool = True,
    ):
        self.host = host
        self.port = int(port)
        self.queue = queue
        self.durable = durable

        print(
            f"AMQPAdapter initializing: host={self.host}, port={self.port}, queue={self.queue}"
        )

        # Credentials
        if username and password:
            credentials = pika.PlainCredentials(username, password)
        else:
            credentials = None

        params = pika.ConnectionParameters(
            host=self.host,
            port=self.port,
            credentials=credentials,
        )

        self.connection = pika.BlockingConnection(params)
        self.channel = self.connection.channel()

        # Declare queue (idempotent)
        self.channel.queue_declare(queue=self.queue, durable=self.durable)
        print("AMQPAdapter connected and queue declared.")

    # ---------------------- SEND ---------------------- #

    def send(self, data: dict) -> dict:
        """
        Publish a JSON-encoded message to the queue.
        """
        payload = json.dumps(data)
        print(f"AMQPAdapter sending to queue '{self.queue}': {payload}")

        self.channel.basic_publish(
            exchange="",              # default direct exchange
            routing_key=self.queue,   # send directly to queue
            body=payload.encode("utf-8"),
        )

        return {"status": "sent", "queue": self.queue, "payload": payload}

    # --------------------- RECEIVE -------------------- #

    def receive(self, callback=None):
        """
        Start consuming messages from the queue.

        callback(body: bytes) will be called for each message.
        This call blocks (start_consuming).
        """
        print(f"AMQPAdapter starting consumer on queue '{self.queue}'")

        def _on_message(ch, method, properties, body: bytes):
            text = body.decode(errors="ignore")
            print(f"AMQPAdapter received from '{self.queue}': {text}")
            if callback:
                callback(body)
            # auto_ack is True below, so we don't manually ack

        self.channel.basic_consume(
            queue=self.queue,
            on_message_callback=_on_message,
            auto_ack=True,
        )

        print("AMQPAdapter waiting for messages. Press Ctrl+C to stop.")
        try:
            self.channel.start_consuming()
        except KeyboardInterrupt:
            print("AMQPAdapter: stopping consumer.")
            self.channel.stop_consuming()
        finally:
            if not self.connection.is_closed:
                self.connection.close()
