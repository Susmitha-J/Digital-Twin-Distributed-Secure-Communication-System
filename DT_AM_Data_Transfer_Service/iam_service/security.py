# security.py
import datetime
import bcrypt
import jwt
import ipaddress
from flask import current_app, request, g
from functools import wraps


def hash_password(raw: str) -> bytes:
    return bcrypt.hashpw(raw.encode("utf-8"), bcrypt.gensalt())


def verify_password(raw: str, hashed: bytes) -> bool:
    return bcrypt.checkpw(raw.encode("utf-8"), hashed)


def get_client_ip():
    """
    Get the best guess of the client's IP address.
    Works for Python clients, browsers, whatever.
    """
    xff = request.headers.get("X-Forwarded-For")
    if xff:
        # XFF can be "client, proxy1, proxy2"
        return xff.split(",")[0].strip()

    x_real_ip = request.headers.get("X-Real-IP")
    if x_real_ip:
        return x_real_ip.strip()

    return request.remote_addr


def resolve_location_from_ip(ip: str):
    """
    Map IP -> logical location like 'plant_A', 'plant_B', 'remote'
    using ZONE_SUBNETS from config.
    """
    zone_subnets = current_app.config.get("ZONE_SUBNETS", {})

    try:
        ip_obj = ipaddress.ip_address(ip)
    except ValueError:
        return None

    for zone, subnets in zone_subnets.items():
        for subnet in subnets:
            try:
                if ip_obj in ipaddress.ip_network(subnet, strict=False):
                    return zone
            except ValueError:
                # Ignore bad subnet config
                continue
    return None


def create_access_token(user_doc, live_location=None) -> str:
    """
    Create JWT containing role, department, clearance_level, and location.
    live_location can override stored user location (for login).
    """
    location = live_location or user_doc.get("location")

    payload = {
        "sub": user_doc["username"],
        "role": user_doc["role"],
        "department": user_doc["department"],
        "clearance_level": user_doc["clearance_level"],
        "location": location,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(
            hours=current_app.config["JWT_EXP_HOURS"]
        ),
        "iat": datetime.datetime.utcnow(),
    }

    return jwt.encode(
        payload,
        current_app.config["SECRET_KEY"],
        algorithm=current_app.config["JWT_ALGORITHM"],
    )


def decode_token(token: str):
    return jwt.decode(
        token,
        current_app.config["SECRET_KEY"],
        algorithms=[current_app.config["JWT_ALGORITHM"]],
    )


def jwt_required(
    required_roles=None,
    min_clearance=None,
    allowed_locations=None,
    enforce_live_location=False,
):
    """
    Decorator to protect routes in ANY service (IAM, DT, AM, Crypto).

    required_roles: list of roles or None
    min_clearance: int or None
    allowed_locations: list of locations or None (compares to token 'location')
    enforce_live_location: if True, recompute location from IP and ensure
                           it matches token.location (except root_admin).
    """
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            auth_header = request.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                return {"message": "Missing or invalid Authorization header"}, 401

            token = auth_header[7:]
            try:
                claims = decode_token(token)
            except jwt.ExpiredSignatureError:
                return {"message": "Token expired"}, 401
            except jwt.InvalidTokenError:
                return {"message": "Invalid token"}, 403

            # Role check
            if required_roles and claims.get("role") not in required_roles:
                return {"message": "Insufficient role"}, 403

            # Clearance check
            if min_clearance is not None:
                try:
                    if int(claims.get("clearance_level", 0)) < min_clearance:
                        return {"message": "Insufficient clearance"}, 403
                except ValueError:
                    return {"message": "Invalid clearance in token"}, 403

            # Token location policy (static)
            if allowed_locations is not None:
                token_loc = claims.get("location")
                if token_loc not in allowed_locations:
                    return {"message": "Location not allowed for this resource"}, 403

            # Live location verification (based on IP)
            if enforce_live_location:
                ip = get_client_ip()
                live_loc = resolve_location_from_ip(ip)
                if not live_loc:
                    return {"message": "Unknown network location"}, 403

                if live_loc != claims.get("location") and claims.get("role") != "root_admin":
                    return {"message": "Location mismatch"}, 403

                claims["live_location"] = live_loc

            g.current_user = claims
            return f(*args, **kwargs)
        return wrapper
    return decorator
