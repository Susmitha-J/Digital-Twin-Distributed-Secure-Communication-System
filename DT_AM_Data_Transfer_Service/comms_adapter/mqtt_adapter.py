# backend/comms_adapter/mqtt_adapter.py
import paho.mqtt.client as mqtt
import json, ssl
from .base import CommsAdapter

class MQTTAdapter(CommsAdapter):
    def __init__(self, broker, port, topic, tls=None):
        self.client = mqtt.Client()
        self.broker = broker
        self.port = port
        self.topic = topic

        if tls:
            self.client.tls_set(
                ca_certs=tls.get("ca_cert"),
                certfile=tls.get("certfile"),
                keyfile=tls.get("keyfile"),
                tls_version=ssl.PROTOCOL_TLS
            )
            self.client.tls_insecure_set(False)

        self.client.connect(self.broker, self.port)

    def send(self, data: dict):
        payload = json.dumps(data)
        self.client.publish(self.topic, payload)
        print(f"MQTTAdapter sent to {self.topic}: {payload}")
        return {"status": "sent"}

    def receive(self):
        def on_message(client, userdata, msg):
            print(f"Received on {msg.topic}: {msg.payload.decode()}")
        self.client.subscribe(self.topic)
        self.client.on_message = on_message
        print("MQTTAdapter listening securely...")
        self.client.loop_forever()
