from copy import deepcopy
import os
from typing import Any, Dict, List, Optional

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # pragma: no cover
    psycopg = None
    dict_row = None


STATUS_TO_DB = {
    "pending": "Đã thanh toán",
    "making": "Đang pha chế",
    "done": "Đã xong",
}

DB_TO_STATUS = {
    "Đã thanh toán": "pending",
    "Đang pha chế": "making",
    "Đã xong": "done",
}

SUGAR_VALUES = {"0%", "30%", "50%", "70%", "100%"}
ICE_VALUES = {"0%", "30%", "50%", "70%", "100%"}


class BartenderModel:
    """Truy vấn và cập nhật đơn pha chế theo schema PostgreSQL no_name_shop."""

    _SAMPLE_ORDERS: List[Dict[str, Any]] = [
        {
            "id": 101,
            "location": "Tại quầy",
            "createdAt": "12:52",
            "staffName": "Thu ngân",
            "state": "pending",
            "dbStatus": "Đã thanh toán",
            "note": "Ưu tiên làm sớm",
            "items": [
                {
                    "id": 1,
                    "productId": 1,
                    "sizeId": 3,
                    "name": "Trà sữa truyền thống",
                    "qty": 1,
                    "size": "L",
                    "sugar": "50%",
                    "ice": "50%",
                    "toppings": ["Trân châu đen"],
                    "note": "Ít ngọt",
                    "done": False,
                },
                {
                    "id": 2,
                    "productId": 2,
                    "sizeId": 2,
                    "name": "Lục trà nhài kem cheese",
                    "qty": 2,
                    "size": "M",
                    "sugar": "70%",
                    "ice": "70%",
                    "toppings": ["Kem cheese"],
                    "note": "",
                    "done": False,
                },
            ],
        },
        {
            "id": 102,
            "location": "Mang đi",
            "createdAt": "12:55",
            "staffName": "Thu ngân",
            "state": "making",
            "dbStatus": "Đang pha chế",
            "note": "",
            "items": [
                {
                    "id": 3,
                    "productId": 3,
                    "sizeId": 3,
                    "name": "Trà ô long đào",
                    "qty": 1,
                    "size": "L",
                    "sugar": "30%",
                    "ice": "50%",
                    "toppings": ["Đào miếng"],
                    "note": "",
                    "done": True,
                }
            ],
        },
        {
            "id": 103,
            "location": "Tại quầy",
            "createdAt": "12:44",
            "staffName": "Thu ngân",
            "state": "done",
            "dbStatus": "Đã xong",
            "note": "",
            "items": [
                {
                    "id": 4,
                    "productId": 4,
                    "sizeId": 2,
                    "name": "Sữa tươi trân châu đường đen",
                    "qty": 1,
                    "size": "M",
                    "sugar": "100%",
                    "ice": "50%",
                    "toppings": ["Trân châu đen"],
                    "note": "",
                    "done": True,
                }
            ],
        },
    ]

    def __init__(self, dsn: Optional[str] = None) -> None:
        self.dsn = dsn or os.getenv("DATABASE_URL")
        self._fallback_orders = deepcopy(self._SAMPLE_ORDERS)
        self._item_done_map: Dict[int, bool] = {}

    def _connect(self):
        if psycopg is None:
            return None
        try:
            if self.dsn:
                return psycopg.connect(self.dsn, row_factory=dict_row)
            if os.getenv("PGHOST") or os.getenv("PGDATABASE"):
                return psycopg.connect(
                    host=os.getenv("PGHOST", "localhost"),
                    port=int(os.getenv("PGPORT", "5432")),
                    dbname=os.getenv("PGDATABASE", "no_name_shop"),
                    user=os.getenv("PGUSER", "postgres"),
                    password=os.getenv("PGPASSWORD", ""),
                    row_factory=dict_row,
                )
        except Exception:
            return None
        return None

    def _normalize_percent(self, val: str, allowed: set, fallback: str) -> str:
        cleaned = str(val).replace("%", "").strip()
        candidate = f"{cleaned}%" if cleaned else fallback
        return candidate if candidate in allowed else fallback

    def get_orders(self, state: str = "all") -> List[Dict[str, Any]]:
        conn = self._connect()
        if conn is None:
            if state == "all" or state not in STATUS_TO_DB:
                return deepcopy(self._fallback_orders)
            return [deepcopy(o) for o in self._fallback_orders if o["state"] == state]

        with conn:
            with conn.cursor() as cur:
                sql = """
                    SELECT
                        o.order_id,
                        o.order_status,
                        o.note AS order_note,
                        to_char(o.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh', 'HH24:MI') AS created_hm,
                        s.full_name AS staff_name
                    FROM orders o
                    JOIN staff s ON s.staff_id = o.staff_id
                    WHERE o.order_status IN ('Đã thanh toán', 'Đang pha chế', 'Đã xong')
                """
                params: List[Any] = []
                if state in STATUS_TO_DB:
                    sql += " AND o.order_status = %s"
                    params.append(STATUS_TO_DB[state])
                sql += " ORDER BY o.created_at ASC, o.order_id ASC"
                cur.execute(sql, params)
                order_rows = cur.fetchall()

                result: List[Dict[str, Any]] = []
                for row in order_rows:
                    oid = row["order_id"]
                    cur.execute(
                        """
                        SELECT
                            od.order_detail_id,
                            od.product_id,
                            od.size_id,
                            od.product_name_snapshot,
                            od.size_name_snapshot,
                            od.sugar_level,
                            od.ice_level,
                            od.quantity,
                            od.item_note
                        FROM order_details od
                        WHERE od.order_id = %s
                        ORDER BY od.order_detail_id ASC
                        """,
                        (oid,),
                    )
                    detail_rows = cur.fetchall()

                    items: List[Dict[str, Any]] = []
                    for d in detail_rows:
                        did = d["order_detail_id"]
                        cur.execute(
                            """
                            SELECT topping_name_snapshot, quantity
                            FROM order_detail_toppings
                            WHERE order_detail_id = %s
                            ORDER BY id ASC
                            """,
                            (did,),
                        )
                        t_rows = cur.fetchall()
                        toppings = [
                            f"{t['topping_name_snapshot']} x{t['quantity']}" if t["quantity"] > 1 else t["topping_name_snapshot"]
                            for t in t_rows
                        ]
                        db_st = row["order_status"]
                        is_done = self._item_done_map.get(did, db_st == "Đã xong")
                        items.append(
                            {
                                "id": did,
                                "productId": d["product_id"],
                                "sizeId": d["size_id"],
                                "name": d["product_name_snapshot"],
                                "qty": d["quantity"],
                                "size": d["size_name_snapshot"],
                                "sugar": d["sugar_level"],
                                "ice": d["ice_level"],
                                "toppings": toppings,
                                "note": d["item_note"] or "",
                                "done": is_done,
                            }
                        )

                    result.append(
                        {
                            "id": oid,
                            "location": row["order_note"] or "Tại quầy",
                            "createdAt": row["created_hm"],
                            "staffName": row["staff_name"],
                            "state": DB_TO_STATUS.get(row["order_status"], "pending"),
                            "dbStatus": row["order_status"],
                            "note": row["order_note"] or "",
                            "items": items,
                        }
                    )
                return result

    def update_order_state(self, order_id: int, new_state: str) -> Optional[Dict[str, Any]]:
        if new_state not in STATUS_TO_DB:
            raise ValueError(f"Trạng thái không hợp lệ: {new_state}")
        db_status = STATUS_TO_DB[new_state]

        conn = self._connect()
        if conn is None:
            for order in self._fallback_orders:
                if int(order["id"]) == int(order_id):
                    order["state"] = new_state
                    order["dbStatus"] = db_status
                    if new_state == "done":
                        for item in order["items"]:
                            item["done"] = True
                    return deepcopy(order)
            return None

        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE orders
                       SET order_status = %s
                     WHERE order_id = %s
                       AND order_status IN ('Đã thanh toán', 'Đang pha chế', 'Đã xong')
                    RETURNING order_id
                    """,
                    (db_status, order_id),
                )
                updated = cur.fetchone()
                if not updated:
                    return None
                if new_state == "done":
                    cur.execute(
                        "SELECT order_detail_id FROM order_details WHERE order_id = %s",
                        (order_id,),
                    )
                    for r in cur.fetchall():
                        self._item_done_map[r["order_detail_id"]] = True

        orders = self.get_orders("all")
        return next((o for o in orders if int(o["id"]) == int(order_id)), None)

    def toggle_item_done(self, order_id: int, item_id: int) -> Optional[Dict[str, Any]]:
        conn = self._connect()
        if conn is None:
            for order in self._fallback_orders:
                if int(order["id"]) == int(order_id):
                    for item in order["items"]:
                        if int(item["id"]) == int(item_id):
                            item["done"] = not bool(item.get("done", False))
                            if order["state"] == "pending" and item["done"]:
                                order["state"] = "making"
                                order["dbStatus"] = STATUS_TO_DB["making"]
                            return deepcopy(order)
            return None

        current_done = self._item_done_map.get(item_id, False)
        self._item_done_map[item_id] = not current_done
        if self._item_done_map[item_id]:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE orders
                           SET order_status = 'Đang pha chế'
                         WHERE order_id = %s AND order_status = 'Đã thanh toán'
                        """,
                        (order_id,),
                    )

        orders = self.get_orders("all")
        return next((o for o in orders if int(o["id"]) == int(order_id)), None)

    def customize_item(self, order_id: int, item_id: int, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        conn = self._connect()
        if conn is None:
            for order in self._fallback_orders:
                if int(order["id"]) == int(order_id):
                    for item in order["items"]:
                        if int(item["id"]) == int(item_id):
                            if payload.get("size"):
                                item["size"] = str(payload["size"]).strip()
                            if payload.get("sugar"):
                                item["sugar"] = self._normalize_percent(payload["sugar"], SUGAR_VALUES, item["sugar"])
                            if payload.get("ice"):
                                item["ice"] = self._normalize_percent(payload["ice"], ICE_VALUES, item["ice"])
                            if "toppings" in payload:
                                raw_t = payload["toppings"]
                                if isinstance(raw_t, str):
                                    item["toppings"] = [t.strip() for t in raw_t.split(",") if t.strip()]
                                elif isinstance(raw_t, list):
                                    item["toppings"] = [str(t).strip() for t in raw_t if str(t).strip()]
                            if "note" in payload:
                                item["note"] = str(payload["note"]).strip()
                            return deepcopy(item)
            return None

        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT order_detail_id, size_id, size_name_snapshot, sugar_level, ice_level, item_note
                      FROM order_details
                     WHERE order_detail_id = %s AND order_id = %s
                    """,
                    (item_id, order_id),
                )
                row = cur.fetchone()
                if not row:
                    return None

                size_id = row["size_id"]
                size_name = row["size_name_snapshot"]
                if payload.get("size"):
                    cur.execute(
                        "SELECT size_id, size_name FROM sizes WHERE upper(size_name) = upper(%s)",
                        (str(payload["size"]).strip(),),
                    )
                    s_row = cur.fetchone()
                    if s_row:
                        size_id = s_row["size_id"]
                        size_name = s_row["size_name"]

                sugar = self._normalize_percent(
                    payload.get("sugar", row["sugar_level"]), SUGAR_VALUES, row["sugar_level"]
                )
                ice = self._normalize_percent(
                    payload.get("ice", row["ice_level"]), ICE_VALUES, row["ice_level"]
                )
                note = str(payload["note"]).strip() if "note" in payload else (row["item_note"] or "")

                cur.execute(
                    """
                    UPDATE order_details
                       SET size_id = %s,
                           size_name_snapshot = %s,
                           sugar_level = %s,
                           ice_level = %s,
                           item_note = %s
                     WHERE order_detail_id = %s AND order_id = %s
                    """,
                    (size_id, size_name, sugar, ice, note, item_id, order_id),
                )

                toppings_list: Optional[List[str]] = None
                if "toppings" in payload:
                    raw_t = payload["toppings"]
                    names = (
                        [t.strip() for t in raw_t.split(",") if t.strip()]
                        if isinstance(raw_t, str)
                        else [str(t).strip() for t in raw_t if str(t).strip()]
                    )
                    cur.execute("DELETE FROM order_detail_toppings WHERE order_detail_id = %s", (item_id,))
                    toppings_list = []
                    for t_name in names:
                        cur.execute(
                            """
                            SELECT topping_id, topping_name, price
                              FROM toppings
                             WHERE lower(topping_name) = lower(%s)
                            """,
                            (t_name,),
                        )
                        t_row = cur.fetchone()
                        if t_row:
                            cur.execute(
                                """
                                INSERT INTO order_detail_toppings
                                    (order_detail_id, topping_id, topping_name_snapshot, quantity, price_snapshot)
                                VALUES (%s, %s, %s, 1, %s)
                                ON CONFLICT (order_detail_id, topping_id) DO NOTHING
                                """,
                                (item_id, t_row["topping_id"], t_row["topping_name"], t_row["price"]),
                            )
                            toppings_list.append(t_row["topping_name"])

        orders = self.get_orders("all")
        for o in orders:
            if int(o["id"]) == int(order_id):
                for it in o["items"]:
                    if int(it["id"]) == int(item_id):
                        if toppings_list is not None:
                            it["toppings"] = toppings_list
                        return it
        return None
