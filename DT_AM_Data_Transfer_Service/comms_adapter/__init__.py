# backend/comms-adapter/__init__.py
import yaml
from .http_adapter import HTTPAdapter
from .mqtt_adapter import MQTTAdapter
from .coap_adapter import CoAPAdapter 
import os

def load_adapter(config_file):
    abs_path = os.path.abspath(config_file)
    with open(abs_path, "r") as f:
        config = yaml.safe_load(f)

    protocol = config.get("protocol", "http").lower()
    if protocol == "http":
        print("call came for HTTP")
        return HTTPAdapter(config.get("endpoint"))
    elif protocol == "mqtt":
        print("call came for MQTT")
        return MQTTAdapter(config.get("broker"), config.get("topic"))
    elif protocol == "coap":
        print("call came for CoAP")
        coap_config = config.get("coap", {})
        return CoAPAdapter(
            endpoint=coap_config.get("send_endpoint"),
            listen_port=coap_config.get("bind_port", 5683),
            receive_resource=coap_config.get("receive_resource", "/dt/sensordata"),
        )
    else:
        raise ValueError(f"Unsupported protocol: {protocol}")
