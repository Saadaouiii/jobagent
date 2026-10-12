from agent import JobAgent

agent = JobAgent()
print("Job agent - describe the job you want ('quit' to exit)\n")

while True:
    text = input("you > ").strip()
    if text.lower() in {"quit", "exit", "q"}:
        break
    if not text:
        continue

    print("...thinking (a search can take up to a minute)")
    reply = agent.chat(text)

    if agent.last_results is not None:
        p = agent.last_profile
        print(f"\n[searched: {', '.join(p.titles)} | {p.location or 'any location'}"
              f"{' ' + p.country.upper() if p.country else ''}]")
        for n, r in enumerate(agent.last_results, 1):
            j = r["job"]
            print(f"{n:>2}. {r['score'] * 100:3.0f}%  {j.title} | {j.company} | {j.location}")
            print(f"      {j.url}")
        if agent.last_errors:
            print("source errors:", agent.last_errors)

    print(f"\nagent > {reply}\n")