import streamlit as st
import json
import time
from src.llm_client import GeminiClient, QuotaExhaustedError
from src.router import handle_action
from src.utils.logger import logger
from src.config import settings

# ─── Page config (must be first Streamlit call) ──────────────────────────────
st.set_page_config(
    page_title="Shopify AI Assistant",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ──────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap');

    /* --- Global & Layout --- */
    html, body, [class*="css"] {
        font-family: 'Outfit', sans-serif !important;
    }
    .stApp {
        background: #f8fafc;
    }
    .block-container {
        padding-top: 0.5rem !important;
        padding-bottom: 1rem !important;
        max-width: 1200px !important;
    }
    
    /* --- Sidebar Enhancements --- */
    [data-testid="stSidebar"] {
        background-color: #002e6e !important;
        background-image: linear-gradient(180deg, #002e6e 0%, #001f4d 100%) !important;
    }
    [data-testid="stSidebar"] * {
        color: #f1f5f9 !important;
    }
    [data-testid="stSidebar"] .stButton button {
        background: rgba(255, 255, 255, 0.05) !important;
        border: 1px solid rgba(255, 255, 255, 0.1) !important;
        color: white !important;
    }
    [data-testid="stSidebar"] .stButton button:hover {
        background: rgba(255, 255, 255, 0.1) !important;
        border-color: rgba(255, 255, 255, 0.2) !important;
    }
    
    #MainMenu, footer, header { visibility: hidden; }

    /* --- Hero Section (Compact) --- */
    .hero-header {
        text-align: center;
        padding: 1.2rem 1rem 0.8rem;
        background: linear-gradient(135deg, #eef2ff 0%, #e0e7ff 100%);
        border-radius: 16px;
        margin-bottom: 0.8rem;
        border: 1px solid #dee2e6;
    }
    .hero-title {
        font-size: 2rem !important;
        font-weight: 800 !important;
        color: #1e3a8a !important;
        margin-bottom: 0.2rem !important;
        letter-spacing: -0.02em;
    }
    .hero-subtitle {
        color: #64748b !important;
        font-size: 0.85rem !important;
    }

    /* --- Sections & Titles --- */
    .section-title {
        color: #475569;
        font-size: 0.8rem;
        font-weight: 700;
        margin: 0.8rem 0 0.4rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        display: flex;
        align-items: center;
        gap: 8px;
    }

    /* --- Cards (Improved Visibility) --- */
    .glass-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 14px;
        padding: 0.8rem;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05);
        margin-bottom: 0.8rem;
    }
    
    .product-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 0.8rem;
        transition: all 0.2s ease;
        display: flex;
        flex-direction: column;
        gap: 0.5rem;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
        opacity: 1 !important;
    }
    .product-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
        border-color: #cbd5e1;
    }
    .product-title {
        color: #1e293b !important;
        font-weight: 700 !important;
        font-size: 0.95rem !important;
    }
    .product-price {
        color: #2563eb !important;
        font-weight: 800 !important;
        font-size: 1.1rem !important;
    }
    .product-id {
        color: #94a3b8 !important;
        font-size: 0.7rem !important;
        font-family: monospace;
    }

    /* --- Chat Bubbles --- */
    .chat-bubble {
        padding: 0.8rem 1rem;
        border-radius: 14px;
        margin-bottom: 0.6rem;
        max-width: 90%;
        line-height: 1.4;
        font-size: 0.92rem;
    }
    .chat-user {
        background: #4f46e5;
        color: white;
        margin-left: auto;
        border-bottom-right-radius: 4px;
        box-shadow: 0 4px 6px -1px rgba(79, 70, 229, 0.2);
        padding: 0.8rem 1rem;
        border-radius: 14px 14px 4px 14px;
        margin-bottom: 0.8rem;
        text-align: right;
    }
    .chat-assist {
        background: #f1f5f9;
        color: #1e293b;
        border: 1px solid #e2e8f0;
        border-radius: 14px 14px 14px 4px;
        padding: 0.8rem 1rem;
        margin-bottom: 0.8rem;
    }
    .user-label { color: #64748b; font-size: 0.7rem; text-align: right; margin-bottom: 0.2rem; }

    /* --- Form Fixes --- */
    .stTextInput input {
        border-radius: 10px !important;
        padding: 0.5rem 0.8rem !important;
        border: 1px solid #e2e8f0 !important;
        background: white !important;
    }
    .stButton button {
        border-radius: 8px !important;
        font-weight: 600 !important;
        transition: all 0.2s !important;
        height: auto !important;
        padding: 0.3rem 0.6rem !important;
    }
    
    /* --- Animations --- */
    @keyframes fadeIn {
        from { opacity: 0; transform: translateY(5px); }
        to { opacity: 1; transform: translateY(0); }
    }
    .animate-in {
        animation: fadeIn 0.3s ease-out forwards;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ─── Session state ────────────────────────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []
if "last_ai_output" not in st.session_state:
    st.session_state.last_ai_output = None
if "last_result" not in st.session_state:
    st.session_state.last_result = None
if "input_key_suffix" not in st.session_state:
    st.session_state.input_key_suffix = 0
if "auto_submit" not in st.session_state:
    st.session_state.auto_submit = False

# ─── Helpers ──────────────────────────────────────────────────────────────────
@st.cache_resource
def get_llm_client():
    return GeminiClient()

def set_query(query: str):
    """Callback to update the query input field directly and trigger auto-submit."""
    st.session_state.input_key_suffix += 1
    st.session_state[f"user_input_field_{st.session_state.input_key_suffix}"] = query
    st.session_state.auto_submit = True

def render_empty_state():
    """Render a beautiful empty state for the results panel."""
    st.markdown(
        """
        <div style="text-align:center; padding:2rem 1rem; border:2px dashed #cbd5e1; border-radius:16px; margin-top:1rem;">
            <div style="font-size:2rem; margin-bottom:0.5rem; opacity:0.3;">🔭</div>
            <div style="font-weight:600; color:#475569; font-size:1rem;">Awaiting Command</div>
            <div style="color:#64748b; font-size:0.8rem; margin-top:0.2rem;">
                Ask about products, details, or orders.
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

QUICK_ACTIONS = [
    ("📦 All Products", "Show me all products"),
    ("👟 Search Nike", "Find Nike shoes"),
    ("🔍 Search Hoodie", "Search for hoodies"),
    ("📋 Order Status", "Get order details for order 1001"),
    ("🚚 Track Order", "Track my order 1001"),
]

ACTION_ICONS = {
    "GET_PRODUCTS":   "📦",
    "SEARCH_PRODUCT": "🔍",
    "GET_ORDER":      "📋",
    "TRACK_ORDER":    "🚚",
    "CLARIFY":        "❓",
    "UNKNOWN":        "⚠️",
}

def render_product_card(product: dict):
    title = product.get("title", "Untitled Product")
    price = product.get("price", "0.00")
    handle = product.get("handle", "")
    p_id = product.get("id", "N/A")
    st.markdown(
        f"""
        <div class="product-card animate-in">
            <div style="display:flex; justify-content:space-between; align-items:start;">
                <div class="product-title">{title}</div>
                <div class="product-id">ID: {p_id}</div>
            </div>
            <div style="display:flex; align-items:baseline; gap:8px;">
                <span class="product-price">${price}</span>
            </div>
            <div style="font-size:0.7rem; color:#94a3b8; font-family:monospace; margin-top:2px;">
                /{handle}
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

def render_order_card(order: dict):
    oid = order.get("order_number") or order.get("order_id", "Unknown")
    total = order.get("total_price") or order.get("total", "0.00")
    status = (order.get("financial_status") or "pending").upper()
    f_status = (order.get("fulfillment_status") or "unfulfilled").upper()
    items = order.get("line_items") or order.get("items", [])
    st.markdown(
        f"""
        <div class="glass-card animate-in">
            <div style="display:flex; justify-content:space-between; margin-bottom:0.5rem;">
                <div>
                    <div style="font-size:0.7rem; color:#64748b;">Order</div>
                    <div style="font-size:1rem; font-weight:700; color:#1e3a8a;">#{oid}</div>
                </div>
                <div style="text-align:right;">
                    <div style="font-size:0.7rem; color:#64748b;">Total</div>
                    <div class="product-price">${total}</div>
                </div>
            </div>
            <div style="display:flex; gap:8px; margin-bottom:1rem;">
                <div style="font-size:0.65rem; padding:2px 6px; border-radius:4px; background:#dcfce7; color:#166534; font-weight:bold;">{status}</div>
                <div style="font-size:0.65rem; padding:2px 6px; border-radius:4px; background:#eff6ff; color:#1e40af; font-weight:bold;">{f_status}</div>
            </div>
            <div style="border-top:1px solid #e2e8f0; padding-top:0.5rem;">
                {"".join([f'<div style="font-size:0.8rem; color:#1e293b;">• {i["name"] if isinstance(i, dict) else i}</div>' for i in items][:3])}
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

# ─── Sidebar ─────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        """
        <div style="padding: 0.5rem 0 1rem; text-align:center;">
            <div style="font-size: 2rem;">🛍️</div>
            <div style="font-size: 1.1rem; font-weight:700; color:white;">Shopify AI</div>
        </div>
        """,
        unsafe_allow_html=True
    )
    st.markdown('<div style="color:rgba(241,245,249,0.5); font-size:0.65rem; font-weight:700; margin-bottom:0.5rem; text-transform:uppercase;">QUICK ACCESS</div>', unsafe_allow_html=True)
    for label, query in QUICK_ACTIONS:
        st.button(label, key=f"sidebar_{label}", use_container_width=True, on_click=set_query, args=(query,))
    
    if st.button("🗑️ Reset Session", key="clear_chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.last_ai_output = None
        st.session_state.last_result = None
        st.rerun()

# ─── Hero Header ──────────────────────────────────────────────────────────────
st.markdown(
    """
    <div class="hero-header">
        <h1 class="hero-title">🛍️ Shopify AI Assistant</h1>
        <p class="hero-subtitle">Powered by Gemini AI · Ask about products, orders & tracking</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ─── Main layout ──────────────────────────────────────────────────────────────
chat_col, result_col = st.columns([1.1, 0.9], gap="medium")

with chat_col:
    st.markdown('<div class="section-title">⚡ Quick Actions</div>', unsafe_allow_html=True)
    qa_cols = st.columns(len(QUICK_ACTIONS))
    for i, (label, query) in enumerate(QUICK_ACTIONS):
        with qa_cols[i]:
            st.button(label, key=f"qa_{i}", use_container_width=True, on_click=set_query, args=(query,))

    input_key = f"user_input_field_{st.session_state.input_key_suffix}"
    with st.form(key="query_form", clear_on_submit=True):
        user_input = st.text_input("Ask your question", placeholder="e.g. Show all products...", label_visibility="collapsed", key=input_key)
        submitted = st.form_submit_button("✨ Ask AI")

    # Unified Processing Logic
    trigger_process = submitted or st.session_state.auto_submit
    if trigger_process:
        input_to_use = user_input if submitted else st.session_state[input_key]
        if input_to_use.strip():
            st.session_state.auto_submit = False # Reset
            user_msg = input_to_use.strip()
            with st.spinner("🤖 Thinking..."):
                try:
                    llm = get_llm_client()
                    t0 = time.perf_counter()
                    ai_output = llm.get_structured_action(user_msg)
                    elapsed = time.perf_counter() - t0
                    result = handle_action(ai_output)
                    
                    action = ai_output.get("action", "UNKNOWN")
                    if action == "CLARIFY":
                        assistant_reply = ai_output.get("message", "Could you clarify?")
                    elif "error" in result:
                        assistant_reply = f"❌ {result['error']}"
                    elif action == "GET_PRODUCTS":
                        assistant_reply = f"Found **{result.get('count', 0)} products**."
                    elif action == "SEARCH_PRODUCT":
                        assistant_reply = f"Found matches for *\"{ai_output.get('parameters', {}).get('product_name','')}\"*."
                    elif action == "GET_ORDER":
                        assistant_reply = f"Order **#{result.get('order_number') or result.get('order_id')}** status: {result.get('financial_status')}."
                    else:
                        assistant_reply = f"{ACTION_ICONS.get(action, '')} Processed {action}."

                    st.session_state.messages.append({"role": "user", "content": user_msg})
                    st.session_state.messages.append({"role": "assistant", "content": assistant_reply, "elapsed": f"{elapsed:.2f}s"})
                    st.session_state.last_ai_output = ai_output
                    st.session_state.last_result = result
                except QuotaExhaustedError:
                    st.error("Quota exhausted.")
                except Exception as e:
                    st.error(f"Error: {e}")

    # Conversation rendered in reverse (latest top)
    st.markdown('<div class="section-title">💬 Conversation</div>', unsafe_allow_html=True)
    if not st.session_state.messages:
        st.markdown('<div class="glass-card" style="text-align:center; color:#94a3b8;">✨ Ask a question!</div>', unsafe_allow_html=True)
    else:
        for msg in reversed(st.session_state.messages):
            if msg["role"] == "user":
                st.markdown(f'<div class="chat-user">{msg["content"]}</div>', unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="chat-assist">{msg["content"]}</div>', unsafe_allow_html=True)

with result_col:
    st.markdown('<div class="section-title">🤖 AI Decision</div>', unsafe_allow_html=True)
    if st.session_state.last_ai_output:
        st.json(st.session_state.last_ai_output)
    else:
        st.markdown('<div class="glass-card">Awaiting query...</div>', unsafe_allow_html=True)

    st.markdown('<div class="section-title">📦 Shopify Result</div>', unsafe_allow_html=True)
    if st.session_state.last_result:
        res = st.session_state.last_result
        if "error" in res:
            st.error(res["error"])
        else:
            products = res.get("products", [])
            if products:
                st.markdown(f"**{len(products)} Results**")
                cols = st.columns(2)
                for idx, p in enumerate(products):
                    with cols[idx % 2]:
                        render_product_card(p)
            elif "orders" in res:
                for o in res["orders"]:
                    render_order_card(o)
            elif "order_id" in res:
                render_order_card(res)
            else:
                st.json(res)
    else:
        render_empty_state()
