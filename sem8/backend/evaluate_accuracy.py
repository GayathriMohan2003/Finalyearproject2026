import json
import os
import sys
from collections import defaultdict

# Add backend to path to import detect_intent
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Mocking Flask to avoid starting the server
os.environ["FLASK_ENV"] = "testing"

try:
    from chatbot import detect_intent, intent_data
    print("✅ Successfully imported detect_intent from chatbot.py")
except ImportError as e:
    print(f"❌ Error importing from chatbot.py: {e}")
    sys.exit(1)

def evaluate():
    # Load all intents and examples
    intents = intent_data.get("intents", [])
    additional_intents = intent_data.get("additional_intents", [])
    all_intents = intents + additional_intents

    results = []
    y_true = []
    y_pred = []

    print("\n🧪 Running evaluation on intent classification...")
    print(f"Total intent categories: {len(all_intents)}")

    for intent in all_intents:
        label = intent["label"]
        examples = intent["examples"]
        
        print(f"  Processing {label} ({len(examples)} examples)...")
        
        for example in examples:
            predicted = detect_intent(example)
            y_true.append(label)
            y_pred.append(predicted)
            
            if predicted != label:
                results.append({
                    "text": example,
                    "expected": label,
                    "predicted": predicted
                })

    # Calculate metrics
    total = len(y_true)
    correct = sum(1 for gt, pr in zip(y_true, y_pred) if gt == pr)
    accuracy = correct / total if total > 0 else 0

    # Precision, Recall, F1 per class
    classes = sorted(list(set(y_true)))
    report = {}

    for cls in classes:
        tp = sum(1 for gt, pr in zip(y_true, y_pred) if gt == cls and pr == cls)
        fp = sum(1 for gt, pr in zip(y_true, y_pred) if gt != cls and pr == cls)
        fn = sum(1 for gt, pr in zip(y_true, y_pred) if gt == cls and pr != cls)
        
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0
        f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
        
        report[cls] = {
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "count": y_true.count(cls)
        }

    # Print Report
    print("\n" + "="*80)
    print(f"{'INTENT CLASSIFICATION REPORT':^80}")
    print("="*80)
    print(f"{'Label':<30} | {'Precision':<10} | {'Recall':<10} | {'F1-Score':<10} | {'Count':<5}")
    print("-" * 80)
    
    for cls, metrics in report.items():
        print(f"{cls:<30} | {metrics['precision']:<10.2f} | {metrics['recall']:<10.2f} | {metrics['f1']:<10.2f} | {metrics['count']:<5}")

    print("-" * 80)
    print(f"{'OVERALL ACCURACY':<30} | {accuracy:<10.2%}")
    print("="*80)

    # Print some misclassifications
    if results:
        print("\n⚠️  MISCLASSIFICATIONS:")
        for res in results[:10]:  # Show first 10
            print(f"  - Query: \"{res['text']}\"")
            print(f"    Expected: {res['expected']} | Predicted: {res['predicted']}")
        if len(results) > 10:
            print(f"  ... and {len(results) - 10} more.")

    return accuracy, report, results

if __name__ == "__main__":
    evaluate()
