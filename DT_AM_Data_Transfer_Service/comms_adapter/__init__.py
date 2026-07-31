import os
import yaml

from .http_adapter import HTTPAdapter
from .mqtt_adapter import MQTTAdapter
from .coap_adapter import CoAPAdapter
from .web_socket_adapter import WebSocketAdapter  # your websocket adapter
from .amqp_adapter import AMQPAdapter            # your amqp adapter


def _build_adapter_from_config(cfg: dict):
    """
    Build a concrete adapter instance from a flat config dict that
    already contains a 'protocol' key and protocol-specific fields.
    """
    protocol = (cfg.get("protocol") or "").lower()

    if protocol == "http":
        print("call came for HTTP")
        return HTTPAdapter(cfg.get("endpoint"))

    elif protocol == "mqtt":
        print("call came for MQTT")
        return MQTTAdapter(
            cfg.get("broker"),
            cfg.get("port"),
            cfg.get("topic"),
        )

    elif protocol == "coap":
        print("call came for CoAP")
        coap_cfg = cfg.get("coap", cfg)
        return CoAPAdapter(
            endpoint=coap_cfg.get("send_endpoint"),
            listen_port=coap_cfg.get("bind_port", 5683),
            receive_resource=coap_cfg.get("receive_resource", "/dt/sensordata"),
        )

    elif protocol == "websocket":
        print("call came for WebSocket")
        ws_cfg = cfg.get("websocket", cfg)
        return WebSocketAdapter(
            endpoint=ws_cfg.get("send_endpoint"),
            listen_host=ws_cfg.get("listen_host"),
            listen_port=ws_cfg.get("listen_port"),
            receive_path=ws_cfg.get("receive_path", "/"),
        )

    elif protocol == "amqp":
        print("call came for AMQP")
        return AMQPAdapter(
            host=cfg.get("host", "localhost"),
            port=cfg.get("port", 5672),
            queue=cfg.get("queue", "dt_am_queue"),
            username=cfg.get("username"),
            password=cfg.get("password"),
        )

    else:
        raise ValueError(f"Unsupported or missing protocol in config: {protocol!r}")


def load_adapter(config_file: str, direction: str | None = None):
    """
    Load a communication adapter from a YAML config file.
    """
    abs_path = os.path.abspath(config_file)
    with open(abs_path, "r") as f:
        root = yaml.safe_load(f) or {}

    # If direction is not provided, treat as old flat config
    if direction is None:
        # Flat style: top-level has protocol and protocol-specific fields,
        # but no nested protocol blocks like root['mqtt']
        if "protocol" in root and not any(
            k in root for k in ("mqtt", "http", "coap", "amqp", "websocket")
        ):
            cfg = root
            return _build_adapter_from_config(cfg)

        # Selector style: protocol: http plus separate http/mqtt blocks.
        active_proto = str(root.get("protocol", "")).lower()
        proto_cfg = root.get(active_proto)
        if active_proto and isinstance(proto_cfg, dict):
            return _build_adapter_from_config(
                {"protocol": active_proto, **proto_cfg}
            )

        raise ValueError(
            f"Structured config detected in {config_file}, but direction=None. "
            f"Call load_adapter(config_file, direction='from_dt'|'to_dt')."
        )

    # New structured mode: protocol chosen at top, direction selects from/to
    direction = direction.lower()

    # Active protocol name from top-level key
    active_proto = (root.get("protocol") or "").lower()
    if not active_proto:
        raise ValueError(f"No 'protocol' key found in {config_file}")

    # Find the block for that protocol, case-insensitive
    proto_block = None
    for key, value in root.items():
        if key.lower() == active_proto:
            proto_block = value
            break

    if not isinstance(proto_block, dict):
        raise ValueError(
            f"Config for protocol '{active_proto}' not found or invalid in {config_file}"
        )

    # Find direction block (from_dt / to_dt), case-insensitive
    dir_cfg = None
    for key, value in proto_block.items():
        if key.lower() == direction:
            dir_cfg = value
            break

    if dir_cfg is None:
        raise ValueError(
            f"Direction '{direction}' not found under protocol '{active_proto}' in {config_file}"
        )

    cfg = dir_cfg or {}
    # Ensure protocol field present for builder
    if "protocol" not in cfg:
        cfg = {"protocol": active_proto, **cfg}

    return _build_adapter_from_config(cfg)
