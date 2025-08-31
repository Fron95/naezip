# config.py
from pathlib import Path
import os
try:
    from dotenv import load_dotenv; load_dotenv()
except Exception:
    pass

def find_root(start=None, markers=(".git","mian.py", "requirements.txt")):
    p = (start or Path.cwd()).resolve()
    for parent in [p, *p.parents]:
        if any((parent/m).exists() for m in markers):
            return parent
    return p

BASE_DIR = Path(os.getenv("PROJECT_ROOT") or find_root())
