#!/usr/bin/env python3
"""Quick test of prompt parser"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import asyncio
from app.services.prompt_parser import PromptParser

async def test():
    parser = PromptParser()
    result = await parser.parse_prompt("Create fraud detection with random forest and SHAP values")
    
    print("✅ Prompt Parser Test:")
    print(f"   Model: {result['model_type']}")
    print(f"   Task: {result['task_type']}")
    print(f"   Features: {result['features']}")
    print(f"   Method: {result.get('parsing_method', 'rule_based')}")
    print(f"   Confidence: {result.get('confidence', 'medium')}")

if __name__ == "__main__":
    asyncio.run(test())

