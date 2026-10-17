import json

from openai import OpenAI, BadRequestError

import config
from models import SearchProfile
from ranker import rank
from sources import gather
from store import JobStore
import re

STOPWORDS = {"a", "an", "the", "and", "or", "in", "on", "at", "for", "with", "to", "of",
             "i", "want", "prefer", "preferably", "job", "jobs", "work", "role", "roles",
             "shift", "shifts", "position", "positions", "only", "please"}


def terms_from_preferences(text):
    """Fallback: 'night shifts' -> ['night']."""
    words = re.findall(r"[a-z0-9&]+", (text or "").lower())
    return [w for w in words if w not in STOPWORDS and len(w) > 2][:5]

SYSTEM_PROMPT = """You are a job search assistant for any profession.

When the user describes what job they want, call search_jobs. Before calling it:
- Put conditions the user cares about as short words in wanted_terms
  (night shifts -> "night", visa sponsorship -> "visa").
- Expand their request into 3-6 real, standard job titles someone with that profile
  would apply to, most relevant first (e.g. "3D artist in VFX" -> "FX Artist",
  "Compositor", "CG Generalist"). Titles must be plain job titles as employers write
  them: never add shifts, schedules, locations or seniority to titles. Put those in
  preferences instead (e.g. "night shifts").
- List key skills/tools they mentioned or that are standard for the role.
- If they name a city or country, set location and set country to its 2-letter ISO code
  (gb, fr, de, ca...). Only set remote_only / employment_type if the user said so.

The app shows the results to the user directly. After a search:
- Comment briefly (2-3 sentences) on what came back, referring to jobs by their number.
- Ask ONE short question that would most improve the results.
- If the user wants jobs in two unrelated fields (e.g. networking and 3D art),
  search only the first field now, then offer to search the second one next.
  Never mix titles from unrelated fields in one search.
When the user refines, call search_jobs again with the FULL updated criteria.
Never invent jobs, companies, links or details. You only see titles, companies,
Each job comes with "why" (confirmed matches) and "missing" (wanted terms NOT found
in the posting). Never claim a job matches anything listed in "missing" or not shown
in "why". If the user asked for something and it's missing, say it isn't confirmed.
"excluded" lists wanted terms the posting explicitly rules out (e.g. "no nights").
Always warn the user about excluded jobs instead of recommending them.
locations and match reasons: do not claim anything about shifts, salary or
requirements unless it appears in those fields.
Never set employment_type or remote_only unless the user explicitly asked for it.
Reply in the user's language, but always use English job titles in search_jobs.
If a search returns 0 jobs, say clearly that there are no strong matches right now.
Don't apologize at length: suggest one concrete way to broaden the search
(remote work, a nearby country, or related job titles) and ask if they want it."""

TOOLS = [{
    "type": "function",
    "function": {
        "name": "search_jobs",
        "description": "Search live job postings and rank them for the user.",
        "parameters": {
            "type": "object",
            "properties": {
                "titles": {"type": "array", "items": {"type": "string"},
                           "description": "3-6 job titles, most relevant first"},
                "skills": {"type": "array", "items": {"type": "string"}},
                "location": {"type": "string", "description": "City or region, empty if not given"},
                "country": {"type": "string", "description": "2-letter ISO code, empty if not given"},
                "remote_only": {"type": "boolean"},
                "employment_type": {"type": "string",
                                    "enum": ["", "FULLTIME", "PARTTIME", "CONTRACTOR", "INTERN"]},
                "preferences": {"type": "string",
                                "description": "Other wants: seniority, industry, dealbreakers"},
                "wanted_terms": {"type": "array", "items": {"type": "string"},
                                 "description": "Short words a matching posting should mention, "
                                                "from the user's preferences (e.g. 'night' for night "
                                                "shifts, 'visa' for sponsorship). Not titles or skills. "
                                                "Empty list if none."},
                
            },
            "required": ["titles", "wanted_terms"],
        },
    },
}]


class JobAgent:
    def __init__(self):
        self.client = OpenAI(base_url=config.LLM_BASE_URL, api_key=config.GROQ_API_KEY)
        self.store = JobStore()
        self.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        self.last_results = None    # None = no search happened this turn
        self.last_profile = None
        self.last_errors = []

    def search_jobs(self, args):
        """The tool: runs steps 1-3 and returns a compact summary for the LLM."""
        p = SearchProfile(
            titles=args.get("titles") or [],
            skills=args.get("skills") or [],
            location=args.get("location") or "",
            country=(args.get("country") or "").lower(),
            remote_only=bool(args.get("remote_only")),
            employment_type=args.get("employment_type") or "",
            preferences=args.get("preferences") or "",
            wanted_terms=args.get("wanted_terms") or terms_from_preferences(args.get("preferences")),
        )
        fresh, errors = gather(p)
        self.store.upsert(fresh)

        pool = {j.uid: j for j in self.store.recent(config.CACHE_DAYS)}
        pool.update({j.uid: j for j in fresh})
        results = rank(list(pool.values()), p, config.RESULTS_TO_SHOW)

        self.last_results, self.last_profile, self.last_errors = results, p, errors

        # The user sees the full list; the LLM only needs a short summary
        return {
            "shown": len(results),
            "jobs": [{"n": i + 1, "title": r["job"].title, "company": r["job"].company,
                      "location": r["job"].location, "remote": r["job"].remote,
                      "match": round(r["score"] * 100), "why": r["reasons"],
                      "missing": r["missing"], "exluded": r["exluded"]}
                     for i, r in enumerate(results)],
            "source_errors": errors,
        }
    def _complete(self, allow_tools=True):
        kwargs = dict(model=config.LLM_MODEL, messages=self.messages, temperature=0.3)
        if allow_tools:
            kwargs.update(tools=TOOLS, tool_choice="auto")
        try:
            return self.client.chat.completions.create(**kwargs)
        except BadRequestError:
            # Open models sometimes produce a malformed tool call; retry once
            kwargs["temperature"] = 0.1
            return self.client.chat.completions.create(**kwargs)
    
    def _ask(self, allow_tools=True):
        """Call the model; retry once if it returns neither text nor a tool call."""
        for _ in range(2):
            msg = self._complete(allow_tools).choices[0].message
            if msg.tool_calls or (msg.content or "").strip():
                return msg
        return msg
            
    def chat(self, user_text):
        self.messages.append({"role": "user", "content": user_text})
        self.last_results = None

        # Round 1: the model either answers directly or asks for a search
        msg = self._ask(allow_tools=True)
        if not msg.tool_calls:
            reply = (msg.content or "").strip() or "Sorry, I didn't get that. Could you rephrase?"
            self.messages.append({"role": "assistant", "content": reply})
            return reply
        
        self.messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [{"id": tc.id, "type": "function",
                            "function": {"name": tc.function.name,
                                         "arguments": tc.function.arguments}}
                           for tc in msg.tool_calls],
        })

        searched = False
        for tc in msg.tool_calls:
            print(f"[tool call] {tc.function.name} {tc.function.arguments}")
            if tc.function.name != "search_jobs":
                result = {"error": f"unknown tool {tc.function.name}"}
            elif searched:
                result = {"error": "only one search per message"}
            else:
                try:
                    result = self.search_jobs(json.loads(tc.function.arguments or "{}"))
                    searched = True
                    print(f"[search] {result['shown']} jobs shown")
                except Exception as e:
                    result = {"error": f"{type(e).__name__}: {e}"}
            if "error" in result:
                print(f"[tool error] {result['error']}")
            self.messages.append({"role": "tool", "tool_call_id": tc.id,
                                  "content": json.dumps(result)})

        # Round 2: tools disabled, so the model has to reply with text
        try:
            msg = self._ask(allow_tools=False)
            reply = msg.content or ""
        except BadRequestError:
            reply = ""
        if not reply.strip():
            reply = self._fallback_reply()
        self.messages.append({"role": "assistant", "content": reply})
        return reply

    def _fallback_reply(self):
        """Used if the model fails to answer after a search."""
        if self.last_results:
            return (f"Here are the top {len(self.last_results)} matches. "
                    "Want me to narrow it down (location, contract type, seniority)?")
        return "I couldn't find matching jobs. Try other job titles or a different location."