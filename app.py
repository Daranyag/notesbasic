import os
from datetime import datetime, timezone
from functools import wraps
from bson import ObjectId
from bson.errors import InvalidId
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from pymongo import MongoClient, DESCENDING
from pymongo.errors import PyMongoError
from werkzeug.security import check_password_hash, generate_password_hash
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "quick-note-dev-secret-key")

MONGO_URI = os.getenv("MONGO_URI")
if not MONGO_URI:
    raise RuntimeError("MONGO_URI environment variable is not set. Add it to .env.")
MONGO_DB = os.getenv("MONGO_DB", "quick_note_db")
MONGO_COLLECTION = os.getenv("MONGO_COLLECTION", "notes")

client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
db = client[MONGO_DB]
notes_collection = db[MONGO_COLLECTION]
users_collection = db["users"]


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def serialize_note(doc: dict) -> dict:
    created_at = doc.get("created_at")
    if isinstance(created_at, datetime):
        formatted_date = created_at.strftime("%b %d, %I:%M %p")
        iso_date = created_at.isoformat()
    else:
        formatted_date = str(created_at or "")
        iso_date = formatted_date

    return {
        "id": str(doc["_id"]),
        "content": doc.get("content", ""),
        "created_at": formatted_date,
        "created_at_iso": iso_date,
    }


@app.route("/")
@login_required
def index():
    return render_template("index.html", username=session.get("username", "User"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("index"))

    error = None
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""

        user = users_collection.find_one({"username": username})
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = str(user["_id"])
            session["username"] = user["username"]
            return redirect(url_for("index"))
        error = "Invalid username or password."

    return render_template("login.html", error=error)


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if "user_id" in session:
        return redirect(url_for("index"))

    error = None
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""

        if len(username) < 3:
            error = "Username must be at least 3 characters."
        elif len(password) < 6:
            error = "Password must be at least 6 characters."
        elif users_collection.find_one({"username": username}):
            error = "Username already exists."
        else:
            user_doc = {
                "username": username,
                "password_hash": generate_password_hash(password),
                "created_at": datetime.now(timezone.utc),
            }
            result = users_collection.insert_one(user_doc)
            session["user_id"] = str(result.inserted_id)
            session["username"] = username
            return redirect(url_for("index"))

    return render_template("signup.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/api/notes", methods=["GET"])
@login_required
def get_notes():
    try:
        docs = notes_collection.find({"user_id": session["user_id"]}).sort("created_at", DESCENDING)
        notes = [serialize_note(doc) for doc in docs]
        return jsonify({"notes": notes, "count": len(notes)}), 200
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 500


@app.route("/api/notes", methods=["POST"])
@login_required
def create_note():
    data = request.get_json(silent=True) or {}
    content = (data.get("content") or "").strip()

    if not content:
        return jsonify({"error": "Note content cannot be empty."}), 400

    note_doc = {
        "user_id": session["user_id"],
        "content": content,
        "created_at": datetime.now(timezone.utc).astimezone(),
    }

    try:
        result = notes_collection.insert_one(note_doc)
        note_doc["_id"] = result.inserted_id
        return jsonify({"note": serialize_note(note_doc)}), 201
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 500


@app.route("/api/notes/<note_id>", methods=["PUT"])
@login_required
def update_note(note_id):
    data = request.get_json(silent=True) or {}
    content = (data.get("content") or "").strip()

    if not content:
        return jsonify({"error": "Note content cannot be empty."}), 400

    try:
        oid = ObjectId(note_id)
    except InvalidId:
        return jsonify({"error": "Invalid note ID."}), 400

    try:
        result = notes_collection.find_one_and_update(
            {"_id": oid, "user_id": session["user_id"]},
            {"$set": {"content": content}},
            return_document=True,
        )
        if not result:
            return jsonify({"error": "Note not found."}), 404
        return jsonify({"note": serialize_note(result)}), 200
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 500


@app.route("/api/notes/<note_id>", methods=["DELETE"])
@login_required
def delete_note(note_id):
    try:
        oid = ObjectId(note_id)
    except InvalidId:
        return jsonify({"error": "Invalid note ID."}), 400

    try:
        result = notes_collection.delete_one({"_id": oid, "user_id": session["user_id"]})
        if result.deleted_count == 0:
            return jsonify({"error": "Note not found."}), 404
        return jsonify({"deleted": True}), 200
    except PyMongoError as exc:
        return jsonify({"error": f"Database error: {exc}"}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)
