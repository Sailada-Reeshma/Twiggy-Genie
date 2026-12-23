import json, os

base = "data/extracted"
for name in ["README.md", "restaurants.json", "dishes.json", "intents.json"]:
    path = os.path.join(base, name)
    if not os.path.exists(path):
        print("MISSING:", path)
        continue
    print(f"\n================ {name} ================")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if name.endswith(".md"):
        print(text[:1200])
    else:
        data = json.loads(text)
        if isinstance(data, list):
            print("Count:", len(data))
            print(json.dumps(data[0], indent=2)[:900])
        elif isinstance(data, dict):
            print("Keys:", list(data.keys()))
            print(json.dumps(data, indent=2)[:900])
