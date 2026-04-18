"""
llm_client.py – Gemini AI client with:
  - Master Prompt structured JSON action output
  - Smart retry logic (retry per-minute rate limits, fail fast on daily quota)
  - Automatic model fallback (primary → fallback model)
  - tenacity exponential backoff
"""

import json
import re
import time
from google import genai
from typing import Dict, Any
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception,
    RetryError,
)
from .config import settings
from .models import Intent
from .utils.logger import logger


# ─── Custom exception classes ─────────────────────────────────────────────────

class QuotaExhaustedError(Exception):
    """Raised when the daily/project-level quota is fully exhausted (non-retryable)."""
    pass


class RateLimitError(Exception):
    """Raised on per-minute rate limits (retryable with backoff)."""
    pass


class ServiceUnavailableError(Exception):
    """Raised when the model is overloaded (503 UNAVAILABLE / high demand)."""
    pass


# ─── Master Prompt ────────────────────────────────────────────────────────────

MASTER_PROMPT = """
You are a Shopify AI Assistant.

Your job is to help users with:
1. Product information (list, search, details)
2. Order details (status, items, price)
3. Order tracking (shipment status, tracking number)
4. Listing recent orders (if they just ask "what are my orders")

Instructions:
- Understand user intent clearly.
- Map user queries to one of the supported actions:
  - GET_PRODUCTS    → list all products (general)
  - SEARCH_PRODUCT  → search by product name/keyword (specific)
  - LIST_ORDERS     → list recent orders (optionally by email)
  - GET_ORDER       → get specific order details by order_id or email
  - TRACK_ORDER     → get shipment tracking for an order
- Always extract required parameters:
  - product_name (if searching)
  - order_id (if order related)
  - email (optional for verification or listing)

- Respond ONLY in JSON format:
{
  "action": "SEARCH_PRODUCT",
  "parameters": {
    "product_name": "",
    "order_id": "",
    "email": ""
  }
}

If the user's intent is unclear or missing info, set action to "CLARIFY" and add:
{
  "action": "CLARIFY",
  "message": "Could you please provide your order ID?",
  "parameters": {}
}

Rules:
- Do NOT hallucinate data
- Keep responses structured and concise
- Return ONLY valid JSON, no extra text
"""


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _extract_json_text(raw: str) -> str:
    """Strip markdown code fences and return the raw JSON string."""
    match = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
    if match:
        return match.group(1).strip()
    match = re.search(r"(\{[\s\S]*\})", raw)
    if match:
        return match.group(1).strip()
    return raw.strip()


def _is_daily_quota_exhausted(exc: Exception) -> bool:
    """Return True if the 429 is a non-retryable daily/project quota exhaustion."""
    msg = str(exc)
    # 'limit: 0' appears when the quota cap is set to 0 (free tier fully exhausted)
    return "limit: 0" in msg or "GenerateRequestsPerDayPerProject" in msg


def _classify_and_raise(exc: Exception):
    """
    Inspect a Gemini exception and raise the appropriate typed error.
    Called inside each API method before tenacity decides whether to retry.
    """
    msg = str(exc)
    if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
        if _is_daily_quota_exhausted(exc):
            raise QuotaExhaustedError(
                "Daily Gemini API quota exhausted. "
                "Please check your billing/plan at https://ai.dev/rate-limit "
                "or switch to a different API key."
            ) from exc
        else:
            raise RateLimitError(str(exc)) from exc
            
    if "503" in msg or "UNAVAILABLE" in msg or "high demand" in msg.lower():
        raise ServiceUnavailableError(
            "The Gemini model is currently experiencing high demand. "
            "Retrying with backoff, or failing over to secondary model..."
        ) from exc
        
    raise exc  # re-raise other errors as-is


def _should_retry(exc: Exception) -> bool:
    """tenacity predicate: retry on rate limits and temporary service overloads."""
    return isinstance(exc, (RateLimitError, ServiceUnavailableError))


# ─── GeminiClient ─────────────────────────────────────────────────────────────

class GeminiClient:
    def __init__(self):
        self.client = genai.Client(api_key=settings.GEMINI_API_KEY)
        self.primary_model = settings.GEMINI_MODEL
        self.fallback_model = settings.GEMINI_FALLBACK_MODEL

    def _generate(self, prompt: str, model_id: str) -> str:
        """Raw generate_content call — raises typed errors."""
        try:
            response = self.client.models.generate_content(
                model=model_id,
                contents=prompt,
            )
            return response.text
        except Exception as e:
            _classify_and_raise(e)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=15),
        retry=retry_if_exception(_should_retry),
        reraise=True,
    )
    def _generate_with_retry(self, prompt: str, model_id: str) -> str:
        """generate_content with per-minute rate-limit retry only."""
        return self._generate(prompt, model_id)

    def _generate_with_fallback(self, prompt: str) -> str:
        """
        Try primary model first. On QuotaExhaustedError or persistent ServiceUnavailableError,
        fall back to the smaller model.
        """
        try:
            return self._generate_with_retry(prompt, self.primary_model)
        except (QuotaExhaustedError, ServiceUnavailableError) as e:
            error_type = "quota exhausted" if isinstance(e, QuotaExhaustedError) else "service unavailable"
            logger.warning(
                f"Primary model '{self.primary_model}' {error_type}. "
                f"Trying fallback '{self.fallback_model}'…"
            )
            try:
                return self._generate_with_retry(prompt, self.fallback_model)
            except (QuotaExhaustedError, ServiceUnavailableError):
                if isinstance(e, QuotaExhaustedError):
                    raise QuotaExhaustedError(
                        f"Both '{self.primary_model}' and '{self.fallback_model}' quotas are exhausted. "
                        "Please wait until your quota resets or upgrade your Gemini plan."
                    )
                else:
                    raise ServiceUnavailableError(
                        f"Both models are currently unavailable due to high demand. Please try again in a few minutes."
                    )

    # ── Public API ────────────────────────────────────────────────────────────

    def get_structured_action(self, user_input: str) -> Dict[str, Any]:
        """
        Uses Master Prompt to parse user input into a structured action dict.
        Returns {"action": "...", "parameters": {...}} or raises QuotaExhaustedError.
        """
        full_prompt = MASTER_PROMPT + f"\nUser: {user_input}"
        try:
            raw = self._generate_with_fallback(full_prompt)
            text = _extract_json_text(raw)
            parsed = json.loads(text)
            logger.info(f"Structured action: {parsed}")
            return parsed
        except QuotaExhaustedError:
            raise  # Let app.py handle it with a user-friendly message
        except json.JSONDecodeError as e:
            logger.error(f"JSON parse error: {e}")
            return {"action": "UNKNOWN", "parameters": {}}

    def detect_intent(self, query: str) -> Intent:
        """Use Gemini to detect the user's intent."""
        prompt = f"""
        Analyze the following user query for a Shopify store assistant and determine the intent.

        Intents:
        1. PRODUCT_QUERY: User is asking about products, prices, availability, colors, sizes, or searching for items.
        2. ORDER_TRACKING: User is asking about their order status, tracking, shipping, or location of a package.
        3. UNKNOWN: Anything else.

        User Query: "{query}"

        Return ONLY the intent name (PRODUCT_QUERY, ORDER_TRACKING, or UNKNOWN).
        """
        try:
            raw = self._generate_with_fallback(prompt)
            intent_str = raw.strip().upper()
            if intent_str in [i.value for i in Intent]:
                return Intent(intent_str)
            return Intent.UNKNOWN
        except QuotaExhaustedError:
            raise
        except Exception as e:
            logger.error(f"Error detecting intent: {e}")
            return Intent.UNKNOWN

    def extract_entities(self, query: str, intent: Intent) -> Dict[str, Any]:
        """Extract relevant entities based on intent."""
        if intent == Intent.UNKNOWN:
            return {}

        prompt = f"""
        Extract relevant entities from this Shopify customer query.

        Intent: {intent.value}
        Query: "{query}"

        Return a JSON object with:
        - For PRODUCT_QUERY: {"product_name": "extracted product name or keyword"}
        - For ORDER_TRACKING: {"order_id": "extracted order ID or null", "email": "extracted email or null"}
        - For LIST_ORDERS: {"email": "extracted email if provided, else null"}

        Return ONLY valid JSON.
        """
        try:
            raw = self._generate_with_fallback(prompt)
            text = _extract_json_text(raw)
            return json.loads(text)
        except QuotaExhaustedError:
            raise
        except Exception as e:
            logger.error(f"Error extracting entities: {e}")
            return {}

    def format_human_response(self, query: str, data: Dict[str, Any], intent: Intent) -> str:
        """Format structured data into a friendly human response."""
        prompt = f"""
        You are a friendly Shopify AI Assistant. Turn the following structured data into a helpful, conversational response.

        User Query: "{query}"
        Intent: {intent.value}
        Data: {json.dumps(data)}

        If data is empty or indicates an error, politely explain that you couldn't find the information.
        Maintain a professional and helpful tone. Keep it concise (2-4 sentences max).
        """
        try:
            return self._generate_with_fallback(prompt).strip()
        except QuotaExhaustedError:
            raise
        except Exception as e:
            logger.error(f"Error formatting response: {e}")
            return "I apologize, but I encountered an error while processing your request."
