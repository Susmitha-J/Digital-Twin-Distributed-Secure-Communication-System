# create_root_admin.py

from flask import Flask
from config import Config
from extensions import init_extensions, mongo
from models import get_users_collection
from security import hash_password

def main():
    app = Flask(__name__)
    app.config.from_object(Config)

    # initialize Mongo the same way as in app.py
    init_extensions(app)

    with app.app_context():
        users = get_users_collection()

        existing = users.find_one({"role": "root_admin"})
        if existing:
            print(f"root_admin already exists: {existing['username']}")
            return

        users.insert_one({
            "username": "root_admin",
            "password": hash_password("ChangeMeRoot123!"),
            "role": "root_admin",
            "department": "Security",
            "clearance_level": 5,
            "location": "global",
            "attributes": ["AM", "Zone1", "level5", "DefaultPrinter"],
        })
        print("root_admin created with username 'root_admin' and default password 'ChangeMeRoot123!'")

if __name__ == "__main__":
    main()
