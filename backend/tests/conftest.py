import os
import tempfile

# Point the app at a throwaway database BEFORE main.py is imported,
# so tests never touch the real notes.db.
os.environ["DB_DIR"] = tempfile.mkdtemp()
