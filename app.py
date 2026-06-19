import streamlit as st
import json
import pandas as pd
from datetime import datetime, timedelta
from gmail_reader import get_gmail_service, get_emails
from email_analyser import analyse_email
from rag_pipeline import create_index, index_email, search_emails, answer_question
from notifier import notify_if_important, send_whatsapp_to, format_daily_digest, format_urgent_notification

st.set_page_config(
    page_title="Smart Email Analyser",
    page_icon="📧",
    layout="wide"
)

# ══════════════════════════════════════════════════════════════
# SIDEBAR
# ══════════════════════════════════════════════════════════════
with st.sidebar:
    st.title("Smart Email Analyser")
    st.caption("Azure AI + Twilio WhatsApp")
    st.divider()

    # ── User details ──────────────────────────────────────────
    st.markdown("### Your Details")

    user_whatsapp = st.text_input(
        "Your WhatsApp number",
        placeholder="+61XXXXXXXXX",
        help="Enter with country code e.g. +61412345678"
    )

    st.divider()

    # ── How many days ─────────────────────────────────────────
    st.markdown("### How many days to monitor?")

    monitoring_days = st.selectbox(
        "Monitor emails from last",
        options=[1, 3, 7, 14, 30],
        index=1,
        format_func=lambda x: f"{x} day" if x == 1 else f"{x} days"
    )

    st.caption(
        f"App will fetch emails from the last "
        f"**{monitoring_days} day(s)**"
    )

    st.divider()

    # ── Settings ──────────────────────────────────────────────
    st.markdown("### Settings")
    max_emails  = st.slider("Max emails to fetch", 1, 30, 10)
    unread_only = st.checkbox("Unread only", value=False)
    auto_notify = st.checkbox("Auto WhatsApp notify", value=True)

    st.divider()

    # ── Gmail connection ──────────────────────────────────────
    st.markdown("### Gmail Connection")

    if st.button("Connect Gmail", type="primary"):
        if not user_whatsapp:
            st.warning("Enter your WhatsApp number first")
        else:
            with st.spinner("Connecting to Gmail..."):
                try:
                    service = get_gmail_service()
                    st.session_state['gmail_service']  = service
                    st.session_state['whatsapp_to']    = f"whatsapp:{user_whatsapp}"
                    st.session_state['monitoring_days'] = monitoring_days
                    st.success("Gmail connected")
                except Exception as e:
                    st.error(f"Error: {e}")

    if 'gmail_service' in st.session_state:
        st.success("Gmail — connected ✓")
        if 'whatsapp_to' in st.session_state:
            st.info(f"WhatsApp: {st.session_state['whatsapp_to']}")
        if 'monitoring_days' in st.session_state:
            st.info(f"Monitoring: last {st.session_state['monitoring_days']} day(s)")
    else:
        st.warning("Gmail — not connected")

    st.divider()

    # ── Test WhatsApp ─────────────────────────────────────────
    st.markdown("### Test WhatsApp")
    if st.button("Send test message"):
        if not user_whatsapp:
            st.warning("Enter WhatsApp number first")
        else:
            whatsapp_to = f"whatsapp:{user_whatsapp}"
            result = send_whatsapp_to(
                "Test from Smart Email Analyser — working!",
                whatsapp_to
            )
            if result:
                st.success("Test sent!")
            else:
                st.error("Failed — check Twilio credentials in .env")

# ══════════════════════════════════════════════════════════════
# MAIN AREA
# ══════════════════════════════════════════════════════════════
st.title("Smart Email Analyser")
st.caption(
    "Enter your details → Connect Gmail → "
    "Fetch emails → Azure AI analyses → "
    "WhatsApp alert for important ones"
)

# ── Overview ──────────────────────────────────────────────────
with st.expander("How this app works", expanded=True):
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown("#### Step 1")
        st.markdown("""
**Enter your details**
- WhatsApp number
- How many days to monitor
- Click Connect Gmail
        """)
    with col2:
        st.markdown("#### Step 2")
        st.markdown("""
**Gmail reads your emails**
- Connects to your real Gmail
- Fetches emails from chosen days
- No manual entry needed
        """)
    with col3:
        st.markdown("#### Step 3")
        st.markdown("""
**Azure AI analyses**
- Summarizes each email
- Detects sentiment
- Classifies importance
- Extracts key info
        """)
    with col4:
        st.markdown("#### Step 4")
        st.markdown("""
**WhatsApp alert**
- URGENT → instant alert
- IMPORTANT → instant alert
- Daily digest every morning
- Search emails with RAG
        """)

st.divider()

# ── Tabs ──────────────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📥 Inbox Analysis",
    "📧 Email Detail",
    "🔍 Search Emails",
    "📊 Daily Digest",
    "📈 Statistics"
])

# ══════════════════════════════════════════════════════════════
# TAB 1 — INBOX ANALYSIS
# ══════════════════════════════════════════════════════════════
with tab1:
    st.subheader("Inbox Analysis")

    if 'gmail_service' not in st.session_state:
        st.warning(
            "Please complete these steps first:\n\n"
            "1. Enter your WhatsApp number in sidebar\n"
            "2. Choose how many days to monitor\n"
            "3. Click 'Connect Gmail'"
        )
    else:
        days = st.session_state.get('monitoring_days', 7)
        whatsapp_to = st.session_state.get('whatsapp_to', '')

        st.info(
            f"Fetching emails from last **{days} day(s)** · "
            f"Max **{max_emails}** emails · "
            f"WhatsApp: **{whatsapp_to}**"
        )

        if st.button(
            "Fetch and analyse my emails",
            type="primary",
            key="fetch_btn"
        ):
            with st.spinner("Reading your Gmail..."):
                emails = get_emails(
                    st.session_state['gmail_service'],
                    max_results=max_emails,
                    unread_only=unread_only,
                    days=days
                )

            if not emails:
                st.info(
                    "No emails found in the selected time period. "
                    "Try increasing the number of days or unchecking 'Unread only'."
                )
            else:
                st.success(
                    f"Found {len(emails)} emails — "
                    f"analysing with Azure AI..."
                )
                analysed_emails = []
                progress        = st.progress(0)
                notified_count  = 0

                for i, email in enumerate(emails):
                    with st.spinner(
                        f"Analysing {i+1}/{len(emails)}: "
                        f"{email['subject'][:40]}..."
                    ):
                        result = analyse_email(email)
                        analysed_emails.append(result)

                        # Index in Azure AI Search
                        try:
                            index_email(result)
                        except Exception:
                            pass

                        # Send WhatsApp if important
                        if auto_notify and whatsapp_to:
                            sent = notify_if_important(
                                result,
                                whatsapp_to=whatsapp_to
                            )
                            if sent:
                                notified_count += 1

                    progress.progress((i+1)/len(emails))

                st.session_state['analysed_emails'] = analysed_emails
                progress.empty()
                st.success(
                    f"Done! {len(analysed_emails)} emails analysed. "
                    f"{notified_count} WhatsApp alerts sent."
                )

    # ── Results ───────────────────────────────────────────────
    if 'analysed_emails' in st.session_state:
        emails = st.session_state['analysed_emails']

        urgent    = len([e for e in emails if e['importance']['importance'] == 'URGENT'])
        important = len([e for e in emails if e['importance']['importance'] == 'IMPORTANT'])
        normal    = len([e for e in emails if e['importance']['importance'] == 'NORMAL'])
        spam      = len([e for e in emails if e['importance']['importance'] == 'SPAM'])

        col1, col2, col3, col4, col5 = st.columns(5)
        with col1:
            st.metric("Total", len(emails))
        with col2:
            st.metric("🔴 Urgent", urgent)
        with col3:
            st.metric("🟡 Important", important)
        with col4:
            st.metric("🟢 Normal", normal)
        with col5:
            st.metric("⚪ Spam", spam)

        st.divider()

        for email in emails:
            importance = email['importance']['importance']
            emoji = {
                "URGENT":    "🔴",
                "IMPORTANT": "🟡",
                "NORMAL":    "🟢",
                "SPAM":      "⚪"
            }.get(importance, "📧")

            with st.expander(
                f"{emoji} {email['subject'][:60]} — {importance}"
            ):
                col1, col2 = st.columns([2, 1])

                with col1:
                    st.markdown(f"**From:** {email['sender']}")
                    st.markdown(f"**Date:** {email['date']}")
                    st.markdown(f"**Summary:** {email['summary']}")
                    st.markdown(f"**Reason:** {email['importance']['reason']}")
                    st.markdown(f"**Action:** {email['importance']['action']}")
                    if email['key_phrases']:
                        st.markdown(
                            f"**Key phrases:** "
                            f"{', '.join(list(email['key_phrases'])[:5])}"
                        )

                with col2:
                    sent = email['sentiment']['sentiment']
                    sent_emoji = {
                        "positive": "😊",
                        "negative": "😟",
                        "neutral":  "😐"
                    }.get(sent, "😐")
                    st.metric("Sentiment", f"{sent_emoji} {sent.capitalize()}")
                    st.metric("Language",  email['language']['language'])
                    st.metric("Positive",  f"{email['sentiment']['positive']*100:.0f}%")
                    st.metric("Negative",  f"{email['sentiment']['negative']*100:.0f}%")

                # Manual WhatsApp
                whatsapp_to = st.session_state.get('whatsapp_to', '')
                if st.button(
                    "Send WhatsApp alert",
                    key=f"wa_{email['id']}"
                ):
                    if whatsapp_to:
                        msg = format_urgent_notification(email)
                        result = send_whatsapp_to(msg, whatsapp_to)
                        if result:
                            st.success("WhatsApp sent!")
                        else:
                            st.error("Failed to send WhatsApp")
                    else:
                        st.warning("No WhatsApp number. Connect Gmail first.")

                st.download_button(
                    "Download JSON",
                    data=json.dumps(email, indent=2, default=str),
                    file_name=f"email_{email['id']}.json",
                    mime="application/json",
                    key=f"dl_{email['id']}"
                )

# ══════════════════════════════════════════════════════════════
# TAB 2 — EMAIL DETAIL
# ══════════════════════════════════════════════════════════════
with tab2:
    st.subheader("Email Detail")

    if 'analysed_emails' not in st.session_state:
        st.info("Fetch emails first in the Inbox Analysis tab.")
    else:
        emails   = st.session_state['analysed_emails']
        subjects = [f"{e['subject'][:60]}" for e in emails]
        selected = st.selectbox("Select email to view", subjects)
        idx      = subjects.index(selected)
        email    = emails[idx]

        importance = email['importance']['importance']
        emoji = {
            "URGENT": "🔴", "IMPORTANT": "🟡",
            "NORMAL": "🟢", "SPAM": "⚪"
        }.get(importance, "📧")

        st.markdown(f"## {emoji} {email['subject']}")
        st.markdown(f"**From:** {email['sender']}")
        st.markdown(f"**Date:** {email['date']}")
        st.divider()

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Importance", importance)
        with col2:
            st.metric("Sentiment", email['sentiment']['sentiment'].capitalize())
        with col3:
            st.metric("Language", email['language']['language'])

        st.divider()
        st.markdown("### Summary")
        st.info(email['summary'])

        st.markdown("### Reason")
        st.write(email['importance']['reason'])

        st.markdown("### Action needed")
        st.success(email['importance']['action'])

        st.divider()
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("### Key Phrases")
            for phrase in email['key_phrases']:
                st.markdown(f"- {phrase}")
        with col2:
            st.markdown("### Entities found")
            for entity in email['entities']:
                st.markdown(
                    f"- **{entity['text']}** — "
                    f"{entity['category']} "
                    f"({entity['confidence']*100:.0f}%)"
                )

        st.divider()
        st.markdown("### Sentiment breakdown")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Positive", f"{email['sentiment']['positive']*100:.0f}%")
        with col2:
            st.metric("Neutral",  f"{email['sentiment']['neutral']*100:.0f}%")
        with col3:
            st.metric("Negative", f"{email['sentiment']['negative']*100:.0f}%")

# ══════════════════════════════════════════════════════════════
# TAB 3 — SEARCH EMAILS (RAG)
# ══════════════════════════════════════════════════════════════
with tab3:
    st.subheader("Search Emails — RAG")
    st.caption(
        "Search your emails by meaning or ask any question. "
        "Powered by Azure AI Search + Azure OpenAI."
    )

    search_query = st.text_input(
        "Search or ask a question",
        placeholder=(
            "When was my last interview? / "
            "emails about invoices / "
            "urgent emails from Google"
        )
    )

    col1, col2 = st.columns(2)
    with col1:
        search_btn = st.button("Search emails", type="primary")
    with col2:
        ask_btn = st.button("Ask AI agent")

    if search_btn and search_query:
        with st.spinner("Searching..."):
            try:
                results = search_emails(search_query, top=5)
                if results:
                    st.markdown(f"**{len(results)} emails found:**")
                    for r in results:
                        imp   = r['importance']
                        emoji = {
                            "URGENT": "🔴", "IMPORTANT": "🟡",
                            "NORMAL": "🟢", "SPAM": "⚪"
                        }.get(imp, "📧")
                        with st.expander(f"{emoji} {r['subject'][:60]}"):
                            st.markdown(f"**From:** {r['sender']}")
                            st.markdown(f"**Date:** {r['date']}")
                            st.markdown(f"**Summary:** {r['summary']}")
                            st.markdown(f"**Relevance score:** {r['score']:.4f}")
                else:
                    st.info("No emails found. Fetch and analyse emails first.")
            except Exception as e:
                st.error(f"Search error: {e}")

    if ask_btn and search_query:
        with st.spinner("AI agent answering..."):
            try:
                context = search_emails(search_query, top=3)
                if context:
                    answer = answer_question(search_query, context)
                    st.markdown("### AI Agent Answer")
                    st.success(answer)
                    st.markdown("### Based on these emails:")
                    for e in context:
                        st.markdown(f"- **{e['subject']}** from {e['sender']}")
                else:
                    st.info("No relevant emails found.")
            except Exception as e:
                st.error(f"Agent error: {e}")

# ══════════════════════════════════════════════════════════════
# TAB 4 — DAILY DIGEST
# ══════════════════════════════════════════════════════════════
with tab4:
    st.subheader("Daily Digest")
    st.caption("Summary of your emails sent to WhatsApp")

    if 'analysed_emails' not in st.session_state:
        st.info("Fetch emails first in the Inbox Analysis tab.")
    else:
        emails      = st.session_state['analysed_emails']
        whatsapp_to = st.session_state.get('whatsapp_to', '')
        digest      = format_daily_digest(emails)

        st.markdown("### Preview of WhatsApp message:")
        st.code(digest)

        if st.button("Send digest to WhatsApp", type="primary"):
            if whatsapp_to:
                with st.spinner("Sending..."):
                    result = send_whatsapp_to(digest, whatsapp_to)
                if result:
                    st.success("Daily digest sent to WhatsApp!")
                else:
                    st.error("Failed to send. Check Twilio credentials.")
            else:
                st.warning("No WhatsApp number. Connect Gmail first.")

# ══════════════════════════════════════════════════════════════
# TAB 5 — STATISTICS
# ══════════════════════════════════════════════════════════════
with tab5:
    st.subheader("Email Statistics")

    if 'analysed_emails' not in st.session_state:
        st.info("Fetch emails first in the Inbox Analysis tab.")
    else:
        emails = st.session_state['analysed_emails']

        st.markdown("### Importance breakdown")
        imp_counts = {}
        for e in emails:
            imp = e['importance']['importance']
            imp_counts[imp] = imp_counts.get(imp, 0) + 1
        imp_df = pd.DataFrame(
            list(imp_counts.items()),
            columns=['Importance', 'Count']
        )
        st.bar_chart(imp_df.set_index('Importance'))

        st.divider()

        st.markdown("### Sentiment breakdown")
        sent_counts = {}
        for e in emails:
            sent = e['sentiment']['sentiment']
            sent_counts[sent] = sent_counts.get(sent, 0) + 1
        sent_df = pd.DataFrame(
            list(sent_counts.items()),
            columns=['Sentiment', 'Count']
        )
        st.bar_chart(sent_df.set_index('Sentiment'))

        st.divider()

        st.markdown("### All emails summary")
        table = []
        for e in emails:
            table.append({
                "Subject":    e['subject'][:40],
                "Sender":     e['sender'][:30],
                "Importance": e['importance']['importance'],
                "Sentiment":  e['sentiment']['sentiment'],
                "Language":   e['language']['language']
            })
        st.dataframe(pd.DataFrame(table), use_container_width=True)

        st.download_button(
            "Download all results JSON",
            data=json.dumps(emails, indent=2, default=str),
            file_name="all_emails_analysis.json",
            mime="application/json"
        )

# Footer
st.divider()
st.caption(
    "Smart Email Analyser · "
    "Azure AI Language · Azure OpenAI · Azure AI Search · "
    "RAG · Twilio WhatsApp · Gmail API"
)
