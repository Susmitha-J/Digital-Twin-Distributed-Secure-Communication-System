# routes_auth.py
from flask import Blueprint, request, jsonify, g
from models import find_user_by_username, create_user, get_users_collection
from security import (
    hash_password,
    verify_password,
    create_access_token,
    jwt_required,
    get_client_ip,
    resolve_location_from_ip,
)
from rate_limit import limiter, login_rate_key, register_rate_key

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/register", methods=["POST"])
@limiter.limit("1 per minute", key_func=register_rate_key)
@limiter.limit("5 per hour", key_func=register_rate_key)
def register_customer():
    """
    Public registration for customers only.
    """
    data = request.get_json() or {}
    username = data.get("username")
    password = data.get("password")
    location = data.get("location")  # logical location label, e.g. "remote"

    if not username or not password or not location:
        return jsonify({"message": "Missing username, password or location"}), 400

    if find_user_by_username(username):
        return jsonify({"message": "User already exists"}), 400

    role = "customer"
    department = "External"
    clearance_level = 1

    hashed_pw = hash_password(password)
    create_user(username, hashed_pw, role, department, clearance_level, location)

    return jsonify({"message": "Customer registered successfully"}), 201


@auth_bp.route("/login", methods=["POST"])
@limiter.limit("1 per minute", key_func=login_rate_key)
@limiter.limit("5 per hour", key_func=login_rate_key)
def login():
    """
    Login for any role.
    IAM derives current network location from request IP.
    """
    data = request.get_json() or {}
    username = data.get("username")
    password = data.get("password")

    if not username or not password:
        return jsonify({"message": "Missing username or password"}), 400

    user = find_user_by_username(username)
    if not user or not verify_password(password, user["password"]):
        return jsonify({"message": "Invalid username or password"}), 401

    # Get live location from IP
    ip = get_client_ip()
    live_location = resolve_location_from_ip(ip)
    if not live_location:
        return jsonify({"message": "Unknown network location"}), 403

    # Optionally restrict login to user's home location (except root_admin)
    home_loc = user.get("location")
    print("home_loc:", home_loc, "live_location:", live_location)
    if user["role"] != "root_admin" and home_loc and home_loc != live_location:
        return jsonify({"message": "Login not allowed from this location", "home_loc:": {home_loc}, "live_location:": {live_location}}), 403

    token = create_access_token(user, live_location=live_location)

    return jsonify({
        "message": "Login successful",
        "token": token,
        "attributes": {
            "role": user["role"],
            "department": user["department"],
            "clearance_level": user["clearance_level"],
            "location": live_location,
        }
    }), 200


@auth_bp.route("/admin/users", methods=["POST"])
@jwt_required(required_roles=["admin", "root_admin"])
def create_user_admin():
    """
    Create users via admin or root_admin.

    - root_admin can create admins/engineers/customers anywhere.
    - admin can create engineers/customers only in their own location.
    - Nobody can create root_admin via API.
    - Only root_admin can create admins.
    """
    creator = g.current_user
    data = request.get_json() or {}

    username = data.get("username")
    password = data.get("password")
    role = data.get("role", "engineer")        # default engineer
    department = data.get("department", "DT")
    location = data.get("location")            # required
    clearance_level = int(data.get("clearance_level", 1))
    attributes = data.get("attributes", [])

    if not all([username, password, location]):
        return jsonify({"message": "Missing username, password or location"}), 400

    if find_user_by_username(username):
        return jsonify({"message": "User already exists"}), 400

    # Role rules
    if role == "root_admin":
        return jsonify({"message": "Cannot create root_admin via API"}), 403

    if role == "admin" and creator["role"] != "root_admin":
        return jsonify({"message": "Only root_admin can create admins"}), 403

    # Location scoping for admins
    if creator["role"] != "root_admin":
        if location != creator.get("location"):
            return jsonify({"message": "Admins can only create users in their own location"}), 403

    hashed_pw = hash_password(password)
    create_user(username, hashed_pw, role, department,
                clearance_level, location, attributes)

    return jsonify({"message": f"User {username} with role {role} created"}), 201


@auth_bp.route("/admin/users", methods=["GET"])
@jwt_required(required_roles=["admin", "root_admin"])
def list_users():
    """
    List users:
    - root_admin sees everyone.
    - admin sees users only in their own location.
    """
    requester = g.current_user
    users_col = get_users_collection()

    if requester["role"] == "root_admin":
        cursor = users_col.find({}, {"password": 0})
    else:
        cursor = users_col.find({"location": requester["location"]}, {"password": 0})

    return jsonify({"users": list(cursor)}), 200


@auth_bp.route("/introspect", methods=["POST"])
def introspect():
    """
    Optional: allow other services to POST a token and ask if it's valid.
    Usually they can just verify locally with the shared secret.
    """
    from security import decode_token

    data = request.get_json() or {}
    token = data.get("token")
    if not token:
        return jsonify({"active": False, "message": "Token missing"}), 400

    try:
        claims = decode_token(token)
        return jsonify({"active": True, "claims": claims}), 200
    except Exception:
        return jsonify({"active": False}), 200
