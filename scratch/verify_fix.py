import sys
import os
import json
from unittest.mock import MagicMock, patch

# Add the project root to sys.path
sys.path.append(os.getcwd())

from src.shopify_client import ShopifyClient
from src.router import handle_action
from src.llm_client import GeminiClient

def test_imports():
    print("Checking imports...")
    try:
        from src.shopify_client import ShopifyClient
        from src.router import handle_action
        from src.llm_client import GeminiClient
        print("✅ Imports successful")
    except Exception as e:
        print(f"❌ Import failed: {e}")
        sys.exit(1)

def test_client_logic():
    print("\nChecking ShopifyClient logic methods...")
    client = ShopifyClient()
    
    # Mocking _get to avoid real network calls
    client._get = MagicMock(return_value={"products": [{"id": 123, "title": "Test Product", "variants": [{"price": "10.00"}]}]})
    
    results = client.search_products("Test")
    print(f"Search results: {len(results)}")
    assert len(results) > 0
    assert results[0]["title"] == "Test Product"
    print("✅ search_products logic looks good (mocked)")

    client._get = MagicMock(return_value={"orders": [{"id": 456, "order_number": 1001, "financial_status": "paid"}]})
    orders = client.get_orders()
    print(f"Recent orders: {len(orders)}")
    assert len(orders) > 0
    print("✅ get_orders logic looks good (mocked)")

def test_router_fallback():
    print("\nChecking Router fallback logic...")
    # Mock shopify client within router
    with patch("src.router._shopify") as mock_shopify:
        mock_shopify.get_orders.return_value = [{"id": 456, "order_number": 1001}]
        
        # Test GET_ORDER fallback to LIST_ORDERS
        ai_output = {"action": "GET_ORDER", "parameters": {}}
        result = handle_action(ai_output)
        print(f"Router fallback result keys: {result.keys()}")
        assert "orders" in result
        assert result["count"] == 1
        print("✅ Router correctly falls back to listing orders")

if __name__ == "__main__":
    test_imports()
    test_client_logic()
    test_router_fallback()
    print("\nAll basic logic tests passed!")
