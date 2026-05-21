import json
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_FOLDER = os.path.join(BASE_DIR, "..", "datasets")
OUTPUT_FOLDER = os.path.join(BASE_DIR, "..", "processed")

os.makedirs(OUTPUT_FOLDER, exist_ok=True)

print("📂 Files found in datasets folder:")
files = os.listdir(INPUT_FOLDER)
print(files)

DATASET_CONFIG = {

    "emotional_support": {
        "key": "emotional",
        "text": lambda x: x if isinstance(x, str) else x.get("message", "")
    },

    "fir_guidance": {
        "key": "fir",
        "text": lambda x: x if isinstance(x, str) else x.get("content", "")
    },

    "intake_questions": {
        "key": "intake",
        "text": lambda x: x if isinstance(x, str) else x.get("question", "")
    },

    "intent_classification": {
        "key": "intent",
        "text": lambda x: (
            x if isinstance(x, str)
            else f"Intent: {x.get('intent','')} Example: {x.get('example','')}"
        )
    },

    "legal_sections": {
        "key": "legal",
        "text": lambda x: (
            x if isinstance(x, str)
            else f"Section {x.get('section','')}: {x.get('title','')} - {x.get('description','')}"
        )
    },

    "ngo_helplines": {
        "key": "ngo",
        "text": lambda x: (
            x if isinstance(x, str)
            else f"{x.get('name','')} NGO. Phone: {x.get('phone','')}. Services: {x.get('services','')}."
        )
    },

    "police_stations": {
        "key": "police",
        "text": lambda x: (
            x if isinstance(x, str)
            else f"{x.get('name','')} police station at {x.get('location','')}. Phone: {x.get('phone','')}."
        )
    },

    "lawyers": {
        "key": "lawyers",
        "text": lambda x: (
            x if isinstance(x, str)
            else f"Lawyer {x.get('name','')} in {x.get('location','')}. Fields: {', '.join(x.get('fields',[]))}. Phone: {x.get('mobile','')}."
        )
    }
}

for name, cfg in DATASET_CONFIG.items():
    file_found = None
    for f in files:
        if cfg["key"] in f.lower():
            file_found = f
            break

    if not file_found:
        print(f"⚠️ {name} skipped (file not found)")
        continue

    print(f"\n✅ Processing {name}")

    with open(os.path.join(INPUT_FOLDER, file_found), "r", encoding="utf-8") as f:
        data = json.load(f)

    documents = []
    metadata = []

    if name == "intent_classification":
        # Handle intent classification differently to index each example
        intents = data.get("intents", []) + data.get("additional_intents", [])
        for intent in intents:
            label = intent.get("label", "unknown")
            examples = intent.get("examples", [])
            for ex in examples:
                if ex.strip():
                    documents.append(ex)
                    metadata.append({"label": label, "text": ex})
    else:
        # Standard processing for other datasets
        if isinstance(data, dict):
            # Try to get the first list value (e.g. "lawyers", "sections")
            data_list = next((v for v in data.values() if isinstance(v, list)), [])
        else:
            data_list = data

        for item in data_list:
            text = cfg["text"](item)
            if isinstance(text, str) and text.strip():
                documents.append(text)
                metadata.append(item)

    out_file = os.path.join(OUTPUT_FOLDER, f"{name}.json")

    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(
            {"documents": documents, "metadata": metadata},
            f,
            indent=2,
            ensure_ascii=False
        )

    print(f"📁 Saved → {out_file}")
