# models.py
from extensions import mongo

def get_users_collection():
    return mongo.db.users

def find_user_by_username(username: str):
    return get_users_collection().find_one({"username": username})

def create_user(username, hashed_pw, role, department,
                clearance_level, location, attributes=None):
    doc = {
        "username": username,
        "password": hashed_pw,
        "role": role,                 # root_admin | admin | engineer | customer
        "department": department,     # "AM", "DT", "Security", "External", etc.
        "clearance_level": clearance_level,
        "location": location,         # e.g. "plant_A", "plant_B", "remote"
    }
    if attributes:
        doc["attributes"] = attributes
    get_users_collection().insert_one(doc)
