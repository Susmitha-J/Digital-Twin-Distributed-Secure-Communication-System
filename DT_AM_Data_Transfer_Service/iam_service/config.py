# config.py
import os
import json
from dotenv import load_dotenv

load_dotenv()

class Config:
    # MongoDB for IAM
    MONGO_URI = os.getenv("IAM_MONGO_URI", "mongodb://localhost:27017/IAM")

    # Secret for signing JWTs
    SECRET_KEY = os.getenv("JWT_SECRET", "digitaltwin25")

    # JWT options
    JWT_ALGORITHM = "HS256"
    JWT_EXP_HOURS = int(os.getenv("JWT_EXP_HOURS", "2"))

    # Rate limit storage (Redis recommended in real deployments)
    RATE_LIMIT_STORAGE_URI = os.getenv(
        "RATE_LIMIT_STORAGE_URI",
        "redis://localhost:6379/1",              # or "memorry://"
    )

    # Location / network mapping
    # You can override with ZONE_SUBNETS_JSON env var (JSON string)
    _default_zone_subnets = {
        "plant_A": ["172.21.0.1", "192.168.4.33","172.29.224.1"],
        "plant_B": ["10.0.2.0/24"],
        # Fallback "remote" for testing or unknown IPs
        "remote": ["0.0.0.0/0"],
    }

    raw_zone_subnets = os.getenv("ZONE_SUBNETS_JSON")
    if raw_zone_subnets:
        try:
            ZONE_SUBNETS = json.loads(raw_zone_subnets)
        except json.JSONDecodeError:
            ZONE_SUBNETS = _default_zone_subnets
    else:
        ZONE_SUBNETS = _default_zone_subnets
