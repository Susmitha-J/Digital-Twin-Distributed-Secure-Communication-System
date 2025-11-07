from mqtt_adapter import MQTTAdapter
import time
import os
import sys

BROKER = "mqtt-broker"
PORT = 8883 # Standard port for MQTT over TLS
TOPIC = "test/topic"

TLS_CONFIG = {
    "ca_cert": "certs/ca/ca.crt",
    "certfile": "certs/clients/client.crt",
    "keyfile": "certs/clients/client.key"
}

def test_send():
    adapter = MQTTAdapter(BROKER, PORT, TOPIC, tls=TLS_CONFIG)
    data = {"msg": "Hello, MQTT Secure!"}
    adapter.send(data)
    print("Message sent.")

def test_receive():
    adapter = MQTTAdapter(BROKER, PORT, TOPIC, tls=TLS_CONFIG)
    adapter.receive()  # Will listen forever, so best for manual/integration test

if __name__ == "__main__":
    import threading

    # Start receiver in a thread
    recv_thread = threading.Thread(target=test_receive, daemon=True)
    recv_thread.start()
    time.sleep(2)  # Allow recv to start

    # Send a test message
    test_send()
    time.sleep(2)
