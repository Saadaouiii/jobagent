import os 
from dotenv import load_dotenv

load_dotenv()

RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY", "")
MAX_TITLES_PER_SEARCH = 3
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
MIN_SCORE = 0.45
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
LLM_BASE_URL = "https://api.groq.com/openai/v1"
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")
CACHE_DAYS = 14
RESULTS_TO_SHOW = 10
AGGREGATORS = {"jobleadsuk", "jobleads"}