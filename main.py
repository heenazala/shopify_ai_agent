import argparse
import sys
import json
from src.agent import ShopifyAIAgent
from src.utils.logger import logger

def main():
    parser = argparse.ArgumentParser(description="Production-Grade Shopify AI Agent (Powered by Gemini Pro)")
    parser.add_argument("query", help="Customer query about products or orders")
    parser.add_argument("--json", action="store_true", help="Output raw JSON instead of human message")
    
    args = parser.parse_args()
    
    try:
        agent = ShopifyAIAgent()
        response = agent.process_query(args.query)
        
        if args.json:
            print(response.model_dump_json(indent=2))
        else:
            if response.success:
                print(f"\nAssistant: {response.message}")
            else:
                print(f"\nAssistant: {response.message}")
                
    except Exception as e:
        logger.error(f"Application Error: {e}")
        print(f"An unexpected error occurred. Please check the logs.")
        sys.exit(1)

if __name__ == "__main__":
    main()
