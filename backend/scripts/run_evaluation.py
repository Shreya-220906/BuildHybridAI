import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app.services import evaluation
r = evaluation.run(2000, 42); print(json.dumps({k: r[k] for k in ("baseline", "with_screen2care")}, indent=1))
