"""python scripts/seed_demo.py  -> wipes DB and loads canonical demo state (also what POST /sim/reset does)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from app.db.seed import seed
seed.reset_demo(); print("demo data seeded")
