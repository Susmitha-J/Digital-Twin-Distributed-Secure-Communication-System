# backend/app.py
import yaml
from comms_adapter.mqtt_adapter import MQTTAdapter
from comms_adapter.http_adapter import HTTPAdapter

def load_adapter():
    with open("config.yaml", "r") as f:
        config = yaml.safe_load(f)

    proto = config["protocol"]
    if proto == "mqtt":
        cfg = config["mqtt"]
        return MQTTAdapter(cfg["broker"], cfg["port"], cfg["topic"], cfg.get("tls"))
    elif proto == "https":
        cfg = config["https"]
        return HTTPAdapter(cfg["endpoint"], cfg.get("tls"))
    else:
        raise ValueError(f"Unsupported protocol: {proto}")

if __name__ == "__main__":
    adapter = load_adapter()
    adapter.send({"data_id": "gcode_123", "sender": "AM-System"})
