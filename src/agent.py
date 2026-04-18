from typing import Dict, Any, Optional
from .llm_client import GeminiClient
from .shopify_client import ShopifyClient
from .models import Intent, AgentResponse, ProductInfo, ProductVariant, OrderStatus
from .utils.logger import logger

class ShopifyAIAgent:
    def __init__(self):
        self.llm = GeminiClient()
        self.shopify = ShopifyClient()

    def process_query(self, query: str) -> AgentResponse:
        logger.info(f"Processing query: {query}")
        
        # 1. Detect Intent
        intent = self.llm.detect_intent(query)
        logger.info(f"Detected intent: {intent}")
        
        # 2. Extract Entities
        entities = self.llm.extract_entities(query, intent)
        logger.info(f"Extracted entities: {entities}")
        
        # 3. Handle based on intent
        if intent == Intent.PRODUCT_QUERY:
            return self.handle_product_query(query, entities)
        elif intent == Intent.ORDER_TRACKING:
            return self.handle_order_tracking(query, entities)
        else:
            return AgentResponse(
                intent=Intent.UNKNOWN,
                success=False,
                message="I'm sorry, I can only help with product searches and order tracking.",
                raw_query=query
            )

    def handle_product_query(self, query: str, entities: Dict[str, Any]) -> AgentResponse:
        product_name = entities.get("product_name")
        if not product_name:
            return AgentResponse(intent=Intent.PRODUCT_QUERY, success=False, message="What product are you looking for?", raw_query=query)
        
        products = self.shopify.search_products(product_name)
        if not products:
            return AgentResponse(intent=Intent.PRODUCT_QUERY, success=False, message=f"No products found for '{product_name}'.", raw_query=query)
            
        # Format first product found into structured model
        p = products[0]
        variants = [
            ProductVariant(
                title=v.get("title"),
                price=v.get("price"),
                available=v.get("inventory_quantity", 0) > 0,
                options=[v.get(f"option{i}") for i in range(1, 4) if v.get(f"option{i}")]
            ) for v in p.get("variants", [])
        ]
        
        prod_info = {
            "name": p.get("title"),
            "price": variants[0].price if variants else "N/A",
            "availability": "In Stock" if any(v.available for v in variants) else "Out of Stock",
            "description": p.get("body_html", ""),
            "link": f"https://{self.shopify.base_url.split('/')[2]}/products/{p.get('handle')}"
        }

        
        human_msg = self.llm.format_human_response(query, prod_info, Intent.PRODUCT_QUERY)
        
        return AgentResponse(
            intent=Intent.PRODUCT_QUERY,
            success=True,
            data=prod_info,
            message=human_msg,
            raw_query=query
        )

    def handle_order_tracking(self, query: str, entities: Dict[str, Any]) -> AgentResponse:
        order_id = entities.get("order_id")
        email = entities.get("email")
        
        if not order_id and not email:
            return AgentResponse(intent=Intent.ORDER_TRACKING, success=False, message="Please provide your Order ID or email address.", raw_query=query)
            
        order = self.shopify.get_order_by_id_or_email(order_id, email)
        if not order:
            return AgentResponse(intent=Intent.ORDER_TRACKING, success=False, message="I couldn't find an order with those details.", raw_query=query)
            
        fulfillment = order.get("fulfillments", [])
        tracking = fulfillment[0] if fulfillment else {}
        
        order_status = {
            "order_id": str(order.get("id")),
            "status": order.get("financial_status"),
            "shipping_status": order.get("fulfillment_status") or "Processing",
            "tracking_number": tracking.get("tracking_number"),
            "courier": tracking.get("tracking_company")
        }
        
        human_msg = self.llm.format_human_response(query, order_status, Intent.ORDER_TRACKING)
        
        return AgentResponse(
            intent=Intent.ORDER_TRACKING,
            success=True,
            data=order_status,
            message=human_msg,
            raw_query=query
        )
