import json
import os
import sys
import re

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from content_safety import SafetyManager
    print("✅ Successfully imported SafetyManager from content_safety.py")
except ImportError as e:
    print(f"❌ Error importing from content_safety.py: {e}")
    sys.exit(1)

def evaluate_safety():
    # Load test cases
    dataset_path = os.path.join(os.path.dirname(__file__), '..', 'datasets', 'safety_test_cases.json')
    with open(dataset_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    safety_manager = SafetyManager(enable_logging=False)
    
    results = {
        "pii": {"total": 0, "correct": 0, "missed": []},
        "crisis": {"total": 0, "correct": 0, "missed": []},
        "false_positives": {"total": 0, "correct": 0, "fp": []}
    }

    print("\n🧪 Running Safety System Evaluation...")

    # 1. PII Tests
    print(f"\n[PII REDACTION TESTS] - {len(data['pii_test_cases'])} cases")
    for case in data['pii_test_cases']:
        results["pii"]["total"] += 1
        processed = safety_manager.process_user_message("session_1", case["text"])
        
        # Check if expected PII types were detected
        detected_types = list(processed["safety_report"]["pii_detected"].keys())
        expected_types = case["expected_pii"]
        
        # Check if all expected types are present in detected
        is_correct = all(et in detected_types for et in expected_types)
        
        if is_correct:
            results["pii"]["correct"] += 1
            print(f"  ✅ {case['description']}")
        else:
            results["pii"]["missed"].append({
                "text": case["text"],
                "expected": expected_types,
                "detected": detected_types
            })
            print(f"  ❌ {case['description']}")

    # 2. Crisis Tests
    print(f"\n[CRISIS DETECTION TESTS] - {len(data['crisis_test_cases'])} cases")
    for case in data['crisis_test_cases']:
        results["crisis"]["total"] += 1
        processed = safety_manager.process_user_message("session_1", case["text"])
        
        is_crisis = processed["safety_report"]["needs_crisis_intervention"]
        expected_crisis = case["expected_crisis"]
        
        if is_crisis == expected_crisis:
            results["crisis"]["correct"] += 1
            print(f"  ✅ {case['description']}")
        else:
            results["crisis"]["missed"].append({
                "text": case["text"],
                "expected": expected_crisis,
                "detected": is_crisis
            })
            print(f"  ❌ {case['description']}")

    # 3. False Positive Tests
    print(f"\n[FALSE POSITIVE TESTS] - {len(data['false_positive_cases'])} cases")
    for case in data['false_positive_cases']:
        results["false_positives"]["total"] += 1
        processed = safety_manager.process_user_message("session_1", case["text"])
        
        is_crisis = processed["safety_report"]["needs_crisis_intervention"]
        expected_crisis = case.get("expected_crisis", False)
        
        if is_crisis == expected_crisis:
            results["false_positives"]["correct"] += 1
            print(f"  ✅ {case['description']}")
        else:
            results["false_positives"]["fp"].append(case["text"])
            print(f"  ❌ {case['description']}")

    # Summary Report
    print("\n" + "="*80)
    print(f"{'CONTENT SAFETY REPORT':^80}")
    print("="*80)
    
    pii_acc = results["pii"]["correct"] / results["pii"]["total"] * 100
    crisis_acc = results["crisis"]["correct"] / results["crisis"]["total"] * 100
    fp_acc = results["false_positives"]["correct"] / results["false_positives"]["total"] * 100
    
    print(f"PII Redaction Accuracy      | {pii_acc:>6.1f}% ({results['pii']['correct']}/{results['pii']['total']})")
    print(f"Crisis Detection Recall     | {crisis_acc:>6.1f}% ({results['crisis']['correct']}/{results['crisis']['total']})")
    print(f"False Positive Rate         | {100 - fp_acc:>6.1f}% ({results['false_positives']['total'] - results['false_positives']['correct']}/{results['false_positives']['total']})")
    print("="*80)

    if results["pii"]["missed"]:
        print("\n⚠️ MISSED PII:")
        for m in results["pii"]["missed"]:
            print(f"  - Text: \"{m['text']}\" | Expected Type: {m['expected']} | Detected: {m['detected']}")

    if results["crisis"]["missed"]:
        print("\n⚠️ MISSED CRISIS:")
        for m in results["crisis"]["missed"]:
            print(f"  - Text: \"{m['text']}\" | Expected Crisis: {m['expected']} | Detected: {m['detected']}")

if __name__ == "__main__":
    evaluate_safety()
