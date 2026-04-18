from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class Intent(str, Enum):
    PRODUCT_QUERY = "PRODUCT_QUERY"
    ORDER_TRACKING = "ORDER_TRACKING"
    UNKNOWN = "UNKNOWN"

class ProductVariant(BaseModel):
    title: str
    price: str
    available: bool
    options: List[str]

class ProductInfo(BaseModel):
    id: int
    title: str
    handle: str
    price_range: str
    availability: str
    description: str
    variants: List[ProductVariant]
    online_store_url: Optional[str] = None

class OrderStatus(BaseModel):
    order_id: str
    status: str
    financial_status: str
    fulfillment_status: Optional[str]
    tracking_number: Optional[str] = None
    tracking_company: Optional[str] = None
    order_url: Optional[str] = None

class AgentResponse(BaseModel):
    intent: Intent
    success: bool
    data: Optional[Dict[str, Any]] = None
    message: str
    raw_query: str
