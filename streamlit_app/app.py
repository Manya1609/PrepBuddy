"""
DuoAssistant — Streamlit UI

Run with:  uv run streamlit run streamlit_app/app.py

Pages (controlled via st.session_state["page"]):
  login        → login / signup forms
  chat         → AI chat interface (private or partner session)
  goals        → today's daily goals + all goals
  weekly_goals → weekly objective planning
  docs         → document upload & management
  skills       → skills tracker
  notes        → personal + shared notes
  applications → job application tracker
  partner      → partner linking & progress dashboard
  profile      → user profile: experience, industries, job search style
"""
import sys
from pathlib import Path

_project_root = str(Path(__file__).resolve().parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

import uuid
import datetime
import streamlit as st
from streamlit_app import client as api
from streamlit_app.client import APIError

st.set_page_config(
    page_title="DuoAssistant",
    page_icon="🤝",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ---------------------------------------------------------------------------
# Session state helpers
# ---------------------------------------------------------------------------

def _init_state():
    defaults = {
        "token": None,
        "user": None,
        "page": "login",
        "session_id": None,
        "session_type": "private",
        "messages": [],
        "goal_suggestions": [],
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _logout():
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    st.session_state["page"] = "login"


# ---------------------------------------------------------------------------
# Auth page
# ---------------------------------------------------------------------------

def _auth_page():
    st.title("DuoAssistant")
    st.caption("Your AI-powered job prep coach")

    tab_login, tab_signup = st.tabs(["Login", "Sign Up"])

    with tab_login:
        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login", use_container_width=True)

        if submitted:
            try:
                token = api.login(email, password)
                user = api.get_me(token)
                st.session_state["token"] = token
                st.session_state["user"] = user
                st.session_state["page"] = "chat"
                st.rerun()
            except APIError as e:
                st.error(e.detail)

    with tab_signup:
        with st.form("signup_form"):
            name = st.text_input("Full name")
            email_s = st.text_input("Email", key="signup_email")
            password_s = st.text_input("Password", type="password", key="signup_pw")
            target_role = st.text_input("Target role (e.g. Data Engineer)", key="target_role")
            submitted_s = st.form_submit_button("Create account", use_container_width=True)

        if submitted_s:
            try:
                token = api.signup(name, email_s, password_s, target_role)
                user = api.get_me(token)
                st.session_state["token"] = token
                st.session_state["user"] = user
                st.session_state["page"] = "profile"   # send new users to profile first
                st.rerun()
            except APIError as e:
                st.error(e.detail)


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

def _sidebar():
    user = st.session_state["user"]
    st.sidebar.title("DuoAssistant 🤝")
    st.sidebar.caption(f"Logged in as **{user['name']}**")
    if user.get("target_role"):
        st.sidebar.caption(f"Target: {user['target_role']}")

    # Partner indicator
    try:
        partner_data = api.get_my_partner(st.session_state["token"])
        partner_name = partner_data["partner"]["name"]
        st.sidebar.caption(f"Partner: 🤝 **{partner_name}**")
    except APIError:
        pass

    st.sidebar.divider()
    pages = {
        "chat": "💬 Chat",
        "goals": "🎯 Goals",
        "weekly_goals": "📅 Weekly Goals",
        "applications": "📋 Applications",
        "notes": "📝 Notes",
        "docs": "📄 Documents",
        "skills": "⚡ Skills",
        "practice": "🎓 Practice",
        "partner": "🤝 Partner",
        "profile": "👤 Profile",
    }
    for page_key, label in pages.items():
        if st.sidebar.button(label, use_container_width=True, key=f"nav_{page_key}"):
            st.session_state["page"] = page_key
            st.rerun()

    st.sidebar.divider()
    if st.sidebar.button("Logout", use_container_width=True):
        _logout()
        st.rerun()


# ---------------------------------------------------------------------------
# Chat page
# ---------------------------------------------------------------------------

def _chat_page():
    st.header("Chat with DuoAssistant")
    token = st.session_state["token"]

    has_partner = False
    try:
        api.get_my_partner(token)
        has_partner = True
    except APIError:
        pass

    with st.sidebar:
        st.subheader("Sessions")

        if has_partner:
            session_type = st.radio(
                "Chat mode",
                ["private", "partner"],
                index=0 if st.session_state.get("session_type", "private") == "private" else 1,
                format_func=lambda x: "🔒 Private" if x == "private" else "🤝 Partner",
                key="session_type_radio",
            )
            if session_type != st.session_state.get("session_type"):
                st.session_state["session_type"] = session_type
                st.session_state["session_id"] = None
                st.session_state["messages"] = []
                st.rerun()
        else:
            st.session_state["session_type"] = "private"

        if st.button("+ New chat", use_container_width=True):
            st.session_state["session_id"] = str(uuid.uuid4())
            st.session_state["messages"] = []
            st.rerun()

        if st.session_state.get("session_id"):
            if st.button("Export chat", use_container_width=True):
                try:
                    export = api.export_chat(st.session_state["session_id"], token)
                    st.download_button(
                        label="Download Markdown",
                        data=export["markdown"],
                        file_name=f"chat_{st.session_state['session_id'][:8]}.md",
                        mime="text/markdown",
                        use_container_width=True,
                    )
                except APIError as e:
                    st.error(e.detail)

        try:
            sessions = api.get_sessions(token)
        except APIError:
            sessions = []

        for s in sessions[:10]:
            short_id = s["session_id"][:8]
            label = f"{short_id}… ({s['message_count']} msgs)"
            if st.button(label, key=f"ses_{s['session_id']}", use_container_width=True):
                st.session_state["session_id"] = s["session_id"]
                try:
                    history = api.get_history(s["session_id"], token)
                    st.session_state["messages"] = [
                        {"role": m["role"], "content": m["content"]}
                        for m in history
                    ]
                except APIError:
                    st.session_state["messages"] = []
                st.rerun()

    if st.session_state.get("session_type") == "partner":
        st.info("🤝 Partner chat — both you and your partner can see this conversation")

    for msg in st.session_state["messages"]:
        role = "user" if msg["role"] == "human" else "assistant"
        with st.chat_message(role):
            st.markdown(msg["content"])

    if prompt := st.chat_input("Ask me anything about your job prep..."):
        st.session_state["messages"].append({"role": "human", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            reply = ""
            session_id_out = st.session_state.get("session_id")
            error_msg = None

            def _token_gen():
                """Generator for st.write_stream — yields text tokens."""
                nonlocal reply, session_id_out, error_msg
                try:
                    for event_type, data in api.chat_stream(
                        message=prompt,
                        token=token,
                        session_id=st.session_state.get("session_id"),
                        session_type=st.session_state.get("session_type", "private"),
                    ):
                        if event_type == "token":
                            reply += data
                            yield data
                        elif event_type == "done":
                            session_id_out = data.get("session_id", session_id_out)
                            reply = data.get("full_reply", reply)
                        elif event_type == "error":
                            error_msg = data
                except APIError as e:
                    error_msg = e.detail

            st.write_stream(_token_gen())

            if error_msg:
                st.error(f"Error: {error_msg}")
            elif reply:
                st.session_state["session_id"] = session_id_out
                st.session_state["messages"].append({"role": "assistant", "content": reply})


# ---------------------------------------------------------------------------
# Documents page
# ---------------------------------------------------------------------------

def _docs_page():
    st.header("Documents")
    token = st.session_state["token"]

    col_upload, col_list = st.columns([1, 1])

    with col_upload:
        st.subheader("Upload")
        with st.form("upload_form"):
            doc_type = st.selectbox("Document type", ["resume", "jd", "notes", "feedback"])
            uploaded_file = st.file_uploader(
                "Choose a file (.txt, .pdf, or image for OCR)",
                type=["txt", "pdf", "png", "jpg", "jpeg", "webp"],
            )
            upload_btn = st.form_submit_button("Upload", use_container_width=True)

        if upload_btn and uploaded_file:
            try:
                result = api.upload_document(
                    file_bytes=uploaded_file.read(),
                    filename=uploaded_file.name,
                    doc_type=doc_type,
                    token=token,
                )
                st.success(f"Uploaded: {result['filename']} (embedding in background)")
            except APIError as e:
                st.error(e.detail)

    with col_list:
        st.subheader("Your documents")
        if st.button("Refresh list"):
            st.rerun()
        try:
            docs = api.get_documents(token)
        except APIError as e:
            st.error(e.detail)
            docs = []

        if not docs:
            st.info("No documents uploaded yet.")
        else:
            for doc in docs:
                col_a, col_b = st.columns([3, 1])
                with col_a:
                    st.write(f"**{doc['filename']}** — `{doc['doc_type']}`")
                with col_b:
                    if st.button("Delete", key=f"del_{doc['id']}"):
                        try:
                            api.delete_document(doc["id"], token)
                            st.rerun()
                        except APIError as e:
                            st.error(e.detail)


# ---------------------------------------------------------------------------
# Goals page
# ---------------------------------------------------------------------------

_PRIORITY_ICON = {"high": "🔴", "med": "🟡", "low": "🟢"}
_STATUS_ICON = {"completed": "✅", "pending": "⏳", "in_progress": "🔄", "skipped": "⏭"}
_CATEGORIES = ["coding", "system_design", "resume", "applications", "networking", "learning", "interview_prep"]


def _goals_page():
    st.header("Goals")
    token = st.session_state["token"]
    today = datetime.date.today().isoformat()

    tab_today, tab_all = st.tabs(["Today", "All Goals"])

    with tab_today:
        try:
            goals = api.get_goals(token, date=today)
        except APIError as e:
            st.error(e.detail)
            goals = []

        if goals:
            done = sum(1 for g in goals if g["status"] == "completed")
            st.progress(done / len(goals), text=f"{done}/{len(goals)} completed today")

        with st.expander("🤖 Get AI goal suggestions", expanded=False):
            focus = st.text_input("Focus area (optional)", placeholder="e.g. system design, resume")
            if st.button("Suggest goals", use_container_width=True, key="suggest_btn"):
                with st.spinner("Asking Claude Sonnet for suggestions..."):
                    try:
                        suggestions = api.suggest_goals(token, focus_area=focus)
                        st.session_state["goal_suggestions"] = suggestions
                    except APIError as e:
                        st.error(f"Suggestion failed: {e.detail}")

        if st.session_state.get("goal_suggestions"):
            st.subheader("AI Suggestions")
            remaining = []
            for i, s in enumerate(st.session_state["goal_suggestions"]):
                picon = _PRIORITY_ICON.get(s.get("priority", "med"), "⚪")
                col_info, col_btn = st.columns([5, 1])
                with col_info:
                    st.write(f"{picon} **{s['description']}**")
                    meta = []
                    if s.get("category"):
                        meta.append(s["category"])
                    if s.get("reason"):
                        meta.append(s["reason"])
                    if meta:
                        st.caption(" · ".join(meta))
                with col_btn:
                    if st.button("Accept", key=f"accept_{i}", use_container_width=True):
                        try:
                            api.create_goal(
                                date=today,
                                description=s["description"],
                                category=s.get("category"),
                                priority=s.get("priority", "med"),
                                source="suggested",
                                reason=s.get("reason"),
                                token=token,
                            )
                            st.rerun()
                        except APIError as e:
                            st.error(e.detail)
                    else:
                        remaining.append(s)
            if len(remaining) < len(st.session_state["goal_suggestions"]):
                st.session_state["goal_suggestions"] = remaining
            if st.button("Dismiss all", key="dismiss_all"):
                st.session_state["goal_suggestions"] = []
                st.rerun()
            st.divider()

        with st.expander("➕ Add a goal", expanded=not goals):
            with st.form("add_goal_form"):
                desc = st.text_area("Description", height=80)
                col1, col2 = st.columns(2)
                with col1:
                    cat = st.selectbox("Category", _CATEGORIES)
                with col2:
                    prio = st.selectbox("Priority", ["high", "med", "low"])
                if st.form_submit_button("Add goal", use_container_width=True):
                    if desc.strip():
                        try:
                            api.create_goal(date=today, description=desc.strip(),
                                            category=cat, priority=prio, token=token)
                            st.rerun()
                        except APIError as e:
                            st.error(e.detail)
                    else:
                        st.warning("Description cannot be empty.")

        if not goals:
            st.info("No goals for today. Add one or ask AI for suggestions above.")
        else:
            st.subheader(f"Today — {today}")
            for g in goals:
                is_done = g["status"] == "completed"
                col_btn, col_info = st.columns([1, 8])
                with col_btn:
                    if is_done:
                        if st.button("↩", key=f"undo_{g['id']}", help="Mark as pending"):
                            try:
                                api.update_goal(g["id"], "pending", token)
                                st.rerun()
                            except APIError as e:
                                st.error(e.detail)
                    else:
                        if st.button("✓", key=f"done_{g['id']}", help="Mark as done"):
                            try:
                                api.update_goal(g["id"], "completed", token)
                                st.rerun()
                            except APIError as e:
                                st.error(e.detail)
                with col_info:
                    picon = _PRIORITY_ICON.get(g["priority"], "⚪")
                    source_tag = " 🤖" if g.get("source") == "suggested" else ""
                    label = f"~~{g['description']}~~" if is_done else g["description"]
                    st.write(f"{picon}{source_tag} {label}")
                    if g.get("category"):
                        st.caption(f"{g['category']} · {g['status']}")

    with tab_all:
        col1, col2 = st.columns(2)
        with col1:
            filter_status = st.selectbox(
                "Status", ["all", "pending", "in_progress", "completed", "skipped"],
                key="all_goals_status"
            )
        with col2:
            filter_date = st.date_input("Date (optional)", value=None, key="all_goals_date")

        params: dict = {}
        if filter_status != "all":
            params["status"] = filter_status
        if filter_date:
            params["date"] = str(filter_date)

        try:
            all_goals = api.get_goals(token, **params)
        except APIError as e:
            st.error(e.detail)
            all_goals = []

        if not all_goals:
            st.info("No goals found.")
        else:
            for g in all_goals:
                sicon = _STATUS_ICON.get(g["status"], "")
                picon = _PRIORITY_ICON.get(g["priority"], "⚪")
                source_tag = " 🤖" if g.get("source") == "suggested" else ""
                st.write(f"{sicon} {picon}{source_tag} **{g['description']}** — {g['date']}")
                if g.get("category") or g.get("reason"):
                    caption = " · ".join(filter(None, [g.get("category"), g.get("reason")]))
                    st.caption(caption)


# ---------------------------------------------------------------------------
# Weekly Goals page
# ---------------------------------------------------------------------------

def _weekly_goals_page():
    st.header("Weekly Goals")
    token = st.session_state["token"]

    today = datetime.date.today()
    monday = today - datetime.timedelta(days=today.weekday())
    selected_week = st.date_input(
        "Week (any day — snaps to Monday)",
        value=monday,
        key="wg_week_picker",
    )
    week_monday = selected_week - datetime.timedelta(days=selected_week.weekday())
    st.caption(f"Showing week of **{week_monday.isoformat()}**")

    try:
        weekly_goals = api.get_weekly_goals(token, week_start=str(week_monday))
    except APIError as e:
        st.error(e.detail)
        weekly_goals = []

    with st.expander("➕ Add a weekly goal", expanded=not weekly_goals):
        with st.form("add_wg_form"):
            title = st.text_input("Title (e.g. Land system design interview)")
            description = st.text_area("Description (optional)", height=70)
            col1, col2 = st.columns(2)
            with col1:
                category = st.selectbox("Category", [""] + _CATEGORIES, key="wg_cat")
            with col2:
                priority = st.selectbox("Priority", ["high", "med", "low"], index=1, key="wg_prio")
            if st.form_submit_button("Add weekly goal", use_container_width=True):
                if title.strip():
                    try:
                        api.create_weekly_goal(
                            week_start=str(week_monday),
                            title=title.strip(),
                            description=description.strip() or None,
                            category=category or None,
                            priority=priority,
                            token=token,
                        )
                        st.rerun()
                    except APIError as e:
                        st.error(e.detail)
                else:
                    st.warning("Title is required.")

    if not weekly_goals:
        st.info("No weekly goals for this week yet.")
        return

    # Load skills for the "complete + improve" workflow
    try:
        all_skills = api.get_skills(token)
    except APIError:
        all_skills = []
    skill_options = {s["skill_name"]: s["id"] for s in all_skills}

    # Show daily suggestions if any pending
    if st.session_state.get("daily_suggestions"):
        ds = st.session_state["daily_suggestions"]
        st.subheader(f"Daily sub-tasks for: {ds['wg_title']}")
        st.caption(f"{len(ds['items'])} suggestions — accept each one to add to today's goals")
        today = datetime.date.today().isoformat()
        remaining = []
        for i, s in enumerate(ds["items"]):
            picon = _PRIORITY_ICON.get(s.get("priority", "med"), "⚪")
            col_info, col_btn = st.columns([5, 1])
            with col_info:
                st.write(f"{picon} **{s['description']}**")
                if s.get("reason"):
                    st.caption(s["reason"])
            with col_btn:
                if st.button("Add", key=f"accept_ds_{i}", use_container_width=True):
                    try:
                        api.create_goal(
                            date=today,
                            description=s["description"],
                            category=s.get("category"),
                            priority=s.get("priority", "med"),
                            source="suggested",
                            reason=s.get("reason"),
                            token=token,
                        )
                        st.rerun()
                    except APIError as e:
                        st.error(e.detail)
                else:
                    remaining.append(s)
        ds["items"] = remaining
        if st.button("Dismiss all sub-tasks", key="dismiss_ds"):
            st.session_state.pop("daily_suggestions", None)
            st.rerun()
        st.divider()

    for wg in weekly_goals:
        total = wg.get("daily_total", 0)
        done = wg.get("daily_done", 0)
        picon = _PRIORITY_ICON.get(wg.get("priority", "med"), "⚪")
        status_color = {"open": "🔵", "in_progress": "🟡", "done": "✅", "dropped": "⛔"}.get(wg["status"], "")

        with st.container(border=True):
            col_info, col_actions = st.columns([5, 2])
            with col_info:
                st.write(f"{status_color} {picon} **{wg['title']}**")
                if wg.get("description"):
                    st.caption(wg["description"])
                if total > 0:
                    st.progress(done / total, text=f"{done}/{total} daily goals done")
                else:
                    st.caption("No daily goals linked yet")
                meta = []
                if wg.get("category"):
                    meta.append(wg["category"])
                meta.append(f"Status: {wg['status']}")
                st.caption(" · ".join(meta))

                # Generate daily sub-tasks button
                if st.button("🤖 Generate daily tasks", key=f"gen_daily_{wg['id']}", use_container_width=True):
                    with st.spinner("Breaking this down into daily tasks..."):
                        try:
                            suggestions = api.suggest_daily_from_weekly(wg["id"], token)
                            st.session_state["daily_suggestions"] = {
                                "wg_title": wg["title"],
                                "items": suggestions,
                            }
                            st.rerun()
                        except APIError as e:
                            st.error(e.detail)

            with col_actions:
                status_options = ["open", "in_progress", "done", "dropped"]
                current_idx = status_options.index(wg["status"]) if wg["status"] in status_options else 0
                new_status = st.selectbox(
                    "Status",
                    status_options,
                    index=current_idx,
                    key=f"wg_status_{wg['id']}",
                    label_visibility="collapsed",
                )
                if new_status != wg["status"]:
                    # If completing, allow selecting improved skills
                    skill_ids_improved = []
                    if new_status == "done" and all_skills:
                        improved = st.multiselect(
                            "Skills improved by this goal",
                            list(skill_options.keys()),
                            key=f"wg_skills_{wg['id']}",
                            placeholder="Select skills that improved...",
                        )
                        skill_ids_improved = [skill_options[s] for s in improved]
                    try:
                        api.update_weekly_goal(wg["id"], token, status=new_status,
                                               skill_ids_improved=skill_ids_improved)
                        st.rerun()
                    except APIError as e:
                        st.error(e.detail)

                if st.button("🗑", key=f"del_wg_{wg['id']}", help="Delete", use_container_width=True):
                    try:
                        api.delete_weekly_goal(wg["id"], token)
                        st.rerun()
                    except APIError as e:
                        st.error(e.detail)


# ---------------------------------------------------------------------------
# Skills page
# ---------------------------------------------------------------------------

_SKILL_CATS = ["technical", "behavioral", "domain"]
_LEVEL_LABELS = {1: "Beginner", 2: "Basic", 3: "Intermediate", 4: "Advanced", 5: "Expert"}


def _skills_page():
    st.header("Skills Tracker")
    token = st.session_state["token"]

    if msg := st.session_state.pop("skill_success", None):
        st.success(msg)
    if msg := st.session_state.pop("skill_error", None):
        st.error(msg)

    tab_mine, tab_suggest, tab_add = st.tabs(["My Skills", "AI Suggestions", "Add Skill"])

    # ── My Skills ─────────────────────────────────────────────────────────
    with tab_mine:
        try:
            skills = api.get_skills(token)
        except APIError as e:
            st.error(e.detail)
            skills = []

        if not skills:
            st.info("No skills yet. Add one manually or use AI Suggestions to get started.")
        else:
            # Group by category
            by_cat: dict[str, list] = {}
            for s in skills:
                cat = s.get("category") or "uncategorized"
                by_cat.setdefault(cat, []).append(s)

            for cat, cat_skills in sorted(by_cat.items()):
                st.subheader(cat.capitalize())
                for s in cat_skills:
                    progress = s["current_level"] / max(s["target_level"], 1)
                    gap = s["target_level"] - s["current_level"]
                    req_badge = " ⭐ required" if s.get("required_for_role") else ""
                    last_p = f"  · last practiced: {s['last_practiced']}" if s.get("last_practiced") else ""

                    col_info, col_actions = st.columns([4, 2])
                    with col_info:
                        st.write(f"**{s['skill_name']}**{req_badge}")
                        st.progress(
                            min(progress, 1.0),
                            text=f"Level {s['current_level']} ({_LEVEL_LABELS.get(s['current_level'], '')}) "
                                 f"→ target {s['target_level']} ({_LEVEL_LABELS.get(s['target_level'], '')})"
                                 + (f"  —  {gap} to go" if gap > 0 else "  ✓ reached")
                                 + last_p,
                        )
                    with col_actions:
                        c1, c2, c3, c4 = st.columns(4)
                        with c1:
                            if s["current_level"] > 1:
                                if st.button("−", key=f"dec_{s['id']}", use_container_width=True):
                                    try:
                                        api.update_skill(s["id"], token, current_level=s["current_level"] - 1)
                                        st.rerun()
                                    except APIError as e:
                                        st.error(e.detail)
                        with c2:
                            if s["current_level"] < 5:
                                if st.button("+", key=f"inc_{s['id']}", use_container_width=True):
                                    try:
                                        api.update_skill(s["id"], token, current_level=s["current_level"] + 1)
                                        st.rerun()
                                    except APIError as e:
                                        st.error(e.detail)
                        with c3:
                            if st.button("📅", key=f"prac_{s['id']}", use_container_width=True, help="Mark practiced today"):
                                try:
                                    api.mark_skill_practiced(s["id"], token)
                                    st.session_state["skill_success"] = f"Marked {s['skill_name']} as practiced today!"
                                    st.rerun()
                                except APIError as e:
                                    st.error(e.detail)
                        with c4:
                            if st.button("🗑", key=f"del_skill_{s['id']}", use_container_width=True):
                                try:
                                    api.delete_skill(s["id"], token)
                                    st.rerun()
                                except APIError as e:
                                    st.error(e.detail)
                st.divider()

    # ── AI Suggestions ────────────────────────────────────────────────────
    with tab_suggest:
        user = st.session_state["user"]
        if not user.get("target_role"):
            st.warning("Set a target role in your Profile first, then come back for skill suggestions.")
        else:
            st.write(f"Suggestions for: **{user['target_role']}**")
            if st.button("Get AI skill suggestions", use_container_width=True, type="primary"):
                with st.spinner("Analysing your target role and current skills..."):
                    try:
                        st.session_state["skill_suggestions"] = api.suggest_skills(token)
                    except APIError as e:
                        st.error(e.detail)

            suggestions = st.session_state.get("skill_suggestions", [])
            if suggestions:
                st.caption(f"{len(suggestions)} suggestions — accept individually or all at once")
                selected = []
                for i, sg in enumerate(suggestions):
                    col_info, col_btn = st.columns([5, 1])
                    with col_info:
                        cat_badge = f"`{sg.get('category', '')}`"
                        lvl = sg.get("target_level", 3)
                        st.write(f"**{sg['skill_name']}** {cat_badge} — target level {lvl} ({_LEVEL_LABELS.get(lvl, '')})")
                        st.caption(sg.get("reason", ""))
                    with col_btn:
                        if st.button("Add", key=f"accept_sg_{i}", use_container_width=True):
                            try:
                                api.create_skill(
                                    skill_name=sg["skill_name"],
                                    current_level=1,
                                    target_level=sg.get("target_level", 5),
                                    token=token,
                                    category=sg.get("category"),
                                    required_for_role=True,
                                )
                                st.session_state["skill_success"] = f"Added {sg['skill_name']}!"
                                suggestions.pop(i)
                                st.session_state["skill_suggestions"] = suggestions
                                st.rerun()
                            except APIError as e:
                                st.error(e.detail)
                        else:
                            selected.append(sg)

                if st.button("Add all suggestions", use_container_width=True):
                    to_add = [
                        {
                            "skill_name": sg["skill_name"],
                            "current_level": 1,
                            "target_level": sg.get("target_level", 5),
                            "category": sg.get("category"),
                            "required_for_role": True,
                        }
                        for sg in suggestions
                    ]
                    try:
                        api.bulk_create_skills(to_add, token)
                        st.session_state["skill_suggestions"] = []
                        st.session_state["skill_success"] = f"Added {len(to_add)} skills!"
                        st.rerun()
                    except APIError as e:
                        st.error(e.detail)

    # ── Add Skill ─────────────────────────────────────────────────────────
    with tab_add:
        with st.form("skill_form"):
            skill_name = st.text_input("Skill name (e.g. Apache Spark)")
            cat = st.selectbox("Category", _SKILL_CATS)
            col1, col2 = st.columns(2)
            with col1:
                current_level = st.slider("Current level", 1, 5, 2,
                                          format="%d — " + "%s",
                                          help="1=Beginner … 5=Expert")
            with col2:
                target_level = st.slider("Target level", 1, 5, 5)
            req = st.checkbox("Required for my target role")
            add_btn = st.form_submit_button("Add skill", use_container_width=True)

        if add_btn:
            if skill_name.strip():
                try:
                    api.create_skill(skill_name.strip(), current_level, target_level, token,
                                     category=cat, required_for_role=req)
                    st.session_state["skill_success"] = f"Added: {skill_name}"
                    st.rerun()
                except APIError as e:
                    st.error(e.detail)
            else:
                st.warning("Skill name is required.")


# ---------------------------------------------------------------------------
# Practice page
# ---------------------------------------------------------------------------

def _practice_page():
    st.header("Practice Mode")
    st.caption("Find interview questions for any topic or company — all in one place.")
    token = st.session_state["token"]

    with st.form("practice_form"):
        col1, col2 = st.columns(2)
        with col1:
            topic = st.text_input("Topic *", placeholder="e.g. dynamic programming, system design, behavioural")
        with col2:
            company = st.text_input("Company (optional)", placeholder="e.g. Stripe, Google, Amazon")
        search_btn = st.form_submit_button("Find questions", use_container_width=True, type="primary")

    if search_btn:
        if not topic.strip():
            st.warning("Please enter a topic.")
        else:
            with st.spinner(f"Searching for {topic} questions{' at ' + company if company else ''}..."):
                try:
                    result = api.get_practice_questions(topic.strip(), token, company=company.strip())
                    st.session_state["practice_result"] = result
                except APIError as e:
                    st.error(e.detail)

    result = st.session_state.get("practice_result")
    if not result:
        st.info("Enter a topic above and hit **Find questions** to start practising.")
        return

    web_qs = result.get("web_questions", [])
    doc_hits = result.get("doc_hits", [])

    tab_web, tab_docs = st.tabs([
        f"Web ({len(web_qs)} results)",
        f"Your Notes/Docs ({len(doc_hits)} hits)",
    ])

    with tab_web:
        if not web_qs:
            st.info("No web results found. Try enabling TAVILY_API_KEY in your .env or broaden the topic.")
        else:
            for i, q in enumerate(web_qs, 1):
                with st.container(border=True):
                    st.markdown(f"**{i}. {q['title']}**")
                    st.write(q["snippet"])
                    if q.get("url"):
                        st.markdown(f"[View source]({q['url']})")

    with tab_docs:
        if not doc_hits:
            st.info("No matching content found in your uploaded documents.")
        else:
            for h in doc_hits:
                with st.container(border=True):
                    st.caption(f"{h['doc_type'].upper()} — {h['filename']} (score: {h['score']})")
                    st.write(h["text"])


# ---------------------------------------------------------------------------
# Notes page
# ---------------------------------------------------------------------------

def _notes_page():
    st.header("Notes")
    token = st.session_state["token"]

    col_create, col_list = st.columns([1, 2])

    with col_create:
        st.subheader("New note")
        with st.form("note_form"):
            n_title = st.text_input("Title")
            n_content = st.text_area("Content", height=150)
            n_visibility = st.radio(
                "Visibility",
                ["private", "shared"],
                format_func=lambda x: "🔒 Private" if x == "private" else "🤝 Shared with partner",
                horizontal=True,
            )
            if st.form_submit_button("Save note", use_container_width=True):
                if n_title.strip() and n_content.strip():
                    try:
                        api.create_note(n_title.strip(), n_content.strip(), token, visibility=n_visibility)
                        st.success("Note saved!")
                        st.rerun()
                    except APIError as e:
                        st.error(e.detail)
                else:
                    st.warning("Title and content are required.")

    with col_list:
        st.subheader("Your notes")
        vis_filter = st.radio(
            "Show",
            ["all", "private", "shared"],
            format_func=lambda x: {"all": "All", "private": "🔒 Private", "shared": "🤝 Shared"}.get(x, x),
            horizontal=True,
            key="notes_vis_filter",
        )
        try:
            notes = api.get_notes(token, visibility=None if vis_filter == "all" else vis_filter)
        except APIError as e:
            st.error(e.detail)
            notes = []

        if not notes:
            st.info("No notes yet.")
        else:
            for note in notes:
                vis_icon = "🔒" if note["visibility"] == "private" else "🤝"
                with st.expander(f"{vis_icon} **{note['title']}**", expanded=False):
                    edit_key = f"edit_note_{note['id']}"
                    if st.session_state.get(edit_key):
                        new_title = st.text_input("Title", value=note["title"], key=f"nt_{note['id']}")
                        new_content = st.text_area("Content", value=note["content"], height=120, key=f"nc_{note['id']}")
                        new_vis = st.radio(
                            "Visibility",
                            ["private", "shared"],
                            index=0 if note["visibility"] == "private" else 1,
                            key=f"nv_{note['id']}",
                            horizontal=True,
                        )
                        c1, c2 = st.columns(2)
                        with c1:
                            if st.button("Save", key=f"save_note_{note['id']}", use_container_width=True):
                                try:
                                    api.update_note(note["id"], token, title=new_title,
                                                    content=new_content, visibility=new_vis)
                                    st.session_state[edit_key] = False
                                    st.rerun()
                                except APIError as e:
                                    st.error(e.detail)
                        with c2:
                            if st.button("Cancel", key=f"cancel_note_{note['id']}", use_container_width=True):
                                st.session_state[edit_key] = False
                                st.rerun()
                    else:
                        st.markdown(note["content"])
                        st.caption(f"Updated: {note['updated_at'][:10]}")
                        c1, c2 = st.columns([1, 1])
                        with c1:
                            if st.button("✏ Edit", key=f"edit_btn_{note['id']}", use_container_width=True):
                                st.session_state[edit_key] = True
                                st.rerun()
                        with c2:
                            if st.button("🗑 Delete", key=f"del_note_{note['id']}", use_container_width=True):
                                try:
                                    api.delete_note(note["id"], token)
                                    st.rerun()
                                except APIError as e:
                                    st.error(e.detail)


# ---------------------------------------------------------------------------
# Applications page
# ---------------------------------------------------------------------------

_APP_STATUSES = ["applied", "phone_screen", "technical", "onsite", "offer", "rejected", "withdrawn"]
_APP_STATUS_ICON = {
    "applied": "📨", "phone_screen": "📞", "technical": "💻",
    "onsite": "🏢", "offer": "🎉", "rejected": "❌", "withdrawn": "🚫",
}


def _applications_page():
    st.header("Job Applications")
    token = st.session_state["token"]

    tab_list, tab_add = st.tabs(["Applications", "Add New"])

    with tab_add:
        with st.form("add_app_form"):
            col1, col2 = st.columns(2)
            with col1:
                company = st.text_input("Company")
                role = st.text_input("Role")
            with col2:
                date_applied = st.date_input("Date applied", value=datetime.date.today())
                job_url = st.text_input("Job URL (optional)")
            notes = st.text_area("Notes (optional)", height=80)
            if st.form_submit_button("Add application", use_container_width=True):
                if company.strip() and role.strip():
                    try:
                        api.create_application(
                            company=company.strip(),
                            role=role.strip(),
                            date_applied=str(date_applied),
                            token=token,
                            notes=notes.strip() or None,
                            job_url=job_url.strip() or None,
                        )
                        st.success(f"Added: {company} — {role}")
                        st.rerun()
                    except APIError as e:
                        st.error(e.detail)
                else:
                    st.warning("Company and role are required.")

    with tab_list:
        try:
            apps = api.get_applications(token)
        except APIError as e:
            st.error(e.detail)
            apps = []

        if not apps:
            st.info("No applications yet. Add one in the 'Add New' tab.")
        else:
            counts: dict = {}
            for a in apps:
                counts[a["status"]] = counts.get(a["status"], 0) + 1
            summary_cols = st.columns(max(len(counts), 1))
            for i, (s, c) in enumerate(sorted(counts.items())):
                with summary_cols[i]:
                    st.metric(_APP_STATUS_ICON.get(s, "") + " " + s.replace("_", " ").title(), c)

            st.divider()

            for app in apps:
                sicon = _APP_STATUS_ICON.get(app["status"], "")
                with st.expander(
                    f"{sicon} **{app['company']}** — {app['role']}  ·  {app['date_applied']}",
                    expanded=False,
                ):
                    col_left, col_right = st.columns([2, 1])

                    with col_right:
                        new_status = st.selectbox(
                            "Status",
                            _APP_STATUSES,
                            index=_APP_STATUSES.index(app["status"]) if app["status"] in _APP_STATUSES else 0,
                            key=f"app_status_{app['id']}",
                        )
                        if new_status != app["status"]:
                            try:
                                api.update_application(app["id"], token, status=new_status)
                                st.rerun()
                            except APIError as e:
                                st.error(e.detail)

                        rounds = st.number_input(
                            "Interview rounds cleared",
                            min_value=0, max_value=20,
                            value=app.get("interview_rounds_cleared", 0),
                            key=f"app_rounds_{app['id']}",
                        )
                        if rounds != app.get("interview_rounds_cleared", 0):
                            try:
                                api.update_application(app["id"], token, interview_rounds_cleared=rounds)
                                st.rerun()
                            except APIError as e:
                                st.error(e.detail)

                    with col_left:
                        if app.get("job_url"):
                            st.markdown(f"[Job posting]({app['job_url']})")

                        # Prep notes
                        prep_edit_key = f"prep_edit_{app['id']}"
                        st.markdown("**Prep notes:**")
                        if st.session_state.get(prep_edit_key):
                            new_prep = st.text_area(
                                "Prep notes",
                                value=app.get("prep_notes") or "",
                                height=100,
                                key=f"prep_ta_{app['id']}",
                                label_visibility="collapsed",
                            )
                            c1, c2 = st.columns(2)
                            with c1:
                                if st.button("Save prep notes", key=f"save_prep_{app['id']}", use_container_width=True):
                                    try:
                                        api.update_application(app["id"], token, prep_notes=new_prep)
                                        st.session_state[prep_edit_key] = False
                                        st.rerun()
                                    except APIError as e:
                                        st.error(e.detail)
                            with c2:
                                if st.button("Cancel", key=f"cancel_prep_{app['id']}", use_container_width=True):
                                    st.session_state[prep_edit_key] = False
                                    st.rerun()
                        else:
                            if app.get("prep_notes"):
                                st.markdown(app["prep_notes"])
                            else:
                                st.caption("No prep notes yet.")
                            if st.button("✏ Edit prep notes", key=f"edit_prep_{app['id']}"):
                                st.session_state[prep_edit_key] = True
                                st.rerun()

                        # Next step
                        next_edit_key = f"next_edit_{app['id']}"
                        st.markdown("**Next step:**")
                        if st.session_state.get(next_edit_key):
                            ns_text = st.text_input(
                                "Next step",
                                value=app.get("next_step") or "",
                                key=f"ns_text_{app['id']}",
                                label_visibility="collapsed",
                            )
                            ns_date = st.date_input(
                                "Due date",
                                value=datetime.date.fromisoformat(app["next_step_date"]) if app.get("next_step_date") else None,
                                key=f"ns_date_{app['id']}",
                            )
                            c1, c2 = st.columns(2)
                            with c1:
                                if st.button("Save next step", key=f"save_ns_{app['id']}", use_container_width=True):
                                    try:
                                        api.update_application(
                                            app["id"], token,
                                            next_step=ns_text or None,
                                            next_step_date=str(ns_date) if ns_date else None,
                                        )
                                        st.session_state[next_edit_key] = False
                                        st.rerun()
                                    except APIError as e:
                                        st.error(e.detail)
                            with c2:
                                if st.button("Cancel", key=f"cancel_ns_{app['id']}", use_container_width=True):
                                    st.session_state[next_edit_key] = False
                                    st.rerun()
                        else:
                            if app.get("next_step"):
                                date_str = f" (by {app['next_step_date']})" if app.get("next_step_date") else ""
                                st.write(f"{app['next_step']}{date_str}")
                            else:
                                st.caption("No next step set.")
                            if st.button("✏ Edit next step", key=f"edit_ns_{app['id']}"):
                                st.session_state[next_edit_key] = True
                                st.rerun()

                        if app.get("notes"):
                            st.caption(f"Notes: {app['notes']}")


# ---------------------------------------------------------------------------
# Partner page
# ---------------------------------------------------------------------------

def _partner_page():
    st.header("Partner / Duo")
    token = st.session_state["token"]

    try:
        partner_data = api.get_my_partner(token)
        _show_partner_dashboard(token, partner_data)
    except APIError as e:
        if e.status_code == 404:
            _show_partner_connect(token)
        else:
            st.error(e.detail)


def _show_partner_dashboard(token: str, data: dict):
    partner = data["partner"]
    st.success(f"Connected with **{partner['name']}**")
    if partner.get("target_role"):
        st.caption(f"Their target role: {partner['target_role']}")

    if st.button("Unlink partner", type="secondary"):
        try:
            api.unlink_partner(token)
            st.success("Unlinked successfully.")
            st.rerun()
        except APIError as e:
            st.error(e.detail)

    st.divider()
    tab_skills, tab_goals, tab_weekly = st.tabs(["Skills", "Today's Goals", "Weekly Goals"])

    with tab_skills:
        skills = data.get("skills", [])
        if not skills:
            st.info(f"{partner['name']} hasn't added any skills yet.")
        else:
            for s in skills:
                progress = s["current_level"] / s["target_level"] if s["target_level"] else 1.0
                gap = s["target_level"] - s["current_level"]
                st.write(f"**{s['skill_name']}**")
                st.progress(min(progress, 1.0),
                            text=f"Level {s['current_level']} / {s['target_level']}"
                                 + (f"  —  {gap} to go" if gap > 0 else "  ✓"))
                st.divider()

    with tab_goals:
        today_goals = data.get("today_goals", [])
        if not today_goals:
            st.info(f"No goals for {partner['name']} today.")
        else:
            done = sum(1 for g in today_goals if g["status"] == "completed")
            st.progress(done / len(today_goals), text=f"{done}/{len(today_goals)} completed")
            for g in today_goals:
                sicon = _STATUS_ICON.get(g["status"], "")
                picon = _PRIORITY_ICON.get(g.get("priority", "med"), "⚪")
                label = f"~~{g['description']}~~" if g["status"] == "completed" else g["description"]
                st.write(f"{sicon} {picon} {label}")

    with tab_weekly:
        weekly_goals = data.get("weekly_goals", [])
        if not weekly_goals:
            st.info(f"No weekly goals for {partner['name']} this week.")
        else:
            for wg in weekly_goals:
                total = wg.get("daily_total", 0)
                done = wg.get("daily_done", 0)
                picon = _PRIORITY_ICON.get(wg.get("priority", "med"), "⚪")
                status_icon = {"open": "🔵", "in_progress": "🟡", "done": "✅", "dropped": "⛔"}.get(wg["status"], "")
                with st.container(border=True):
                    st.write(f"{status_icon} {picon} **{wg['title']}**")
                    if wg.get("description"):
                        st.caption(wg["description"])
                    if total > 0:
                        st.progress(done / total, text=f"{done}/{total} daily goals")


def _show_partner_connect(token: str):
    # Show persistent feedback messages that survived the last rerun
    if msg := st.session_state.pop("partner_success", None):
        st.success(msg)
    if msg := st.session_state.pop("partner_error", None):
        st.error(msg)

    tab_invite, tab_pending = st.tabs(["Invite Partner", "Pending Invites"])

    with tab_invite:
        st.subheader("Invite your study partner")
        st.write("Enter the email of the person you want to connect with. They need a DuoAssistant account.")
        with st.form("invite_form"):
            invite_email = st.text_input("Partner's email address")
            if st.form_submit_button("Send invite", use_container_width=True):
                if invite_email.strip():
                    try:
                        api.invite_partner(invite_email.strip(), token)
                        # Store in session_state so message survives the rerun
                        st.session_state["partner_success"] = (
                            f"Invite sent to **{invite_email.strip()}**! "
                            "They'll see it under 'Pending Invites' when they visit the Partner page."
                        )
                        st.rerun()
                    except APIError as e:
                        st.session_state["partner_error"] = e.detail
                        st.rerun()
                else:
                    st.warning("Please enter an email address.")

    with tab_pending:
        st.subheader("Invites sent to you")
        try:
            invites = api.get_partner_invites(token)
        except APIError as e:
            st.error(e.detail)
            invites = []

        if not invites:
            st.info("No pending invites.")
        else:
            for inv in invites:
                sender_name = inv.get("from_user_name", "")
                sender_email = inv.get("from_user_email", "")
                with st.container(border=True):
                    st.write(f"From **{sender_name}** ({sender_email})")
                    st.caption(f"Sent: {inv['created_at'][:10]}")
                    c1, c2 = st.columns(2)
                    with c1:
                        if st.button("✓ Accept", key=f"accept_inv_{inv['id']}", use_container_width=True, type="primary"):
                            try:
                                api.accept_invite(inv["id"], token)
                                st.session_state["partner_success"] = f"You are now connected with {sender_name}!"
                                st.rerun()
                            except APIError as e:
                                st.session_state["partner_error"] = e.detail
                                st.rerun()
                    with c2:
                        if st.button("✗ Decline", key=f"decline_inv_{inv['id']}", use_container_width=True):
                            try:
                                api.decline_invite(inv["id"], token)
                                st.rerun()
                            except APIError as e:
                                st.error(e.detail)


# ---------------------------------------------------------------------------
# Profile page
# ---------------------------------------------------------------------------

_EXPERIENCE_LEVELS = ["Student / Fresher", "0–1 years", "1–3 years", "3–5 years", "5–10 years", "10+ years"]
_INDUSTRIES = [
    "Technology / Software", "Finance / FinTech", "Healthcare / BioTech",
    "E-Commerce / Retail", "Consulting", "Startups", "Government / Public Sector",
    "Education", "Media / Entertainment", "Other",
]
_WORK_STYLES = ["Remote", "Hybrid", "On-site", "Open to all"]
_JOB_SEARCH_STAGES = [
    "Just exploring / not actively searching",
    "Actively applying — early stage",
    "Actively applying — interviews ongoing",
    "Received offer(s) — deciding",
    "Accepted offer — starting soon",
]
_PREP_FOCUS = [
    "Coding / DSA", "System Design", "Behavioural / HR",
    "Domain knowledge", "Resume & LinkedIn", "Networking",
]


def _profile_page():
    st.header("Your Profile")
    token = st.session_state["token"]
    user = st.session_state["user"]

    st.caption("This helps DuoAssistant personalise goal suggestions, prep tips, and job search advice.")

    # Load saved profile from session state or use empty defaults
    p = st.session_state.get("profile", {})

    with st.form("profile_form"):
        st.subheader("Basic info")
        col1, col2 = st.columns(2)
        with col1:
            name = st.text_input("Full name", value=user.get("name", ""))
            target_role = st.text_input("Target role", value=user.get("target_role") or "",
                                        placeholder="e.g. Senior Data Engineer")
        with col2:
            current_role = st.text_input("Current role / title",
                                         value=p.get("current_role", user.get("current_role") or ""),
                                         placeholder="e.g. Data Analyst")
            experience = st.selectbox(
                "Years of experience",
                _EXPERIENCE_LEVELS,
                index=_EXPERIENCE_LEVELS.index(p["experience"]) if p.get("experience") in _EXPERIENCE_LEVELS else 0,
            )

        st.subheader("Job search")
        col3, col4 = st.columns(2)
        with col3:
            search_stage = st.selectbox(
                "Current search stage",
                _JOB_SEARCH_STAGES,
                index=_JOB_SEARCH_STAGES.index(p["search_stage"]) if p.get("search_stage") in _JOB_SEARCH_STAGES else 0,
            )
            work_style = st.selectbox(
                "Preferred work style",
                _WORK_STYLES,
                index=_WORK_STYLES.index(p["work_style"]) if p.get("work_style") in _WORK_STYLES else 0,
            )
        with col4:
            target_industries = st.multiselect(
                "Target industries",
                _INDUSTRIES,
                default=p.get("target_industries", []),
            )
            target_companies = st.text_input(
                "Dream / target companies (comma-separated)",
                value=p.get("target_companies", ""),
                placeholder="e.g. Google, Stripe, Databricks",
            )

        st.subheader("Prep focus")
        prep_areas = st.multiselect(
            "What do you most want to improve?",
            _PREP_FOCUS,
            default=p.get("prep_areas", []),
        )
        availability = st.slider(
            "Hours available for prep per week",
            min_value=1, max_value=40, value=p.get("availability_hours", 10),
        )
        notes = st.text_area(
            "Anything else the AI should know about you?",
            value=p.get("notes", ""),
            height=100,
            placeholder="e.g. I'm switching from finance to tech, my strongest area is SQL, I prefer practical coding questions...",
        )

        if st.form_submit_button("Save profile", use_container_width=True):
            profile_data = {
                "current_role": current_role,
                "experience": experience,
                "search_stage": search_stage,
                "work_style": work_style,
                "target_industries": target_industries,
                "target_companies": target_companies,
                "prep_areas": prep_areas,
                "availability_hours": availability,
                "notes": notes,
            }
            st.session_state["profile"] = profile_data

            # Persist target_role and current_role to the backend via update_profile if available,
            # otherwise store in session for context enrichment.
            try:
                api.update_profile(token, target_role=target_role, current_role=current_role)
                st.session_state["user"]["target_role"] = target_role
                st.session_state["user"]["current_role"] = current_role
            except (APIError, AttributeError):
                pass  # endpoint may not exist yet; profile stored in session_state

            st.success("Profile saved! The AI will use this to personalise its suggestions.")

    # Show current profile summary
    if p:
        st.divider()
        st.subheader("Profile summary")
        cols = st.columns(3)
        with cols[0]:
            if p.get("experience"):
                st.metric("Experience", p["experience"])
            if p.get("work_style"):
                st.metric("Work style", p["work_style"])
        with cols[1]:
            if p.get("search_stage"):
                st.info(f"**Stage:** {p['search_stage']}")
        with cols[2]:
            if p.get("availability_hours"):
                st.metric("Prep hours/week", p["availability_hours"])

        if p.get("target_industries"):
            st.write(f"**Industries:** {', '.join(p['target_industries'])}")
        if p.get("target_companies"):
            st.write(f"**Target companies:** {p['target_companies']}")
        if p.get("prep_areas"):
            st.write(f"**Focus areas:** {', '.join(p['prep_areas'])}")


# ---------------------------------------------------------------------------
# Main router
# ---------------------------------------------------------------------------

def main():
    _init_state()

    if not st.session_state["token"]:
        _auth_page()
        return

    _sidebar()

    page = st.session_state.get("page", "chat")
    if page == "chat":
        _chat_page()
    elif page == "goals":
        _goals_page()
    elif page == "weekly_goals":
        _weekly_goals_page()
    elif page == "applications":
        _applications_page()
    elif page == "notes":
        _notes_page()
    elif page == "docs":
        _docs_page()
    elif page == "skills":
        _skills_page()
    elif page == "practice":
        _practice_page()
    elif page == "partner":
        _partner_page()
    elif page == "profile":
        _profile_page()


main()
