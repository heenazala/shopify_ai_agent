# Shopify AI Agent (Production Grade)

A robust, modular Shopify AI assistant powered by **Gemini Pro**. This agent uses natural language processing to understand customer inquiries about products and order statuses.

## Features

- **LLM-Powered Intent Detection**: Uses Gemini 1.5 Pro to accurately understand user search intent.
- **Entity Extraction**: Automatically extracts product names, order IDs, and emails from conversational queries.
- **Robust Shopify Client**: Includes error handling, rate limiting detection, and clean data modeling.
- **Type Safety**: Built with Pydantic for rigorous data validation and structure.
- **Modular Architecture**: Clean separation of concerns between LLM logic, API clients, and core agent orchestration.

## Setup

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configuration**:
   Create a `.env` file in the root directory:
   ```env
   SHOPIFY_STORE_URL=your-store.myshopify.com
   SHOPIFY_ACCESS_TOKEN=shpat_xxx
   GEMINI_API_KEY=AIza_xxx
   GEMINI_MODEL=gemini-2.0-flash
   ```

## Usage

### Simple Query
```bash
python3 main.py "Do you have any red dresses in stock?"
```

### Order Tracking
```bash
python3 main.py "Where is my order #1001? My email is customer@example.com"
```

### JSON Output (for API integration)
```bash
python3 main.py "Show me the price of the summer shirt" --json
```

## Project Structure

- `src/agent.py`: Orchestrator of the agent logic.
- `src/llm_client.py`: Gemini Pro integration for intent and extraction.
- `src/shopify_client.py`: Robust API client for Shopify.
- `src/models.py`: Pydantic models for structured data.
- `src/config.py`: Configuration and environment management.
- `src/utils/logger.py`: Centralized logging.
