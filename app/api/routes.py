from flask import Blueprint, jsonify

api_bp = Blueprint("api", __name__)


@api_bp.route("/health", methods=["GET"])
def health():
    return jsonify({
        "application": "FlaskDesk",
        "status": "running",
        "version": "1.0.0"
    }), 200