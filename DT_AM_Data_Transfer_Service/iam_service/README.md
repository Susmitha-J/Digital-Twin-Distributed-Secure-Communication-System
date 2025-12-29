# IAM Service (Identity & Access Management)

This service provides centralized authentication and authorization for the Digital Twin / AM / Crypto microservices. It supports:

- User and role management
- JWT-based authentication
- Location-aware access control (based on client IP)
- Rate-limited login and registration endpoints

---

## 1. Architecture

### Components (Docker Compose)

The system runs three core services:

- **iam-service (`iam`)**
  - Flask-based IAM API
  - Issues JWTs
  - Enforces roles, clearance levels, and locations
  - Uses Redis for rate limiting
  - Uses MongoDB for user storage

- **iam-mongo (`mongo`)**
  - MongoDB database
  - Stores IAM data in database: `IAM`
  - Collection: `users`

- **iam-redis (`redis`)**
  - Redis server
  - Used by Flask-Limiter to track request rate limits

---

## 2. Project Structure (IAM Service)

Inside `DT_AM_Data_Transfer_Service/iam_service`:

- `app.py`  
  Creates the Flask app, loads `Config`, initializes extensions, and registers routes.

- `config.py`  
  Central configuration:
  - `MONGO_URI` from `IAM_MONGO_URI`
  - `SECRET_KEY` from `JWT_SECRET`
  - `JWT_EXP_HOURS`
  - `ZONE_SUBNETS` for IP → logical location mapping

- `extensions.py`  
  - Initializes `mongo` (Flask-PyMongo)
  - Enables CORS

- `models.py`  
  - `get_users_collection()`
  - `find_user_by_username(username)`
  - `create_user(...)`

- `security.py`  
  - `hash_password(raw)`, `verify_password(raw, hashed)`
  - `create_access_token(user_doc, live_location=None)`
  - `decode_token(token)`
  - `get_client_ip()` to determine client IP
  - `resolve_location_from_ip(ip)` to map IP → location (`plant_A`, `plant_B`, `remote`, etc.)
  - `jwt_required(...)` decorator reusable by IAM, DT, AM, Crypto

- `rate_limit.py`  
  - Initializes `Limiter` (Flask-Limiter)
  - `login_rate_key()` and `register_rate_key()` for per-username+IP rate limiting

- `routes_auth.py`  
  Authentication and admin routes:
  - `POST /auth/register` – customer registration
  - `POST /auth/login` – login and JWT issuance
  - `POST /auth/admin/users` – create users (admin / root_admin only)
  - `GET /auth/admin/users` – list users (scope depends on role/location)
  - `POST /auth/introspect` – optional token validation endpoint

- `create_root_admin.py`  
  One-time script to create the initial `root_admin` user in MongoDB.

---

## 3. Roles & Claims

Supported roles:

- `root_admin`
- `admin`
- `engineer`
- `customer`

Example user document in Mongo (`IAM.users`):

```js
{
  username: 'root_admin',
  role: 'root_admin',
  department: 'Security',
  clearance_level: 5,
  location: 'global',
  attributes: [ 'AM', 'Zone1', 'level5', 'DefaultPrinter' ],
  password: <bcrypt hash>
}
b