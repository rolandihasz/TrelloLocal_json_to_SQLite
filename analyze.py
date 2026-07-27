import json
import sys
from pathlib import Path

def analyze_json(file_path):
    print(f"Analyzing {file_path}...")
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
        
    print("\nTop-level keys and the number of items / size:")
    for key, value in data.items():
        if isinstance(value, list):
            print(f"- {key}: {len(value)} items")
        elif isinstance(value, dict):
            print(f"- {key}: dict with {len(value.keys())} keys")
        else:
            print(f"- {key}: {type(value).__name__} (value: {str(value)[:50]})")

if __name__ == "__main__":
    analyze_json(r"C:\Users\Workstation\.gemini\antigravity-ide\scratch\trello_import\lifestyle.json")
