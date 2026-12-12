"""
Production-grade Flask backend for Adaptive IP Address Management and DHCP Pool Optimization.
"""

from __future__ import annotations
import os
import sys
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template_string, send_from_directory
from flask_cors import CORS

from app.routes import api_bp
from app.dashboard import DASHBOARD_HTML
from app.state_manager import get_state_manager


def create_app() -> Flask:
    """
    Application factory creating and configuring the Flask application instance.
    """
    app = Flask(__name__, static_folder="static")

    # Enable Cross-Origin Resource Sharing for modern SPA/frontend integrations
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    # Register API routes Blueprint
    app.register_blueprint(api_bp)

    # Health check endpoint
    @app.route("/api/health", methods=["GET"])
    def health_check():
        state_mgr = get_state_manager()
        status = state_mgr.get_pool_status()
        return jsonify({
            "status": "healthy",
            "service": "adaptive-ipam-dhcp-engine",
            "version": "1.0.0",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "sim_time": status["sim_time"],
            "pool_utilization_pct": status["utilization_pct"],
        }), 200

    # Interactive Web Dashboard (serves modern SPA if static/index.html exists)
    @app.route("/", methods=["GET"])
    @app.route("/dashboard", methods=["GET"])
    def dashboard():
        static_index = os.path.join(app.root_path, "static", "index.html")
        if os.path.exists(static_index):
            return send_from_directory(app.static_folder, "index.html")
        return render_template_string(DASHBOARD_HTML)

    # Global Error Handlers
    @app.errorhandler(404)
    def handle_not_found(e):
        return jsonify({
            "success": False,
            "error": "RESOURCE_NOT_FOUND",
            "message": "The requested API endpoint was not found.",
        }), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(e):
        return jsonify({
            "success": False,
            "error": "METHOD_NOT_ALLOWED",
            "message": "The HTTP method is not allowed for this resource.",
        }), 405

    @app.errorhandler(500)
    def handle_internal_error(e):
        return jsonify({
            "success": False,
            "error": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected server error occurred.",
        }), 500

    return app


# Module-level application instance for WSGI containers (e.g. gunicorn/waitress)
app = create_app()

if __name__ == "__main__":
    host = os.environ.get("FLASK_HOST", "127.0.0.1")
    port = int(os.environ.get("FLASK_PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "True").lower() in ("true", "1", "yes")

    print(f"============================================================")
    print(f" Starting Adaptive IPAM & DHCP Simulation Engine")
    print(f" Dashboard: http://{host}:{port}/")
    print(f" API Base:  http://{host}:{port}/api")
    print(f"============================================================")

    app.run(host=host, port=port, debug=debug)
