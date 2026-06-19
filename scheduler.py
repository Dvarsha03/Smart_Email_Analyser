import schedule
import time
import os
from datetime import datetime
from gmail_reader import get_gmail_service, get_emails
from email_analyser import analyse_email
from rag_pipeline import index_email, create_index
from notifier import notify_if_important, send_whatsapp_to, format_daily_digest
from dotenv import load_dotenv

load_dotenv()

processed_ids   = set()
WHATSAPP_TO     = os.getenv("TWILIO_WHATSAPP_TO")
MONITORING_DAYS = int(os.getenv("MONITORING_DAYS", "7"))

def check_new_emails():
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Checking emails...")
    try:
        service    = get_gmail_service()
        emails     = get_emails(
            service,
            max_results=10,
            unread_only=True,
            days=MONITORING_DAYS
        )
        new_emails = [e for e in emails if e['id'] not in processed_ids]

        if not new_emails:
            print("No new emails")
            return

        print(f"Found {len(new_emails)} new emails")
        for email in new_emails:
            result   = analyse_email(email)
            try:
                index_email(result)
            except Exception:
                pass
            notified = notify_if_important(result, whatsapp_to=WHATSAPP_TO)
            processed_ids.add(email['id'])
            status = "NOTIFIED" if notified else "skipped"
            print(
                f"  [{result['importance']['importance']}] "
                f"{email['subject'][:50]} → {status}"
            )
    except Exception as e:
        print(f"Error: {e}")

def send_daily_digest():
    print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Sending daily digest...")
    try:
        service  = get_gmail_service()
        emails   = get_emails(
            service,
            max_results=20,
            unread_only=False,
            days=MONITORING_DAYS
        )
        analysed = [analyse_email(e) for e in emails[:10]]
        digest   = format_daily_digest(analysed)
        send_whatsapp_to(digest, WHATSAPP_TO)
        print("Daily digest sent")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    print("Smart Email Analyser — Background Scheduler")
    print(f"Monitoring last {MONITORING_DAYS} day(s)")
    print("Checking every 5 minutes")
    print("Daily digest at 9:00 AM")
    print(f"WhatsApp to: {WHATSAPP_TO}")

    try:
        create_index()
    except Exception as e:
        print(f"Index note: {e}")

    check_new_emails()

    schedule.every(5).minutes.do(check_new_emails)
    schedule.every().day.at("09:00").do(send_daily_digest)

    while True:
        schedule.run_pending()
        time.sleep(30)
