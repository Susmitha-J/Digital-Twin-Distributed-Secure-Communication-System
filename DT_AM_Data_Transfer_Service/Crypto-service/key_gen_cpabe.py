import requests

CRYPTO_SERVICE_URL = "http://localhost:5001"   # ✅ now points to CP-ABE service

users = {
    "DT_User": [
        "AM",
        "Zone1",
        "accesslevel5",
        "DefaultPrinter"
    ],
    "AM_User": [
        "AM",
        "Zone1",
        "accesslevel5",
        "DefaultPrinter"
    ]
}

for username, attrs in users.items():
    resp = requests.post(
        f"{CRYPTO_SERVICE_URL}/generate_key",
        json={
            "username": username,
            "static_attributes": attrs,
            "dynamic_attributes": []
        }
    )
    if resp.status_code == 200:
        print(f"Key generated for {username}: {resp.json()}")
    else:
        print(f"Failed to generate key for {username}: {resp.json()}")
