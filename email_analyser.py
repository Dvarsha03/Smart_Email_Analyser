import os
from azure.ai.textanalytics import TextAnalyticsClient
from azure.core.credentials import AzureKeyCredential
from openai import AzureOpenAI
from dotenv import load_dotenv

load_dotenv()

def get_language_client():
    return TextAnalyticsClient(
        endpoint=os.getenv("LANGUAGE_ENDPOINT"),
        credential=AzureKeyCredential(os.getenv("LANGUAGE_KEY"))
    )

def get_openai_client():
    return AzureOpenAI(
        azure_endpoint=os.getenv("OPENAI_ENDPOINT"),
        api_key=os.getenv("OPENAI_KEY"),
        api_version="2024-02-01"
    )

def analyse_sentiment(text):
    client = get_language_client()
    try:
        response = client.analyze_sentiment(
            documents=[{"id": "1", "text": text[:5000]}]
        )
        result = response[0]
        return {
            "sentiment": result.sentiment,
            "positive":  round(result.confidence_scores.positive, 3),
            "neutral":   round(result.confidence_scores.neutral, 3),
            "negative":  round(result.confidence_scores.negative, 3)
        }
    except Exception as e:
        print(f"Sentiment error: {e}")
        return {"sentiment": "unknown", "positive": 0, "neutral": 0, "negative": 0}

def extract_key_phrases(text):
    client = get_language_client()
    try:
        response = client.extract_key_phrases(
            documents=[{"id": "1", "text": text[:5000]}]
        )
        return response[0].key_phrases
    except Exception as e:
        print(f"Key phrase error: {e}")
        return []

def extract_entities(text):
    client = get_language_client()
    try:
        response = client.recognize_entities(
            documents=[{"id": "1", "text": text[:5000]}]
        )
        entities = []
        for entity in response[0].entities:
            entities.append({
                "text":       entity.text,
                "category":   entity.category,
                "confidence": round(entity.confidence_score, 3)
            })
        return entities
    except Exception as e:
        print(f"NER error: {e}")
        return []

def detect_language(text):
    client = get_language_client()
    try:
        response = client.detect_language(
            documents=[{"id": "1", "text": text[:1000]}]
        )
        lang = response[0].primary_language
        return {
            "language":   lang.name,
            "code":       lang.iso6391_name,
            "confidence": round(lang.confidence_score, 3)
        }
    except Exception as e:
        print(f"Language error: {e}")
        return {"language": "unknown", "code": "unknown", "confidence": 0}

def summarize_email(text):
    client = get_openai_client()
    try:
        response = client.chat.completions.create(
            model=os.getenv("OPENAI_GPT_DEPLOYMENT"),
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an email assistant. "
                        "Summarize the email in exactly 2-3 sentences. "
                        "Be clear and concise. Focus on the main point and any action needed."
                    )
                },
                {
                    "role": "user",
                    "content": f"Summarize this email:\n\n{text[:3000]}"
                }
            ],
            max_tokens=150,
            temperature=0.3
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"Summarization error: {e}")
        return "Could not summarize"

def detect_importance(subject, sender, summary, body):
    client = get_openai_client()
    try:
        prompt = f"""
You are an email importance classifier. Be strict and accurate.

Email details:
- Subject: {subject}
- Sender:  {sender}
- Summary: {summary}
- Body preview: {body[:500]}

Classification rules:
URGENT — classify as URGENT if ANY of these are true:
  - Contains words: interview, job offer, offer letter, application, 
    hired, selected, deadline today, payment overdue, emergency,
    urgent, immediate, ASAP, expire, expiring, final notice
  - Email from: recruiter, HR, hiring, careers, noreply from job sites

IMPORTANT — classify as IMPORTANT if ANY of these are true:
  - Contains: meeting, invoice, assignment, exam, result, grade,
    approval needed, action required, confirmation needed,
    schedule, booking, reservation, contract, legal

SPAM — classify as SPAM only if ALL of these:
  - Clearly promotional with no personal relevance
  - Contains 3 or more of: unsubscribe, discount, offer, sale, 
    limited time, click here, buy now, free, winner, prize
  - Not from a known contact or company you interact with

NORMAL — everything else

IMPORTANT: When in doubt between URGENT and IMPORTANT, choose URGENT.
Never classify interview or job emails as NORMAL or SPAM.

Respond in EXACTLY this format with no extra text:
IMPORTANCE: <URGENT or IMPORTANT or NORMAL or SPAM>
REASON: <one sentence explaining why>
ACTION: <one specific action the person should take>
"""
        response = client.chat.completions.create(
            model=os.getenv("OPENAI_GPT_DEPLOYMENT"),
            messages=[
                {
                    "role": "system",
                    "content": "You are a strict email importance classifier. Follow the rules exactly."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            max_tokens=150,
            temperature=0.1
        )
        result_text = response.choices[0].message.content.strip()
        lines      = result_text.split('\n')
        importance = "NORMAL"
        reason     = ""
        action     = ""
        for line in lines:
            line = line.strip()
            if line.startswith("IMPORTANCE:"):
                importance = line.replace("IMPORTANCE:", "").strip()
            elif line.startswith("REASON:"):
                reason = line.replace("REASON:", "").strip()
            elif line.startswith("ACTION:"):
                action = line.replace("ACTION:", "").strip()

        # Safety check — interview keywords override AI
        text_lower = f"{subject} {body}".lower()
        interview_keywords = [
            'interview', 'job offer', 'offer letter', 'hired',
            'selected for', 'application', 'recruiter', 'hiring'
        ]
        for kw in interview_keywords:
            if kw in text_lower:
                importance = "URGENT"
                reason     = reason or f"Email contains '{kw}' — job-related and time-sensitive"
                action     = action or "Read immediately and respond if needed"
                break

        return {
            "importance": importance,
            "reason":     reason,
            "action":     action
        }
    except Exception as e:
        print(f"Importance error: {e}")
        return {
            "importance": "NORMAL",
            "reason":     "Could not analyse",
            "action":     "Check manually"
        }

def analyse_email(email):
    print(f"Analysing: {email['subject']}")
    text        = f"{email['subject']} {email['body']}"
    sentiment   = analyse_sentiment(text)
    key_phrases = extract_key_phrases(text)
    entities    = extract_entities(text)
    language    = detect_language(text)
    summary     = summarize_email(text)
    importance  = detect_importance(
        email['subject'],
        email['sender'],
        summary,
        email['body']
    )

    print(f"  [{importance['importance']}] {email['subject'][:50]}")

    return {
        "id":          email['id'],
        "subject":     email['subject'],
        "sender":      email['sender'],
        "date":        email['date'],
        "body":        email.get('body', ''),
        "summary":     summary,
        "sentiment":   sentiment,
        "key_phrases": key_phrases,
        "entities":    entities,
        "language":    language,
        "importance":  importance
    }

if __name__ == "__main__":
    sample = {
        "id":      "test001",
        "subject": "Interview invitation - Software Engineer at Google",
        "sender":  "recruiter@google.com",
        "date":    "2026-06-17",
        "body": (
            "Dear Varsha, We are pleased to invite you for an interview "
            "for the Software Engineer position at Google. "
            "The interview is scheduled for Monday 23rd June at 2pm via Zoom. "
            "Please confirm your attendance by Friday. "
            "Best regards, Google Recruiting Team"
        )
    }
    result = analyse_email(sample)
    print("\n===== EMAIL ANALYSIS =====")
    print(f"Summary:    {result['summary']}")
    print(f"Sentiment:  {result['sentiment']['sentiment']}")
    print(f"Importance: {result['importance']['importance']}")
    print(f"Reason:     {result['importance']['reason']}")
    print(f"Action:     {result['importance']['action']}")
