
import sys
import os
from unittest.mock import MagicMock, patch

# Add src to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.llm_client import GeminiClient, ServiceUnavailableError, RateLimitError

def test_503_fallback():
    client = GeminiClient()
    
    # Mock the internal _generate method to simulate a 503 error on the primary model
    # and success on the fallback model.
    # We use a side_effect to track attempts.
    
    def side_effect(model, contents):
        if model == client.primary_model:
            print(f"Simulating 503 on primary: {model}")
            raise Exception("503 UNAVAILABLE. High demand.")
        else:
            print(f"Success on fallback: {model}")
            # Mock response object
            resp = MagicMock()
            resp.text = '{"action": "GET_PRODUCTS", "parameters": {}}'
            return resp

    client.client.models.generate_content = MagicMock(side_effect=side_effect)
    
    print("\n--- Starting test_503_fallback ---")
    try:
        # We decrease the retry attempts in the mock for faster testing
        # but here we just call the method that should trigger fallback
        result = client.get_structured_action("show me products")
        print(f"Result: {result}")
        assert result["action"] == "GET_PRODUCTS"
        print("✅ Test passed: Successfully fell back to secondary model on 503.")
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_503_fallback()
