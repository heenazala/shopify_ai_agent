import requests
from typing import Optional, List, Dict, Any
from .config import settings
from .utils.logger import logger

class ShopifyClient:
    def __init__(self):
        self.base_url = f"https://{settings.SHOPIFY_STORE_URL}/admin/api/{settings.SHOPIFY_API_VERSION}"
        self.headers = {
            "X-Shopify-Access-Token": settings.SHOPIFY_ACCESS_TOKEN,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if settings.is_placeholder_config():
            logger.warning("Using placeholder Shopify configuration. API calls will likely fail.")

    def _get(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        url = f"{self.base_url}/{endpoint}"
        try:
            response = requests.get(url, headers=self.headers, params=params, timeout=settings.REQUEST_TIMEOUT)
            if response.status_code == 429:
                logger.warning("Shopify rate limit exceeded.")
                return {"error": "Shopify API rate limit exceeded. Please wait a moment."}
            
            if response.status_code == 401:
                logger.error("Shopify Authentication Failed: Check your SHOPIFY_ACCESS_TOKEN in .env")
                if "shpat_" not in settings.SHOPIFY_ACCESS_TOKEN:
                    return {"error": "Authentication failed. Your SHOPIFY_ACCESS_TOKEN in .env looks invalid (should start with 'shpat_')."}
                if settings.is_placeholder_config():
                    return {"error": "Authentication failed. You are currently using placeholder credentials (your-store.myshopify.com) in your .env file."}
                return {"error": "Authentication failed. Please verify your Shopify Admin API access token is valid and has the necessary Scopes (e.g. read_products)."}
                
            if response.status_code == 404:
                logger.error(f"Shopify Store not found: Check your SHOPIFY_STORE_URL in .env (Current: {settings.SHOPIFY_STORE_URL})")
                if "myshopify.com" not in settings.SHOPIFY_STORE_URL or "your-store" in settings.SHOPIFY_STORE_URL:
                    return {"error": f"Store not found. '{settings.SHOPIFY_STORE_URL}' looks like a placeholder or invalid URL."}
                return {"error": f"Store not found. Is '{settings.SHOPIFY_STORE_URL}' correct and accessible?"}

            response.raise_for_status()
            return response.json()
        except requests.exceptions.ConnectionError:
            logger.error(f"Could not connect to Shopify store: {settings.SHOPIFY_STORE_URL}")
            return {"error": f"Could not connect to {settings.SHOPIFY_STORE_URL}. Check your internet or URL."}
        except requests.RequestException as e:
            logger.error(f"Shopify API Error: {e}")
            return {"error": str(e)}

    def search_products(self, query: str) -> List[Dict[str, Any]]:
        """Search for products using Shopify's title filter."""
        # Using native title parameter for more accurate server-side filtering
        params = {"title": query, "limit": 50}
        data = self._get("products.json", params=params)
        
        if isinstance(data, dict) and "error" in data:
            return [] # Or we could return the error, but current signature is List[Dict]
            
        if data and data.get("products"):
            return data.get("products")
            
        # Fallback: if no direct match, try fetching list and filtering locally
        params = {"limit": 50}
        data = self._get("products.json", params=params)
        if not data or not isinstance(data, dict) or "error" in data:
            return []
        
        products = data.get("products", [])
        query_lower = query.lower()
        
        found = []
        for p in products:
            if query_lower in p.get("title", "").lower() or query_lower in p.get("body_html", "").lower():
                found.append(p)
        return found

    def get_orders(self, email: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        """Fetch a list of orders, optionally filtered by email."""
        params = {"limit": limit, "status": "any"}
        if email:
            params["email"] = email
            
        data = self._get("orders.json", params=params)
        if isinstance(data, dict) and "error" in data:
            return []
        return data.get("orders", []) if data else []

    def get_order_by_id_or_email(self, order_id: Optional[str] = None, email: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Find an order by its ID or associated customer email."""
        if order_id:
            # Handle both numeric ID and "order number" if possible
            # Admin API usually expects the internal numeric ID
            data = self._get(f"orders/{order_id}.json")
            if data:
                return data.get("order")
        
        if email:
            orders = self.get_orders(email=email, limit=1)
            if orders:
                return orders[0]
                
        return None
