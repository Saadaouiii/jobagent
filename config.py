import os 
from dotenv import load_dotenv

load_dotenv()

RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY", "")
MAX_TITLES_PER_SEARCH = 3
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
MIN_SCORE = 0.2