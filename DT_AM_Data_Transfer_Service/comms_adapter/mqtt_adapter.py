# backend/comms_adapter/mqtt_adapter.py
import json
import ssl
import paho.mqtt.client as mqtt

from .base import CommsAdapter


class MQTTAdapter(CommsAdapter):
    def __init__(self, broker, port, topic, tls=None,
                 client_id: str | None = None,
                 username: str | None = None,
                 password: str | None = None,
                 qos: int = 1,
                 keepalive: int = 60):
        self.broker = broker
        self.port = port
        self.topic = topic
        self.qos = qos
        self.keepalive = keepalive

        self.client = mqtt.Client(client_id=client_id)

        if username:
            self.client.username_pw_set(username, password)

        # TLS is OPTIONAL. For mqtt-broker-dev you just pass tls=None.
        if tls:
            self.client.tls_set(
                ca_certs=tls.get("ca_cert"),
                certfile=tls.get("certfile"),
                keyfile=tls.get("keyfile"),
                tls_version=tls.get("tls_version", ssl.PROTOCOL_TLS_CLIENT),
            )
            self.client.tls_insecure_set(bool(tls.get("insecure", False)))

        # Optional: callbacks for logging
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect

        # Connect and start background network loop
        self.client.connect(self.broker, self.port, keepalive=self.keepalive)
        self.client.loop_start()

    # ------------------------------------------------------------------ #
    # Callbacks
    # ------------------------------------------------------------------ #
    def _on_connect(self, client, userdata, flags, rc, properties=None):
        print(f"[MQTTAdapter] Connected to {self.broker}:{self.port} rc={rc}")

    def _on_disconnect(self, client, userdata, rc, properties=None):
        print(f"[MQTTAdapter] Disconnected rc={rc}")

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #
    def send(self, data: dict):
        payload = json.dumps(data)
        result = self.client.publish(self.topic, payload=payload, qos=self.qos)
        result.wait_for_publish()
        print(f"MQTTAdapter sent to {self.topic}: {payload}")
        return {"status": "sent", "rc": result.rc}

    def receive(self, callback=None):
        """
        Subscribe and listen forever.
        If callback is provided, it will be called with msg.payload (bytes) for each message.
        """
        def on_message(client, userdata, msg):
            print(f"[MQTTAdapter] Received on {msg.topic}: {msg.payload.decode(errors='ignore')}")
            if callback:
                callback(msg.payload)

        self.client.subscribe(self.topic, qos=self.qos)
        self.client.on_message = on_message
        print(f"MQTTAdapter listening on topic {self.topic}...")
        self.client.loop_forever()
