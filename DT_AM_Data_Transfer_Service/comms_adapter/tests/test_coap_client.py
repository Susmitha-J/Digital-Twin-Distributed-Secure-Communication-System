# comms_adapter/coap_client_test.py
from coap_adapter import CoAPAdapter


if __name__ == "__main__":
    # This must match the server's listen_port and receive_resource
    adapter = CoAPAdapter(
        endpoint="coap://localhost:5683/dt/sensordata",
        listen_port=None,
        receive_resource=None,
    )

    data = {
        "sensor": {
            "temp": 26.5,
            "pressure": 101.3,
        }
    }

    result = adapter.send(data)
    print("Send result:", result)
