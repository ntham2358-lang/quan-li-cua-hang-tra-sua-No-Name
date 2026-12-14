from flask import Blueprint, jsonify, redirect, render_template, request, url_for
from models.Bartender.bartender_model import BartenderModel

bartender_bp = Blueprint("bartender", __name__, url_prefix="/bartender")
bartender_model = BartenderModel()


@bartender_bp.route("/")
def index():
    return redirect(url_for("bartender.dashboard"))


@bartender_bp.route("/dashboard")
def dashboard():
    state = request.args.get("state", "all")
    orders = bartender_model.get_orders(state=state)
    return render_template(
        "bartender/dashboard.html",
        orders=orders,
        orders_json=orders,
        active_state=state,
    )


@bartender_bp.route("/api/orders", methods=["GET"])
def api_get_orders():
    state = request.args.get("state", "all")
    return jsonify({"success": True, "orders": bartender_model.get_orders(state=state)})


@bartender_bp.route("/api/orders/<int:order_id>/status", methods=["POST"])
def api_update_order_status(order_id: int):
    data = request.get_json(silent=True) or {}
    new_state = data.get("state") or data.get("status")
    if not new_state:
        return jsonify({"success": False, "message": "Thiếu trạng thái đơn hàng"}), 400
    try:
        updated = bartender_model.update_order_state(order_id, new_state)
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    if not updated:
        return jsonify({"success": False, "message": "Không tìm thấy đơn hàng"}), 404
    return jsonify({"success": True, "order": updated})


@bartender_bp.route("/api/orders/<int:order_id>/items/<int:item_id>/toggle", methods=["POST"])
def api_toggle_item(order_id: int, item_id: int):
    updated_order = bartender_model.toggle_item_done(order_id, item_id)
    if not updated_order:
        return jsonify({"success": False, "message": "Không tìm thấy món trong đơn"}), 404
    return jsonify({"success": True, "order": updated_order})


@bartender_bp.route("/api/orders/<int:order_id>/items/<int:item_id>/customize", methods=["POST"])
def api_customize_item(order_id: int, item_id: int):
    data = request.get_json(silent=True) or {}
    item_payload = data.get("item") if isinstance(data.get("item"), dict) else data
    updated_item = bartender_model.customize_item(order_id, item_id, item_payload)
    if not updated_item:
        return jsonify({"success": False, "message": "Không tìm thấy món để tùy chỉnh"}), 404
    return jsonify({"success": True, "item": updated_item})
