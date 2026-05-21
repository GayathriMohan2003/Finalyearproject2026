import json
import os
import sys
import pandas as pd
from collections import defaultdict

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["FLASK_ENV"] = "testing"

try:
    from chatbot import detect_intent, intent_data
    print("✅ Successfully imported detect_intent")
except ImportError as e:
    print(f"❌ Error: {e}")
    sys.exit(1)

def generate_confusion_matrix():
    all_intents = intent_data.get("intents", []) + intent_data.get("additional_intents", [])
    
    y_true = []
    y_pred = []
    labels = sorted(list(set([i["label"] for i in all_intents])))
    
    print(f"🔄 Processing {len(all_intents)} classes...")
    
    for intent in all_intents:
        label = intent["label"]
        for example in intent["examples"]:
            predicted = detect_intent(example)
            y_true.append(label)
            y_pred.append(predicted)
            
    # Create the matrix with pandas for easy visualization
    matrix = pd.crosstab(pd.Series(y_true, name='Actual'), 
                         pd.Series(y_pred, name='Predicted'), 
                         dropna=False)
    
    # Ensure all labels are present in both rows and columns
    for label in labels:
        if label not in matrix.index:
            matrix.loc[label] = 0
        if label not in matrix.columns:
            matrix[label] = 0
            
    # Sort for consistency
    matrix = matrix.reindex(index=labels, columns=labels).fillna(0).astype(int)
    
    # Save to CSV and Excel for the user
    csv_path = os.path.join(os.path.dirname(__file__), "confusion_matrix.csv")
    xlsx_path = os.path.join(os.path.dirname(__file__), "confusion_matrix.xlsx")
    
    matrix.to_csv(csv_path)
    matrix.to_excel(xlsx_path)
    
    print(f"✅ Confusion matrix saved to:")
    print(f"   - {csv_path}")
    print(f"   - {xlsx_path}")
    
    # Print a text summary of major overlaps
    print("\n💡 TOP MISCLASSIFICATIONS (Overlap):")
    for i in range(len(labels)):
        for j in range(len(labels)):
            if i != j and matrix.iloc[i, j] > 0:
                print(f"  - {labels[i]} misclassified as {labels[j]}: {matrix.iloc[i, j]} times")

if __name__ == "__main__":
    generate_confusion_matrix()
