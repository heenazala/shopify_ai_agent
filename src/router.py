"""
router.py – Maps AI action decisions to Shopify API calls.

Supported actions:
  - GET_PRODUCTS      → list all products
  - SEARCH_PRODUCT    → search by product_name
  - LIST_ORDERS       → list recent orders
  - GET_ORDER         → fetch order by order_id
  - TRACK_ORDER       → get shipment tracking for an order
"""

from typing import Dict, Any, Optional
from .shopify_client import ShopifyClient
from .utils.logger import logger

_shopify = ShopifyClient()


def handle_action(ai_output: Dict[str, Any]) -> Dict[str, Any]:
    """
    Route an AI decision (action + parameters) to the appropriate Shopify API call.

    Args:
        ai_output: dict with keys 'action' and 'parameters'.

    Returns:
        dict with Shopify data or an error message.
    """
    action = ai_output.get("action", "UNKNOWN").upper()
    params: Dict[str, Any] = ai_output.get("parameters", {})

    logger.info(f"Router – action={action}, params={params}")

    if action == "GET_PRODUCTS":
        return _get_products()

    elif action == "SEARCH_PRODUCT":
        product_name = params.get("product_name", "").strip()
        if not product_name:
            return {"error": "Please provide a product name to search for."}
        return _search_product(product_name)

    elif action == "LIST_ORDERS":
        email = params.get("email")
        return _list_orders(email)

    elif action == "GET_ORDER":
        order_id = params.get("order_id") or params.get("order_number")
        email = params.get("email")
        if not order_id and not email:
            # Fallback: list orders if the user just said "What are my orders?"
            return _list_orders(email)
        return _get_order(order_id, email)

    elif action == "TRACK_ORDER":
        order_id = params.get("order_id") or params.get("order_number")
        email = params.get("email")
        if not order_id and not email:
            # Fallback: list orders to help user identify which one to track
            return _list_orders(email)
        return _track_order(order_id, email)

    elif action == "CLARIFY":
        return {
            "status": "clarification_needed",
            "message": ai_output.get("message", "Could you please provide more details?")
        }

    elif action == "UNKNOWN":
        return {
            "status": "unknown_action",
            "message": "I'm not sure how to handle that request. I can help with products, orders, and tracking."
        }

    else:
        return {"error": f"Unsupported action: '{action}'. Try asking about products or orders."}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _get_products() -> Dict[str, Any]:
    """Fetch all products from Shopify."""
    data = _shopify._get("products.json", params={"limit": 50})
    if not data or "error" in data:
        err_msg = data.get("error") if data else "Unable to fetch products."
        return {"error": f"Shopify Error: {err_msg}"}
        
    products = data.get("products", [])
    return {
        "count": len(products),
        "products": [
            {
                "id": p.get("id"),
                "title": p.get("title"),
                "status": p.get("status"),
                "price": p.get("variants", [{}])[0].get("price", "N/A"),
                "handle": p.get("handle"),
            }
            for p in products
        ],
    }


def _search_product(product_name: str) -> Dict[str, Any]:
    """Search products by name."""
    results = _shopify.search_products(product_name)
    if not results:
        return {"error": f"No products found matching '{product_name}'."}
    return {
        "count": len(results),
        "products": [
            {
                "id": p.get("id"),
                "title": p.get("title"),
                "status": p.get("status"),
                "price": p.get("variants", [{}])[0].get("price", "N/A"),
                "handle": p.get("handle"),
                "description": p.get("body_html", "")[:200],
            }
            for p in results
        ],
    }


def _list_orders(email: Optional[str] = None) -> Dict[str, Any]:
    """List recent orders."""
    results = _shopify.get_orders(email=email)
    if not results:
        return {"error": "No recent orders found."}
    return {
        "count": len(results),
        "orders": [
            {
                "order_id": str(o.get("id")),
                "order_number": o.get("order_number"),
                "total": o.get("total_price"),
                "status": o.get("financial_status"),
                "created_at": o.get("created_at"),
                "items": [i.get("name") for i in o.get("line_items", [])],
            }
            for o in results
        ],
    }


def _get_order(order_id=None, email=None) -> Dict[str, Any]:
    """Fetch order details."""
    order = _shopify.get_order_by_id_or_email(order_id=order_id, email=email)
    if not order:
        return {"error": "Order not found. Please check the Order ID or email."}
    fulfillments = order.get("fulfillments", [])
    tracking = fulfillments[0] if fulfillments else {}
    return {
        "order_id": str(order.get("id")),
        "order_number": order.get("order_number"),
        "financial_status": order.get("financial_status"),
        "fulfillment_status": order.get("fulfillment_status") or "processing",
        "total_price": order.get("total_price"),
        "currency": order.get("currency"),
        "email": order.get("email"),
        "created_at": order.get("created_at"),
        "tracking_number": tracking.get("tracking_number"),
        "courier": tracking.get("tracking_company"),
        "line_items": [
            {
                "name": item.get("name"),
                "quantity": item.get("quantity"),
                "price": item.get("price"),
            }
            for item in order.get("line_items", [])
        ],
    }


def _track_order(order_id=None, email=None) -> Dict[str, Any]:
    """Get shipment tracking info for an order."""
    order = _shopify.get_order_by_id_or_email(order_id=order_id, email=email)
    if not order:
        return {"error": "Order not found. Please check the Order ID or email."}

    fulfillments = order.get("fulfillments", [])
    if not fulfillments:
        return {
            "order_id": str(order.get("id")),
            "order_number": order.get("order_number"),
            "tracking_status": "not_shipped",
            "message": "Your order has not been shipped yet.",
        }

    tracking = fulfillments[0]
    return {
        "order_id": str(order.get("id")),
        "order_number": order.get("order_number"),
        "tracking_number": tracking.get("tracking_number"),
        "courier": tracking.get("tracking_company"),
        "tracking_url": tracking.get("tracking_url"),
        "shipment_status": tracking.get("shipment_status") or "in_transit",
        "estimated_delivery": tracking.get("estimated_delivery_at"),
    }

