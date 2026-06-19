import os
import base64
import pickle
from datetime import datetime, timedelta
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from dotenv import load_dotenv

load_dotenv()

SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']

def get_gmail_service():
    creds = None
    if os.path.exists('token.pickle'):
        with open('token.pickle', 'rb') as token:
            creds = pickle.load(token)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                'credentials.json', SCOPES
            )
            creds = flow.run_local_server(port=0)
        with open('token.pickle', 'wb') as token:
            pickle.dump(creds, token)
    service = build('gmail', 'v1', credentials=creds)
    print("Gmail connected successfully")
    return service

def get_emails(service, max_results=10, unread_only=False, days=7):
    # Build query with date filter
    after_date = (datetime.now() - timedelta(days=days)).strftime('%Y/%m/%d')
    query = f"after:{after_date}"
    if unread_only:
        query += " is:unread"

    print(f"Fetching emails: {query}")

    results = service.users().messages().list(
        userId='me',
        q=query,
        maxResults=max_results
    ).execute()

    messages = results.get('messages', [])
    if not messages:
        print("No emails found")
        return []

    emails = []
    for msg in messages:
        email_data = get_email_detail(service, msg['id'])
        if email_data:
            emails.append(email_data)

    print(f"Fetched {len(emails)} emails from last {days} day(s)")
    return emails

def get_email_detail(service, msg_id):
    try:
        msg = service.users().messages().get(
            userId='me',
            id=msg_id,
            format='full'
        ).execute()
        headers = msg['payload']['headers']
        subject = sender = date = ""
        for header in headers:
            if header['name'] == 'Subject':
                subject = header['value']
            elif header['name'] == 'From':
                sender = header['value']
            elif header['name'] == 'Date':
                date = header['value']
        body = extract_body(msg['payload'])
        return {
            'id':      msg_id,
            'subject': subject,
            'sender':  sender,
            'date':    date,
            'body':    body[:2000],
            'snippet': msg.get('snippet', '')
        }
    except Exception as e:
        print(f"Error reading email {msg_id}: {e}")
        return None

def extract_body(payload):
    body = ""
    if 'parts' in payload:
        for part in payload['parts']:
            if part['mimeType'] == 'text/plain':
                data = part['body'].get('data', '')
                if data:
                    body = base64.urlsafe_b64decode(
                        data
                    ).decode('utf-8', errors='ignore')
                    break
            elif part['mimeType'] == 'text/html':
                data = part['body'].get('data', '')
                if data:
                    body = base64.urlsafe_b64decode(
                        data
                    ).decode('utf-8', errors='ignore')
    else:
        data = payload.get('body', {}).get('data', '')
        if data:
            body = base64.urlsafe_b64decode(
                data
            ).decode('utf-8', errors='ignore')
    return body

if __name__ == "__main__":
    service = get_gmail_service()
    emails  = get_emails(service, max_results=5, days=7)
    for email in emails:
        print(f"\nFrom:    {email['sender']}")
        print(f"Subject: {email['subject']}")
        print(f"Date:    {email['date']}")
