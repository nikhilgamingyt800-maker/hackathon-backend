from flask import Flask, request, jsonify
from flask_cors import CORS
from pymongo import MongoClient
import os
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash, check_password_hash
import jwt
from datetime import datetime, timedelta
from functools import wraps

# Load environment variables
load_dotenv()

app = Flask(__name__)
CORS(app)

# Config
app.config["SECRET_KEY"] = os.getenv("JWT_SECRET", "supersecret")

# Database
client = MongoClient(os.getenv("DB_URI"))
db = client.get_database("myDB")
users = db.users
tasks = db.tasks

# 🔹 Helper: Token Required Decorator
def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        if "Authorization" in request.headers:
            token = request.headers["Authorization"].split(" ")[1]
        if not token:
            return jsonify({"error": "Token is missing!"}), 401
        try:
            data = jwt.decode(token, app.config["SECRET_KEY"], algorithms=["HS256"])
            current_user = users.find_one({"email": data["email"]})
        except Exception:
            return jsonify({"error": "Invalid token!"}), 401
        return f(current_user, *args, **kwargs)
    return decorated

# 🔹 Root route (health check)
@app.route("/", methods=["GET"])
def home():
    return jsonify({"message": "✅ API is running"}), 200

# 🔹 Signup
@app.route("/api/signup", methods=["POST"])
def signup():
    data = request.json
    if users.find_one({"email": data["email"]}):
        return jsonify({"error": "User already exists"}), 400

    hashed_pw = generate_password_hash(data["password"], method="sha256")
    users.insert_one({"email": data["email"], "password": hashed_pw})
    return jsonify({"message": "User created successfully"}), 201

# 🔹 Login
@app.route("/api/login", methods=["POST"])
def login():
    data = request.json
    user = users.find_one({"email": data["email"]})

    if not user or not check_password_hash(user["password"], data["password"]):
        return jsonify({"error": "Invalid credentials"}), 401

    token = jwt.encode(
        {
            "email": user["email"],
            "exp": datetime.utcnow() + timedelta(hours=1)
        },
        app.config["SECRET_KEY"],
        algorithm="HS256"
    )
    return jsonify({"token": token})

# 🔹 Protected route
@app.route("/protected", methods=["GET"])
@token_required
def protected(current_user):
    return jsonify({
        "message": "This is protected content",
        "email": current_user["email"]
    })

# 🔹 Get Tasks (Protected)
@app.route("/api/tasks", methods=["GET"])
@token_required
def get_tasks(current_user):
    all_tasks = list(tasks.find({"user": current_user["email"]}, {"_id": 0}))
    return jsonify(all_tasks)

# 🔹 Add Task (Protected)
@app.route("/api/tasks", methods=["POST"])
@token_required
def add_task(current_user):
    data = request.json
    data["user"] = current_user["email"]
    tasks.insert_one(data)
    return jsonify({"message": "Task added"}), 201

if __name__ == "__main__":
    app.run(debug=True)
