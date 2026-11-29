import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.setdefault("SCHEDULER_ENABLED", "false")
from app.main import app
from app.core.enums import all_enums
root = os.path.join(os.path.dirname(os.path.dirname(__file__)), "..", "contracts"); os.makedirs(root, exist_ok=True)
json.dump(app.openapi(), open(os.path.join(root, "openapi.json"), "w"), indent=1)
json.dump(all_enums(), open(os.path.join(root, "enums.json"), "w"), indent=1)
print("exported to contracts/")
