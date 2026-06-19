import os
from twilio.rest import Client
from dotenv import load_dotenv

load_dotenv()

def send_whatsapp_to(message, to_number):
    """Send WhatsApp to any number"""
    try:
        client = Client(
            os.getenv("TWILIO_ACCOUNT_SID"),
            os.getenv("TWILIO_AUTH_TOKEN")
        )
        msg = client.messages.create(
            from_=os.getenv("TWILIO_WHATSAPP_FROM"),
            to=to_number,
            body=message
        )
        print(f"WhatsApp sent to {to_number}: {msg.sid}")
        return True
    except Exception as e:
        print(f"WhatsApp error: {e}")
        return False

def send_whatsapp(message):
    """Send WhatsApp to default number from .env"""
    to_number = os.getenv("TWILIO_WHATSAPP_TO")
    return send_whatsapp_to(message, to_number)

def format_urgent_notification(email_result):
    importance = email_result['importance']['importance']
    emoji = "🔴" if importance == "URGENT" else "🟡"
    message = f"""{emoji} {importance} EMAIL ALERT

From:      {email_result['sender']}
Subject:   {email_result['subject']}
Summary:   {email_result['summary']}
Sentiment: {email_result['sentiment']['sentiment'].capitalize()}
Action:    {email_result['importance']['action']}"""
    return message

def format_daily_digest(analysed_emails):
    urgent    = [e for e in analysed_emails if e['importance']['importance'] == 'URGENT']
    important = [e for e in analysed_emails if e['importance']['importance'] == 'IMPORTANT']
    normal    = [e for e in analysed_emails if e['importance']['importance'] == 'NORMAL']
    spam      = [e for e in analysed_emails if e['importance']['importance'] == 'SPAM']

    message = f"""📧 Daily Email Summary

Total:      {len(analysed_emails)} emails
🔴 Urgent:    {len(urgent)}
🟡 Important: {len(important)}
🟢 Normal:    {len(normal)}
⚪ Spam:      {len(spam)}"""

    if urgent:
        message += "\n\n🔴 URGENT:"
        for e in urgent[:3]:
            message += f"\n• {e['subject'][:50]}"

    if important:
        message += "\n\n🟡 IMPORTANT:"
        for e in important[:3]:
            message += f"\n• {e['subject'][:50]}"

    return message

def notify_if_important(email_result, whatsapp_to=None):
    """Send WhatsApp if email is URGENT or IMPORTANT"""
    importance = email_result['importance']['importance']
    if importance in ['URGENT', 'IMPORTANT']:
        message   = format_urgent_notification(email_result)
        to_number = whatsapp_to or os.getenv("TWILIO_WHATSAPP_TO")
        send_whatsapp_to(message, to_number)
        return True
    return False

if __name__ == "__main__":
    test = {
        'subject':   'Interview - Software Engineer at Google',
        'sender':    'recruiter@google.com',
        'summary':   'Google invited you for a Software Engineer interview on June 23rd at 2pm.',
        'sentiment': {'sentiment': 'positive'},
        'importance': {
            'importance': 'URGENT',
            'reason':     'Job interview requiring confirmation',
            'action':     'Confirm attendance before Friday'
        }
    }
    message = format_urgent_notification(test)
    print("Test notification:")
    print(message)
    print("\nSending WhatsApp...")
    send_whatsapp(message)
