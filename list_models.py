import requests
import config

r = requests.get(
    "https://api.groq.com/openai/v1/models",
    headers={"Authorization": f"Bearer {config.GROQ_API_KEY}"},
    timeout=20,
)
r.raise_for_status()
for m in sorted(r.json()["data"], key=lambda m: m["id"]):
    print(m["id"])