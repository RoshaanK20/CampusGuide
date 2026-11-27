import base64
from html import escape
from pathlib import Path

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from campus_answers import answer_question


st.set_page_config(page_title="CampusGuide · Student help desk", page_icon="🎓", layout="wide")

ASSETS = Path(__file__).resolve().parent / "assets"
TOPICS = (
    ("admissions", "Admissions", "Applications & enrollment", "How can I apply for admission?"),
    ("fees", "Tuition & fees", "Costs & payments", "What is the semester fee?"),
    ("scholarships", "Scholarships", "Funding & financial aid", "Are scholarships available?"),
    ("contacts", "Campus contacts", "Offices & directories", "How can I contact the university?"),
    ("news", "Latest news", "University announcements", "What is the latest university news?"),
    ("summary", "Summarize", "Key points from a source", "Summarize"),
)

ICONS = {
    "book": '<path d="M3 5.8c3.3-.9 6.3-.3 9 1.4 2.7-1.7 5.7-2.3 9-1.4v13c-3.3-.9-6.3-.3-9 1.4-2.7-1.7-5.7-2.3-9-1.4zM12 7.2v13"/>',
    "news": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 8h5v4H7zM15 8h2M15 12h2M7 16h10"/>',
    "summary": '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8 8h8M8 12h8M8 16h5"/>',
    "admissions": '<path d="m2 9 10-5 10 5-10 5zM6 11v5c3.5 2.8 8.5 2.8 12 0v-5M22 9v6"/>',
    "fees": '<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M3 10h18M7 15h4"/>',
    "scholarships": '<circle cx="12" cy="8" r="5"/><path d="m8.7 12-2 8 5.3-2.6 5.3 2.6-2-8"/>',
    "contacts": '<rect x="5" y="3" width="15" height="18" rx="2.5"/><circle cx="12.5" cy="9" r="2"/><path d="M9 16c1-3.4 6-3.4 7 0M3 7h3M3 12h3M3 17h3"/>',
    "chat": '<path d="M20.5 11a7.8 7.8 0 0 1-8.5 8 10 10 0 0 1-3.7-.7L3 20l1.5-4.5A8 8 0 0 1 3.5 11a8.5 8.5 0 0 1 17 0Z"/><path d="M8 10h8M8 13h5"/>',
    "person": '<circle cx="12" cy="8.5" r="3.2"/><path d="M5 20a7 7 0 0 1 14 0"/>',
    "spark": '<path d="m12 2 2.1 6.4L20 11l-5.9 2.6L12 20l-2.1-6.4L4 11l5.9-2.6Z"/>',
    "reset": '<path d="M4 4v6h6M4.4 10A8 8 0 1 1 5.8 18"/>',
    "arrow": '<path d="M6 18 18 6M7 6h11v11"/>',
}


def icon(name, color):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">{ICONS[name]}</svg>'
    )


def data_url(content, mime):
    return f"data:{mime};base64,{base64.b64encode(content).decode('ascii')}"


@st.cache_data(show_spinner=False)
def stylesheet():
    css = (ASSETS / "campus.css").read_text(encoding="utf-8")
    css = css.replace("CAMPUS_PHOTO", data_url((ASSETS / "campus.webp").read_bytes(), "image/webp"))
    css = css.replace("CAMPUS_FONT", data_url((ASSETS / "dm-sans.ttf").read_bytes(), "font/ttf"))
    colors = {
        "admissions": "#267351", "fees": "#97681d", "scholarships": "#7060a1",
        "contacts": "#347e93", "news": "#925828", "summary": "#526594", "arrow": "#718077", "reset": "#4d6558",
        "book": "#ecf5d9", "person": "#4e6155", "chat": "#fcfff4", "spark": "#416f4c",
    }
    for name, color in colors.items():
        css = css.replace(f"ICON_{name}", data_url(icon(name, color).encode(), "image/svg+xml"))
    return f"<style>{css}</style>"


def ask(question):
    question = question.strip()
    if question:
        st.session_state.messages.append({"role": "user", "content": question})


def submit_question():
    ask(st.session_state.question)


st.session_state.setdefault("messages", [])
st.html(stylesheet())
st.html("""
<header class="masthead">
  <div class="brand"><span class="brand-mark" aria-hidden="true"></span>CampusGuide</div>
  <span class="workspace"><span class="profile-icon" aria-hidden="true"></span> Student workspace</span>
</header>
<section class="hero">
  <div class="hero-copy">
    <div class="eyebrow"><span></span> University help desk</div>
    <h1>How can we <em>help you today?</em></h1>
    <p>Your guide to admissions, tuition, scholarships, and campus contacts.</p>
  </div>
</section>
""")

with st.container(key="quick_topics"):
    st.html('<h2 class="section-title">Explore a topic</h2>')
    for column, (key, title, description, question) in zip(st.columns(len(TOPICS)), TOPICS):
        column.button(f"**{title}**  \n{description}", key=f"topic_{key}",
                      width="stretch", on_click=ask, args=(question,))

with st.container(key="conversation"):
    with st.container(key="chat_header", horizontal=True, vertical_alignment="center"):
        st.html('<div class="chat-title"><span class="chat-icon" aria-hidden="true"></span>'
                '<h2>Campus assistant</h2><span class="status">Online</span></div>',
                width="stretch")
        st.button("New chat", key="reset_chat", on_click=st.session_state.messages.clear,
                  disabled=not st.session_state.messages, help="Start an empty conversation")

    history = st.session_state.messages
    with st.container(key="transcript", height=270 if history else "content", autoscroll=True):
        if history:
            for message in history:
                is_user = message["role"] == "user"
                speaker = "You" if is_user else "CampusGuide"
                role = "student" if is_user else "assistant"
                links = "".join(
                    f'<li><a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">{escape(title)}</a></li>'
                    for title, url in message.get("sources", [])
                )
                sources = f"<ul>{links}</ul>" if links else ""
                checked = f'<small>Source checked {escape(message["checked"])}</small>' if message.get("checked") else ""
                st.html(f'<div class="message {role}"><strong>{speaker}</strong>'
                        f'<p>{escape(message["content"])}</p>{sources}{checked}</div>')
        else:
            st.html('<div class="welcome"><span class="welcome-icon" aria-hidden="true"></span>'
                    '<div><strong>Hi, welcome to CampusGuide!</strong>'
                    '<p>Ask about a university by name, or share its official website.</p></div></div>')

    st.chat_input("Ask a university question…", key="question", on_submit=submit_question,
                  max_chars=2000, submit_mode="disable")

st.html('<footer>CampusGuide <span>·</span> Confirm current policies and deadlines with your university.</footer>')

if history and history[-1]["role"] == "user":
    try:
        account = st.secrets.get("CLOUDFLARE_ACCOUNT_ID", "")
        token = st.secrets.get("CLOUDFLARE_API_TOKEN", "")
    except StreamlitSecretNotFoundError:
        account, token = "", ""
    with st.spinner("Looking up your question…"):
        reply = answer_question(history[-1]["content"], history[:-1], account, token)
    history.append({"role": "assistant", **reply})
    st.rerun()
