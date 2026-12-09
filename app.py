"""Support Desk's Streamlit interface.

All operational reads and writes go through the FastAPI service. The interface
does not import the database or the model: this keeps permissions and business
rules in one place. Start the API before opening this application.
"""
from __future__ import annotations

import html
import os
import uuid
from datetime import datetime, timezone
from typing import Any

import pandas as pd
import plotly.express as px
import requests
import streamlit as st


API_URL = os.environ.get("SUPPORTDESK_API_URL", "http://127.0.0.1:8000").rstrip("/")
st.set_page_config(page_title="Support Desk · Portfolio", page_icon="◈", layout="wide")

CSS = """
<style>
:root { --navy:#122b45; --teal:#087f80; --ink:#193249; --muted:#52677c; }
.stApp { background:#f5f7fa; color:var(--ink); }
[data-testid="stHeader"] { background:rgba(245,247,250,.94); }
[data-testid="stMainBlockContainer"] { max-width:1440px; padding-top:4.5rem; padding-bottom:3rem; }
[data-testid="stCaptionContainer"] { color:#52677c; opacity:1; }
[data-testid="stSidebar"] { background:#122b45; border-right:0; }
[data-testid="stSidebar"] * { color:#e5edf5; }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] { color:#a5b6c6; }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] * { color:#a5b6c6; }
[data-testid="stSidebar"] .stButton button { background:#203d57; border:1px solid #38536a; }
[data-testid="stSidebar"] .stRadio label { padding:.35rem .25rem; }
[data-testid="stVerticalBlockBorderWrapper"]>div { border-color:#e1e7ee!important; border-radius:12px!important; }
[data-testid="stMetric"] { background:#fff; border:1px solid #e2e8ef; border-radius:12px; padding:1.1rem 1.15rem; }
[data-testid="stMetricLabel"] { color:#52677c; font-size:.83rem; }
[data-testid="stMetricValue"] { color:#17354e; font-size:1.9rem; font-weight:650; }
.stButton button, .stFormSubmitButton button { border-radius:7px; font-weight:600; }
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] { background:#087f80; border-color:#087f80; color:#fff; }
.stTextInput input, .stTextArea textarea { background:white; }
.eyebrow { font-size:.7rem; font-weight:750; letter-spacing:.14em; color:#52677c; text-transform:uppercase; margin:0 0 .45rem; }
.page-title { color:#142e47; font-size:2rem; line-height:1.22; letter-spacing:-.045em; font-weight:730; margin:0 0 .5rem; }
.page-subtitle { color:#52677c; font-size:.94rem; max-width:800px; line-height:1.6; margin-bottom:1.2rem; }
.brand { display:flex; align-items:center; gap:10px; font-size:1.25rem; font-weight:730; margin:.15rem 0 1.4rem; letter-spacing:-.03em; }
.brand-symbol { display:inline-grid; place-items:center; width:34px; height:34px; background:#1c7f85; border-radius:10px; color:white; font-size:1.5rem; }
.demo-tag { display:inline-block; padding:4px 9px; border-radius:5px; color:#4c667d; background:#eaf0f5; font-size:.66rem; font-weight:700; letter-spacing:.06em; text-transform:uppercase; }
.sidebar-role { border-top:1px solid #30485e; margin-top:1.3rem; padding-top:1.2rem; }
.identity-name { font-size:.95rem; font-weight:650; color:#eef4f9; }
.identity-role { font-size:.76rem; color:#a4b9cb; margin-top:3px; }
.ticket-id { color:#5d6f82; font-size:.73rem; font-weight:650; letter-spacing:.035em; }
.ticket-title { color:#1b344c; font-size:1.01rem; font-weight:650; margin:.3rem 0 .42rem; line-height:1.4; }
.ticket-meta { color:#52677c; font-size:.77rem; line-height:1.7; }
.badge { display:inline-block; padding:3px 8px; border-radius:5px; font-size:.7rem; font-weight:650; margin:0 5px 5px 0; background:#edf2f6; color:#52677c; }
.badge-teal { background:#e2f4ef; color:#126552; }
.badge-blue { background:#e6effc; color:#345f97; }
.badge-amber { background:#fff2d9; color:#80530d; }
.badge-red { background:#fce9e7; color:#aa4439; }
.badge-grey { background:#edf1f5; color:#52677c; }
.section-heading { font-size:.95rem; font-weight:680; color:#203c54; margin:0 0 .75rem; }
.hint-card { border-left:3px solid #198d8b; border-radius:0 7px 7px 0; background:#eaf5f4; padding:.85rem 1rem; color:#3b646a; font-size:.84rem; line-height:1.6; margin:0 0 1.1rem; }
.timeline { border-left:2px solid #dde6ed; padding:0 0 1.3rem 1rem; margin-left:.35rem; }
.timeline-title { font-size:.85rem; font-weight:650; color:#27435a; }
.timeline-time { font-size:.7rem; color:#5d6f82; margin:.25rem 0; }
.timeline-body { color:#52677c; font-size:.78rem; line-height:1.6; }
.login-title { color:#153047; font-size:2.8rem; font-weight:760; letter-spacing:-.05em; line-height:1.16; margin:1rem 0; }
.login-lead { font-size:1rem; line-height:1.8; color:#52677c; max-width:420px; }
.login-feature { margin:1.25rem 0; color:#506d81; font-size:.9rem; }
.login-feature b { color:#1e4058; }
.empty-state { padding:3.2rem 1.5rem; text-align:center; background:#fff; border:1px dashed #cfdae4; border-radius:12px; }
.empty-state strong { color:#2c475c; font-size:1.1rem; }
.empty-state p { color:#52677c; font-size:.9rem; }
.mini-label { color:#5d6f82; font-size:.7rem; text-transform:uppercase; letter-spacing:.06em; margin-bottom:.4rem; }
div[data-testid="stDataFrame"] { border-radius:9px; overflow:hidden; }
hr { border-color:#e4eaf0!important; }
@media(max-width:700px) {
  [data-testid="stMainBlockContainer"] { padding:4.25rem 1rem 3rem; }
  .page-title { font-size:1.65rem; }
  .login-title { font-size:2rem; }
}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def api(method: str, path: str, **kwargs: Any) -> Any:
    """Make an authenticated API call; convert failures into useful UI messages."""
    headers = dict(kwargs.pop("headers", {}))
    if st.session_state.get("token"):
        headers["Authorization"] = f"Bearer {st.session_state['token']}"
    try:
        response = requests.request(method, API_URL + path, headers=headers, timeout=(4, 45), **kwargs)
    except requests.ConnectionError as exc:
        raise ApiError(0, "The service is not available. Start the Support Desk API, then try again.") from exc
    except requests.Timeout as exc:
        raise ApiError(0, "The service is taking longer than expected. Try again; your request may already have been saved.") from exc
    except requests.RequestException as exc:
        raise ApiError(0, "The service response was interrupted. Your request may already have been saved.") from exc
    if response.status_code >= 400:
        try:
            detail = response.json().get("detail", "")
            if isinstance(detail, list):
                detail = "; ".join(f"{item.get('loc', ['field'])[-1]}: {item.get('msg', 'invalid value')}" for item in detail)
            elif isinstance(detail, dict):
                detail = detail.get("message") or str(detail)
        except (ValueError, AttributeError):
            detail = ""
        raise ApiError(response.status_code, str(detail) or f"The request could not be completed ({response.status_code}).")
    if response.status_code == 204 or not response.content:
        return {}
    try:
        return response.json()
    except ValueError as exc:
        raise ApiError(502, "The service returned an unreadable response. Your request may already have been saved.") from exc


def handle_error(exc: ApiError) -> None:
    if exc.status == 401 and st.session_state.get("token"):
        logout_local()
        st.session_state["flash"] = "Your session has expired. Please sign in again."
        st.session_state["flash_kind"] = "info"
        st.rerun()
    if exc.status == 409:
        if any(word in exc.message.lower() for word in ("request_id", "idempot", "submission")):
            st.warning("This submission identifier is already associated with a different request. Check the work queue for your saved ticket before submitting again.")
        else:
            st.warning("This ticket changed while you were editing it. Reload the ticket, review the latest information, and try again.")
    elif exc.status == 403:
        st.warning("Your account does not have access to this action or ticket.")
    else:
        st.error(exc.message)


def esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""))


def pretty_date(value: Any, *, short: bool = False) -> str:
    if not value:
        return "—"
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return dt.strftime("%d %b") if short else dt.strftime("%d %b %Y · %H:%M UTC")
    except ValueError:
        return str(value)


def age_text(value: Any) -> str:
    if not value:
        return ""
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        seconds = max(0, int((datetime.now(timezone.utc) - dt).total_seconds()))
        if seconds < 60:
            return "just now"
        if seconds < 3600:
            return f"{seconds // 60}m ago"
        if seconds < 86400:
            return f"{seconds // 3600}h ago"
        return f"{seconds // 86400}d ago"
    except ValueError:
        return str(value)


def badge(text: Any, kind: str = "grey") -> str:
    return f'<span class="badge badge-{esc(kind)}">{esc(text)}</span>'


def status_badge(status: str) -> str:
    colors = {"New": "blue", "Triaged": "blue", "In Progress": "teal", "Waiting for Requester": "amber", "Resolved": "teal", "Closed": "grey"}
    return badge(status, colors.get(status, "grey"))


def heading(title: str, subtitle: str, eyebrow: str = "WORKSPACE") -> None:
    st.markdown(f'<div class="eyebrow">{esc(eyebrow)}</div><div class="page-title">{esc(title)}</div><div class="page-subtitle">{esc(subtitle)}</div>', unsafe_allow_html=True)


def logout_local() -> None:
    for key in list(st.session_state):
        del st.session_state[key]


def navigate() -> None:
    st.session_state.pop("selected_ticket", None)


def back_to_queue() -> None:
    st.session_state.pop("selected_ticket", None)
    st.session_state["navigation"] = "Work queue"


def open_ticket(ticket_id: int) -> None:
    st.session_state["selected_ticket"] = ticket_id
    # Ticket details belong to the queue. Apply the navigation value on the
    # next run, before constructing its widget, so Submit ticket remains an
    # actionable destination immediately after a successful submission.
    st.session_state["focus_ticket_queue"] = True
    st.session_state.pop(f"snapshot_{ticket_id}", None)
    st.rerun()


def login() -> None:
    st.markdown('<div class="brand" style="color:#193b54"><span class="brand-symbol">◈</span> Support Desk <span class="demo-tag">Portfolio demo</span></div>', unsafe_allow_html=True)
    st.write("")
    left, gap, right = st.columns([1.1, .2, 1])
    with left:
        st.markdown('<div class="eyebrow">FROM REQUEST TO RESOLUTION</div><div class="login-title">Give every issue<br>a clear next step.</div><p class="login-lead">A working service desk that connects people, a dependable ticket workflow, and measured category recommendations.</p>', unsafe_allow_html=True)
        st.markdown('<div class="login-feature"><b>01 &nbsp; Keep work moving</b><br>Follow assignments, conversations, and every status change.</div><div class="login-feature"><b>02 &nbsp; Review recommendations</b><br>People confirm the category and the responsible team.</div><div class="login-feature"><b>03 &nbsp; Understand the results</b><br>Explore service metrics and the model’s measured limits.</div>', unsafe_allow_html=True)
    with right:
        with st.container(border=True):
            st.subheader("Enter the workspace")
            st.caption("Choose a sample account to explore its permissions.")
            accounts = {"Supervisor · manage the desk": "sam.supervisor", "Support agent · work team tickets": "alex.agent", "Requester · submit and follow an issue": "maya.requester"}
            choice = st.selectbox("Demo account", list(accounts), key="demo_account_choice")
            if st.session_state.get("_account_choice") != choice:
                st.session_state["login_username"] = accounts[choice]
                st.session_state["_account_choice"] = choice
            with st.form("login_form"):
                username = st.text_input("Username", key="login_username")
                password = st.text_input("Password", value="LearnDesk!2026", type="password", key="login_password")
                submitted = st.form_submit_button("Sign in", key="login_submit", type="primary", width="stretch")
            if submitted:
                try:
                    result = api("POST", "/auth/login", json={"username": username, "password": password})
                    st.session_state["token"] = result["token"]
                    st.session_state["user"] = result["user"]
                    st.session_state["navigation"] = "Work queue"
                    st.rerun()
                except ApiError as exc:
                    if exc.status == 401:
                        st.error("The username or password is incorrect. Check the selected demo account.")
                    else:
                        handle_error(exc)
            st.caption("Local demo password: LearnDesk!2026")
            st.divider()
            st.caption("Seeded tickets and people are fictional. Model results, when available, are evaluated separately on public labelled issue data.")
        with st.expander("First time here?"):
            st.write("Start as the supervisor to see the full work queue. Open a ticket, review its history, then try a requester account to submit an issue. Every action goes through the same permission-checked service.")


def sidebar(user: dict) -> None:
    with st.sidebar:
        st.markdown('<div class="brand"><span class="brand-symbol">◈</span> Support Desk</div>', unsafe_allow_html=True)
        st.caption("YOUR WORKSPACE")
        options = ["Work queue", "Submit ticket"]
        if user.get("role") != "requester":
            options += ["Insights", "Model Lab"]
        if st.session_state.pop("focus_ticket_queue", False):
            st.session_state["navigation"] = "Work queue"
        if st.session_state.get("navigation") not in options:
            st.session_state["navigation"] = options[0]
        st.radio("Navigation", options, key="navigation", on_change=navigate, label_visibility="collapsed")
        st.markdown(f'<div class="sidebar-role"><div class="identity-name">{esc(user.get("display_name", user.get("username")))}</div><div class="identity-role">{esc(str(user.get("role", "")).title())}{" · " + esc(user["team"]) if user.get("team") else ""}</div></div>', unsafe_allow_html=True)
        st.write("")
        if st.button("Sign out", width="stretch"):
            try:
                api("POST", "/auth/logout")
            except ApiError:
                pass
            logout_local()
            st.rerun()
        st.write("")
        st.caption("PORTFOLIO DEMONSTRATION")
        st.caption("Manual decisions stay in human hands. Seeded workflow records are synthetic.")
        with st.expander("Start here"):
            st.caption("1. Open a ticket in your queue.\n\n2. Read its category suggestion.\n\n3. Assign or update the ticket.\n\n4. Inspect the change history.")


def queue_page(user: dict, meta: dict) -> None:
    title = "My tickets" if user.get("role") == "requester" else "Work queue"
    subtitle = "Follow your requests and keep the conversation moving." if user.get("role") == "requester" else "Review new issues, move active work forward, and keep every assignment clear."
    heading(title, subtitle)
    # The cards cover the full visible queue; a page of rows cannot supply totals.
    all_result = api("GET", "/tickets", params={"limit": 1})
    summary = all_result["summary"]
    cols = st.columns(4)
    for col, label, field in zip(cols, ["Open tickets", "Awaiting triage", "High priority · open", "Resolved or closed"], ["open", "awaiting_triage", "high_priority_open", "resolved_or_closed"]):
        col.metric(label, summary[field])
    st.write("")
    with st.container(border=True):
        search_col, status_col, priority_col, category_col = st.columns([2.2, 1.2, 1, 1.5])
        search = search_col.text_input("Search tickets", placeholder="Title, description, or ticket number", key="queue_search")
        status = status_col.selectbox("Status", ["All statuses"] + meta.get("statuses", []), key="queue_status")
        priority = priority_col.selectbox("Priority", ["All priorities"] + meta.get("priorities", ["Low", "Normal", "High"]), key="queue_priority")
        categories = [c["name"] for c in meta.get("categories", [])]
        category = category_col.selectbox("Category", ["All categories"] + categories, key="queue_category")
    params = {}
    if search.strip():
        params["search"] = search.strip()
    if status != "All statuses":
        params["status"] = status
    if priority != "All priorities":
        params["priority"] = priority
    if category != "All categories":
        params["category"] = category
    filter_key = (search.strip(), status, priority, category)
    if st.session_state.get("queue_filters") != filter_key:
        st.session_state["queue_offset"] = 0
        st.session_state["queue_filters"] = filter_key
    page_size = 25
    offset = st.session_state.setdefault("queue_offset", 0)
    result = api("GET", "/tickets", params={**params, "limit": page_size, "offset": offset})
    total = result["total"]
    # Another user may have changed the queue since this page was selected.
    if offset and offset >= total:
        offset = max(0, ((total - 1) // page_size) * page_size)
        st.session_state["queue_offset"] = offset
        result = api("GET", "/tickets", params={**params, "limit": page_size, "offset": offset})
        total = result["total"]
    tickets = result["tickets"]
    title_col, refresh_col = st.columns([6, 1])
    first = offset + 1 if tickets else 0
    last = offset + len(tickets)
    title_col.markdown(f"**Showing {first}–{last} of {total} tickets** · visible to your account")
    if refresh_col.button("Refresh", width="stretch"):
        st.rerun()
    previous, page_label, following = st.columns([1, 4, 1])
    if previous.button("← Previous", key="queue_previous", disabled=offset == 0, width="stretch"):
        st.session_state["queue_offset"] = max(0, offset - page_size)
        st.rerun()
    page_label.caption(f"Page {offset // page_size + 1} of {max(1, (total + page_size - 1) // page_size)} · Filters apply to the list; the cards cover your full queue.")
    if following.button("Next →", key="queue_next", disabled=not result["has_more"], width="stretch"):
        st.session_state["queue_offset"] = offset + page_size
        st.rerun()
    if not tickets:
        st.markdown('<div class="empty-state"><strong>Your queue is clear</strong><p>Try a different filter or submit a new support request.</p></div>', unsafe_allow_html=True)
        return
    for ticket in tickets:
        with st.container(border=True):
            body, action = st.columns([6, 1.25])
            with body:
                priority_badge = badge(ticket.get("priority", "Normal") + " priority", "red" if ticket.get("priority") == "High" else "grey")
                st.markdown(f'<div class="ticket-id">SD-{int(ticket["id"]):04d}</div><div class="ticket-title">{esc(ticket.get("title"))}</div>{status_badge(ticket.get("status", "New"))}{priority_badge}<span class="ticket-meta">{esc(ticket.get("category") or "Needs classification")} &nbsp;·&nbsp; {esc(ticket.get("team") or "Unassigned team")}</span>', unsafe_allow_html=True)
                st.markdown(f'<div class="ticket-meta">{esc(ticket.get("requester_name") or "Requester")} &nbsp;·&nbsp; Updated {esc(age_text(ticket.get("updated_at")))}{ " &nbsp;·&nbsp; Sample record" if ticket.get("synthetic") else ""}</div>', unsafe_allow_html=True)
            with action:
                st.write("")
                if st.button("Open ticket ↗", key=f"open_{ticket['id']}", width="stretch"):
                    open_ticket(int(ticket["id"]))
                st.caption(ticket.get("assignee_name") or "No agent assigned")


def send_submission(payload: dict) -> None:
    """Keep the original request until an ambiguous outcome can be reconciled."""
    st.session_state["pending_submission"] = payload.copy()
    try:
        result = api("POST", "/tickets", json=payload)
        ticket = result.get("ticket", result) if isinstance(result, dict) else None
        ticket_id = ticket.get("id") if isinstance(ticket, dict) else None
        # A successful HTTP status does not establish that its confirmation is
        # complete. Keep the original payload/UUID until a usable ID is received.
        if type(ticket_id) is not int or ticket_id < 1:
            raise ApiError(502, "The service returned an incomplete ticket confirmation. Your request may already have been saved.")
        st.session_state.pop("pending_submission", None)
        st.session_state.pop("submission_error", None)
        st.session_state["submission_id"] = str(uuid.uuid4())
        st.session_state["clear_submission_form"] = True
        st.session_state["flash"] = f"Ticket SD-{ticket_id:04d} was submitted."
        open_ticket(ticket_id)
    except ApiError as exc:
        if exc.status == 0 or exc.status >= 500 or exc.status == 409:
            # A lost response does not tell us whether the server committed.
            # Retrying this exact payload and UUID returns the existing ticket.
            st.session_state["submission_error"] = exc.message
            st.rerun()
        st.session_state.pop("pending_submission", None)
        handle_error(exc)


def submit_page() -> None:
    heading("Submit a ticket", "Describe the problem clearly so the support team can take the right next step.", "NEW REQUEST")
    st.session_state.setdefault("submission_id", str(uuid.uuid4()))
    if st.session_state.pop("clear_submission_form", False):
        # Explicit values reset the browser widget state as well as the Python
        # session. Deleting a key can restore the previous frontend value.
        st.session_state["new_title"] = ""
        st.session_state["new_description"] = ""
        st.session_state["new_priority"] = "Normal"
    pending = st.session_state.get("pending_submission")
    if pending:
        st.warning("We could not confirm whether your request was saved. Retry the original request to recover the saved ticket or finish submitting it without creating a duplicate.")
        if st.session_state.get("submission_error"):
            st.caption(st.session_state["submission_error"])
        with st.container(border=True):
            st.markdown("**Original request:**")
            st.text(pending["title"], width="stretch")
            st.text(pending["description"], width="stretch")
            st.caption("Requested priority · " + pending["priority"])
            if st.button("Retry original request", key="retry_submission", type="primary"):
                send_submission(pending)
        st.caption("You can check the work queue from the sidebar. Start a different request only if you intend to create a separate ticket; the original request may already exist.")
        if st.button("Start a different request", key="new_submission"):
            st.session_state.pop("pending_submission", None)
            st.session_state.pop("submission_error", None)
            st.session_state["submission_id"] = str(uuid.uuid4())
            st.session_state["clear_submission_form"] = True
            st.rerun()
        return
    form_col, help_col = st.columns([2.3, 1])
    with form_col:
        with st.form("new_ticket", clear_on_submit=False):
            title = st.text_input("Short title", placeholder="For example: Page layout breaks when opening the settings panel", max_chars=180, key="new_title")
            description = st.text_area("What happened?", placeholder="Describe what you were doing, what you expected, and what happened instead. Include steps to reproduce the problem.", height=210, max_chars=10000, key="new_description")
            priority = st.selectbox("Requested priority", ["Normal", "Low", "High"], key="new_priority")
            submitted = st.form_submit_button("Submit ticket", key="new_submit", type="primary", width="stretch")
        if submitted:
            if len(title.strip()) < 5 or len(description.strip()) < 20:
                st.error("Add a title of at least 5 characters and a description of at least 20 characters.")
            else:
                send_submission({"title": title.strip(), "description": description.strip(), "priority": priority, "request_id": st.session_state["submission_id"]})
    with help_col:
        with st.container(border=True):
            st.markdown("**A useful report includes**")
            st.write("• What you were trying to do\n\n• Steps that reproduce the issue\n\n• What you expected to happen\n\n• What happened instead")
            st.divider()
            st.caption("A category recommendation may appear after submission. A supervisor reviews new requests and confirms the category and team.")
            st.caption("The current model uses the short title only. The description gives the support agent the detail needed to investigate.")
            st.caption("Use fictional examples in this portfolio demo. Do not enter passwords, personal identifiers, or confidential information.")


def prediction_card(ticket: dict) -> None:
    prediction = ticket.get("prediction") or {}
    state = prediction.get("status", "unavailable")
    with st.container(border=True):
        st.markdown("**Category recommendation**")
        st.caption("Based on the submitted title")
        if state in ("suggested", "review") and prediction.get("category"):
            st.markdown(f"**{prediction['category']}**")
            confidence = prediction.get("confidence")
            if isinstance(confidence, (int, float)):
                st.caption(f"Model confidence score: {confidence:.1%} · not a guarantee of correctness")
            if ticket.get("prediction_reviewed_at"):
                decision = "suggestion accepted" if ticket.get("prediction_accepted") else "category corrected"
                st.success("Human review recorded · " + decision)
                st.caption(f"Confirmed category: {ticket.get('category')} · {pretty_date(ticket['prediction_reviewed_at'])}")
            elif state == "review":
                st.warning("Human review required")
            else:
                st.caption("Human confirmation required before assigning the ticket.")
        else:
            st.info("Manual triage is available. No model recommendation was used for this ticket.")
        if prediction.get("reason"):
            st.caption(str(prediction["reason"]))
        if prediction.get("model_version"):
            st.caption("Model version · " + str(prediction["model_version"]))


def edit_ticket(ticket: dict, meta: dict, user: dict) -> None:
    version = ticket.get("version", 1)
    prefix = f"edit_{ticket['id']}_{version}"
    st.markdown("**Assignment & status**")
    selectable_categories = [c for c in meta.get("categories", [])
                             if user.get("role") == "supervisor" or c.get("team") == user.get("team")]
    category_names = (["Unclassified"] if not ticket.get("category") else []) + [c["name"] for c in selectable_categories]
    current_category = ticket.get("category") or "Unclassified"
    if current_category not in category_names:
        category_names.append(current_category)
    category = st.selectbox("Category", category_names, index=category_names.index(current_category), key=prefix + "_category")
    if user.get("role") == "agent":
        st.caption("Category changes stay within your team. A supervisor handles transfers to another team.")
    mapping = {c["name"]: c.get("team") for c in meta.get("categories", [])}
    team = mapping.get(category) if category != "Unclassified" else ticket.get("team")
    st.caption("Responsible team · " + (team or "Not yet assigned"))
    agent_list = [u for u in meta.get("users", []) if u.get("role") == "agent" and u.get("team") == team]
    agent_ids = [None] + [u["id"] for u in agent_list]
    labels = {None: "Unassigned", **{u["id"]: u.get("display_name", u.get("username", str(u["id"]))) for u in agent_list}}
    current_agent = ticket.get("assignee_id")
    agent_index = agent_ids.index(current_agent) if current_agent in agent_ids else 0
    assignee_id = st.selectbox("Assigned agent", agent_ids, format_func=lambda v: labels[v], index=agent_index, key=prefix + f"_agent_{team}")
    choices = list(dict.fromkeys([ticket.get("status", "New")] + list(ticket.get("allowed_transitions", []))))
    status = st.selectbox("Status", choices, key=prefix + "_status")
    priorities = meta.get("priorities", ["Low", "Normal", "High"])
    priority = st.selectbox("Priority", priorities, index=priorities.index(ticket.get("priority", "Normal")), key=prefix + "_priority")
    reason = st.text_input("Reason for change", placeholder="Required for resolving or reopening a ticket", max_chars=2000, key=prefix + "_reason")
    if st.button("Save changes", type="primary", width="stretch", key=prefix + "_save"):
        payload: dict[str, Any] = {"expected_version": version}
        for field, selected in (("status", status), ("priority", priority), ("assignee_id", assignee_id)):
            if selected != ticket.get(field):
                payload[field] = selected
        if category != "Unclassified" and category != ticket.get("category"):
            payload["category"] = category
        if reason.strip():
            payload["reason"] = reason.strip()
        if len(payload) == 1 or (len(payload) == 2 and "reason" in payload):
            st.info("There are no changes to save.")
        else:
            try:
                api("PATCH", f"/tickets/{ticket['id']}", json=payload)
                st.session_state.pop(f"snapshot_{ticket['id']}", None)
                st.session_state["flash"] = "Ticket updated. The change is recorded in its history."
                st.rerun()
            except ApiError as exc:
                handle_error(exc)


def detail_page(user: dict, meta: dict) -> None:
    ticket_id = int(st.session_state["selected_ticket"])
    snapshot_key = f"snapshot_{ticket_id}"
    controls, refresh = st.columns([6, 1])
    controls.button("← Back to queue", key="back_to_queue", on_click=back_to_queue)
    if refresh.button("Reload ticket", width="stretch"):
        st.session_state.pop(snapshot_key, None)
        st.rerun()
    # Always check current access and show current history. A ticket can leave an
    # agent's team while their browser is open. Only the edit form retains its
    # original version, so a concurrent change cannot be silently overwritten.
    result = api("GET", f"/tickets/{ticket_id}")
    ticket = result.get("ticket", result)
    if snapshot_key not in st.session_state:
        st.session_state[snapshot_key] = ticket
    edit_snapshot = st.session_state[snapshot_key]
    heading(ticket.get("title", "Ticket"), f"Opened by {ticket.get('requester_name') or 'Requester'} · {pretty_date(ticket.get('created_at'))}", f"TICKET SD-{ticket_id:04d}")
    source = "Synthetic sample record" if ticket.get("synthetic") else "User-submitted ticket"
    st.markdown(status_badge(ticket.get("status", "New")) + badge(ticket.get("priority", "Normal") + " priority", "red" if ticket.get("priority") == "High" else "grey") + badge(source, "grey"), unsafe_allow_html=True)
    st.write("")
    main, right = st.columns([2.2, 1])
    with main:
        with st.container(border=True):
            st.markdown("**Issue description**")
            st.text(ticket.get("description", ""), width="stretch")
        conversation_tab, history_tab = st.tabs(["Conversation", "Change history"])
        with conversation_tab:
            comments = ticket.get("comments") or []
            if not comments:
                st.caption("No comments yet. Add the first update below.")
            for comment in comments:
                with st.container(border=True):
                    st.markdown(f"**{esc(comment.get('author_name') or 'Team member')}** · {str(comment.get('author_role') or '').title()}")
                    st.caption(pretty_date(comment.get("created_at")))
                    st.text(comment.get("message", ""), width="stretch")
            is_closed = ticket.get("status") == "Closed"
            if is_closed:
                st.info("This ticket is closed. A support agent or supervisor must reopen it before new updates can be posted.")
            if st.session_state.pop(f"clear_comment_{ticket_id}", False):
                st.session_state[f"comment_message_{ticket_id}"] = ""
            with st.form(f"comment_{ticket_id}", clear_on_submit=False):
                message = st.text_area("Add an update", placeholder="Share the next step or ask for more information.", height=110, max_chars=5000, key=f"comment_message_{ticket_id}", disabled=is_closed)
                add = st.form_submit_button("Post update", type="primary", key=f"comment_submit_{ticket_id}", disabled=is_closed)
            if add:
                if not message.strip():
                    st.warning("Write an update before posting.")
                else:
                    try:
                        api("POST", f"/tickets/{ticket_id}/comments", json={"message": message.strip()})
                        st.session_state.pop(snapshot_key, None)
                        st.session_state[f"clear_comment_{ticket_id}"] = True
                        st.session_state["flash"] = "Your update was posted."
                        st.rerun()
                    except ApiError as exc:
                        if exc.status == 0 or exc.status >= 500:
                            st.error("We could not confirm whether your update was posted.")
                            st.warning("Your draft is kept. Reload the conversation before posting again; the previous attempt may already have been saved.")
                        else:
                            handle_error(exc)
        with history_tab:
            events = ticket.get("events") or []
            if not events:
                st.caption("No changes recorded yet.")
            for event in reversed(events):
                title = str(event.get("event_type", "Updated")).replace("_", " ").title()
                lines = []
                changes = event.get("changes") or {}
                if isinstance(changes, dict):
                    for field, change in changes.items():
                        if isinstance(change, dict):
                            old = change.get("old")
                            new = change.get("new")
                            lines.append(f"{str(field).replace('_', ' ').title()}: {old if old is not None else '—'} → {new if new is not None else '—'}")
                if event.get("reason"):
                    lines.append("Reason: " + str(event["reason"]))
                body = "<br>".join(esc(line) for line in lines)
                st.markdown(f'<div class="timeline"><div class="timeline-title">{esc(title)} · {esc(event.get("actor_name") or "System")}</div><div class="timeline-time">{esc(pretty_date(event.get("created_at")))}</div><div class="timeline-body">{body}</div></div>', unsafe_allow_html=True)
    with right:
        prediction_card(ticket)
        if ticket.get("can_manage", user.get("role") == "supervisor" or (user.get("role") == "agent" and ticket.get("team") == user.get("team"))):
            with st.container(border=True):
                if edit_snapshot["version"] != ticket["version"]:
                    st.warning("This ticket has newer information. The conversation is current; reload the ticket to refresh your edit form before saving.")
                edit_ticket(edit_snapshot, meta, user)
        else:
            with st.container(border=True):
                st.markdown("**Current assignment**")
                st.write(ticket.get("team") or "Waiting for team assignment")
                st.caption(ticket.get("assignee_name") or "An agent will review your request.")
        st.caption(f"Last updated {pretty_date(ticket.get('updated_at'))} · version {ticket.get('version', 1)}")


def chart_style(fig: Any) -> Any:
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font={"family": "Arial", "color": "#52677c"}, margin={"l": 10, "r": 10, "t": 15, "b": 10}, height=285, showlegend=False)
    fig.update_xaxes(showgrid=False, title=None)
    fig.update_yaxes(gridcolor="#e8edf2", title=None)
    return fig


def insights_page() -> None:
    heading("Operational insights", "Understand the workload, service timings, and the decisions made during triage.", "PERFORMANCE")
    report = api("GET", "/analytics")
    totals = report.get("totals", {})
    st.markdown('<div class="hint-card"><b>Read the context first.</b> Seeded workflow histories are synthetic examples. These figures demonstrate the calculations; they are not measured business savings.</div>', unsafe_allow_html=True)
    cols = st.columns(4)
    for col, label, value in zip(cols, ["Total tickets", "Open backlog", "Unassigned", "Over target"], [totals.get("tickets", 0), totals.get("open", 0), totals.get("unassigned", 0), totals.get("overdue", 0)]):
        col.metric(label, value)
    st.write("")
    left, right = st.columns(2)
    with left, st.container(border=True):
        st.markdown("**Workload by team**")
        data = report.get("by_team") or []
        if data:
            df = pd.DataFrame(data)
            fig = px.bar(df, x="team", y="open", color_discrete_sequence=["#198d8b"])
            st.plotly_chart(chart_style(fig), width="stretch")
        else:
            st.caption("Team activity will appear as tickets are assigned.")
    with right, st.container(border=True):
        st.markdown("**Ticket status**")
        data = report.get("by_status") or []
        if data:
            df = pd.DataFrame(data)
            fig = px.bar(df, x="count", y="status", orientation="h", color_discrete_sequence=["#688daa"])
            st.plotly_chart(chart_style(fig), width="stretch")
        else:
            st.caption("No status data available.")
    measures = st.columns(3)
    first = totals.get("avg_first_response_hours")
    resolution = totals.get("avg_resolution_hours")
    measures[0].metric("Average first human response", f"{first:.1f} h" if isinstance(first, (float, int)) else "—")
    measures[1].metric("Average resolution time", f"{resolution:.1f} h" if isinstance(resolution, (float, int)) else "—")
    measures[2].metric("Tickets reopened", totals.get("reopened_tickets", 0))
    responded = totals.get("first_response_sample", 0)
    unanswered = max(0, totals.get("tickets", 0) - responded)
    measures[0].caption(f"Based on {responded} responded tickets · {unanswered} without a recorded response")
    measures[1].caption(f"Based on {totals.get('resolution_sample', 0)} currently resolved or closed tickets")
    measures[2].caption("Tickets reopened at least once, regardless of their current status")
    st.caption("Durations use elapsed hours, including waiting time, nights and weekends.")
    with st.container(border=True):
        st.markdown("**Human review of category suggestions**")
        review_cols = st.columns(3)
        review_cols[0].metric("Reviewed suggestions", totals.get("reviewed_predictions", 0))
        review_cols[1].metric("Category changes", totals.get("corrected_predictions", 0))
        rate = totals.get("correction_rate")
        review_cols[2].metric("Correction rate", f"{rate:.1%}" if isinstance(rate, (float, int)) else "—")
        st.caption("Latest reviewed category differs from the original suggestion, divided by reviewed suggestions. This is operational review activity, not held-out model accuracy. No rate is shown until a suggestion has been reviewed.")
    st.write("")
    with st.container(border=True):
        st.markdown("**Incoming and resolved tickets**")
        daily = report.get("daily") or []
        if daily:
            df = pd.DataFrame(daily)
            fig = px.line(df, x="date", y=[c for c in ("created", "resolved") if c in df.columns], color_discrete_sequence=["#198d8b", "#7c97ae"], markers=True)
            fig = chart_style(fig)
            fig.update_layout(showlegend=True, legend_title=None, legend={"orientation": "h", "y": 1.15})
            st.plotly_chart(fig, width="stretch")
        else:
            st.caption("Activity trends will appear after tickets are created.")
    with st.expander("Metric definitions and data scope"):
        st.write("Scope:", report.get("scope", "Tickets visible to the signed-in account"))
        st.write("Synthetic records:", totals.get("synthetic", "Not reported"))
        for key, value in (report.get("definitions") or {}).items():
            st.markdown(f"**{key.replace('_', ' ').title()}**")
            st.write(value)
        st.caption("Generated " + pretty_date(report.get("generated_at")))


def model_page() -> None:
    heading("Model Lab", "Review the evidence behind category recommendations, including mistakes and limitations.", "MODEL EVALUATION")
    report = api("GET", "/model/report")
    if not report or report.get("available") is False or report.get("status") in ("unavailable", "not_trained"):
        st.info("A trained model report is not available yet. The service desk continues to support manual triage.")
        if report.get("reason"):
            st.write(report["reason"])
        return
    st.markdown('<div class="hint-card"><b>Evidence, not a promise.</b> Evaluation results describe performance on held-out issue data. Confidence scores and category suggestions still require judgement.</div>', unsafe_allow_html=True)
    overview = report.get("summary") or report.get("description")
    if isinstance(overview, str):
        st.write(overview)
    if report.get("model_version"):
        st.caption("Model version · " + str(report["model_version"]))
    metrics = report.get("metrics") or report.get("test_metrics") or {}
    if isinstance(metrics, dict):
        preferred = ["accuracy", "macro_f1", "review_coverage", "recommendation_precision"]
        ordered = preferred + [k for k in metrics if k not in preferred]
        simple = [(k, metrics[k]) for k in ordered if k in metrics and isinstance(metrics[k], (int, float)) and not isinstance(metrics[k], bool)]
        if simple:
            columns = st.columns(min(len(simple), 4))
            labels = {"accuracy": "Accuracy · all test issues", "macro_f1": "Macro F1", "review_coverage": "Suggestion coverage", "recommendation_precision": "Correctness · suggestions"}
            for index, (name, value) in enumerate(simple[:4]):
                formatted = f"{value:.3f}" if "f1" in name else (f"{value:.1%}" if 0 <= value <= 1 else f"{value:,.0f}")
                columns[index].metric(labels.get(name, name.replace("_", " ").title()), formatted)
            st.caption("Suggestion coverage is the share of test issues that meet the review threshold. Suggestion correctness applies only to that subset; it is not accuracy across all issues.")
    st.write("")
    baseline = report.get("baseline")
    if isinstance(baseline, dict) and baseline:
        with st.container(border=True):
            st.markdown("**Compare with a simple baseline**")
            rows = [{"Approach": baseline.get("name", "Baseline"), "Accuracy": baseline.get("accuracy"), "Macro F1": baseline.get("macro_f1")}, {"Approach": "Trained classifier", "Accuracy": metrics.get("accuracy"), "Macro F1": metrics.get("macro_f1")}]
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
            st.caption("Both approaches must be evaluated on the same held-out examples for a fair comparison.")
    data_summary = report.get("data_summary")
    if isinstance(data_summary, dict):
        with st.expander("Training data and evaluation split", expanded=False):
            st.write(data_summary.get("source", "Public labelled software issues"))
            if data_summary.get("source_url"):
                st.link_button("Open data source", data_summary["source_url"])
            split_rows = [{"Split": name.title(), "Examples": data_summary.get(name + "_rows", "—")} for name in ("training", "validation", "test")]
            st.dataframe(pd.DataFrame(split_rows), hide_index=True, width="stretch")
            st.write("Input features:", data_summary.get("feature_scope", "See evaluation record"))
            st.write("Supported categories:", data_summary.get("categories", []))
    if report.get("provenance_note"):
        st.caption(report["provenance_note"])
    class_results = report.get("per_class") or report.get("classification_report")
    if class_results:
        st.markdown("**Performance by category**")
        if isinstance(class_results, list):
            st.dataframe(pd.DataFrame(class_results).round(3), hide_index=True, width="stretch")
        elif isinstance(class_results, dict):
            rows = [{"category": name, **values} for name, values in class_results.items() if isinstance(values, dict)]
            if rows:
                st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        st.caption("Precision measures how often a predicted category is right. Recall measures how many issues from that category are found. Macro F1 gives each category equal weight.")
    matrix = report.get("confusion_matrix")
    if isinstance(matrix, dict) and matrix.get("labels") and matrix.get("values"):
        with st.expander("Where does the model make mistakes?"):
            fig = px.imshow(matrix["values"], x=matrix["labels"], y=matrix["labels"], color_continuous_scale=["#f2f7f7", "#168a87"], text_auto=True, labels={"x": "Predicted category", "y": "Actual category", "color": "Issues"}, aspect="auto")
            fig.update_layout(height=380, paper_bgcolor="rgba(0,0,0,0)", margin={"l": 10, "r": 10, "t": 10, "b": 10})
            st.plotly_chart(fig, width="stretch")
            st.caption("Diagonal cells are correct predictions. Other cells show the categories the model confuses.")
    for key, title in (("limitations", "Known limitations"), ("evaluation", "How evaluation was performed"), ("data", "Data source")):
        if report.get(key):
            with st.container(border=True):
                st.markdown(f"**{title}**")
                value = report[key]
                if isinstance(value, list):
                    for item in value:
                        st.write("•", item)
                else:
                    st.write(value)
    errors = report.get("error_examples") or report.get("errors")
    if isinstance(errors, list) and errors:
        with st.expander("Examples of incorrect predictions"):
            st.dataframe(pd.DataFrame(errors), hide_index=True, width="stretch")
    with st.expander("Complete evaluation record"):
        st.json(report)


def main() -> None:
    flash = st.session_state.pop("flash", None)
    flash_kind = st.session_state.pop("flash_kind", "success")
    if flash:
        if flash_kind == "info":
            st.info(flash)
        else:
            st.success(flash)
    if not st.session_state.get("token"):
        login()
        return
    try:
        result = api("GET", "/auth/me")
        user = result.get("user", result)
        st.session_state["user"] = user
        sidebar(user)
        meta = api("GET", "/meta")
        if st.session_state.get("selected_ticket"):
            detail_page(user, meta)
            return
        page = st.session_state.get("navigation", "Work queue")
        if page == "Work queue":
            queue_page(user, meta)
        elif page == "Submit ticket":
            submit_page()
        elif page == "Insights" and user.get("role") != "requester":
            insights_page()
        elif page == "Model Lab" and user.get("role") != "requester":
            model_page()
    except ApiError as exc:
        handle_error(exc)
        if exc.status in (403, 404) and st.session_state.get("selected_ticket"):
            st.session_state.pop(f"snapshot_{st.session_state['selected_ticket']}", None)
            st.button("Return to the queue", on_click=back_to_queue)


if __name__ == "__main__":
    main()
