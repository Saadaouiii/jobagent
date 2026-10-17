import streamlit as st

from agent import JobAgent
from ui_style import CSS, HERO, job_card_html

st.set_page_config(page_title="Job Agent", page_icon="✨", layout="centered")
st.markdown(CSS, unsafe_allow_html=True)

EXAMPLES = [
    "I'm a nurse looking for night shifts in London",
    "Junior data analyst, remote, SQL and Python",
    "3D artist looking for VFX work in Canada",
]
AVATARS = {"user": "🧑", "assistant": "✨"}


def init_state():
    if "agent" not in st.session_state:
        st.session_state.agent = JobAgent()
        st.session_state.history = []


def render_results(results, profile):
    where = profile.location or "any location"
    if profile.country:
        where += f" ({profile.country.upper()})"
    st.markdown(f'<div class="search-tag">🔎 {", ".join(profile.titles)} · {where}</div>',
                unsafe_allow_html=True)
    if not results:
        st.info("No strong matches for this search.")
        return
    for n, r in enumerate(results, 1):
        st.markdown(job_card_html(n, r), unsafe_allow_html=True)


def render_message(msg):
    with st.chat_message(msg["role"], avatar=AVATARS[msg["role"]]):
        st.markdown(msg["content"])
        if msg.get("results") is not None:
            render_results(msg["results"], msg["profile"])


# ---------- page ----------
init_state()

with st.sidebar:
    st.markdown("### ✨ Job Agent")
    st.caption("Describe the job you want in plain language.")
    st.metric("Jobs in database", f"{st.session_state.agent.store.count():,}")
    if st.button("New conversation", width="stretch"):
        del st.session_state.agent
        st.rerun()

# Landing screen with example prompts when the chat is empty
if not st.session_state.history:
    st.markdown(HERO, unsafe_allow_html=True)
    for col, example in zip(st.columns(len(EXAMPLES)), EXAMPLES):
        if col.button(example, width="stretch"):
            st.session_state.pending = example
            st.rerun()

for msg in st.session_state.history:
    render_message(msg)

prompt = st.chat_input("Describe the job you're looking for...")
if not prompt:
    prompt = st.session_state.pop("pending", None)   # an example button was clicked

if prompt:
    user_msg = {"role": "user", "content": prompt}
    st.session_state.history.append(user_msg)
    render_message(user_msg)

    agent = st.session_state.agent
    with st.chat_message("assistant", avatar=AVATARS["assistant"]):
        with st.spinner("Searching and ranking jobs..."):
            try:
                reply = agent.chat(prompt)
            except Exception as e:
                reply = f"Something went wrong: {type(e).__name__}: {e}"
                agent.last_results = None

    st.session_state.history.append({"role": "assistant", "content": reply,
                                     "results": agent.last_results,
                                     "profile": agent.last_profile})
    st.rerun()