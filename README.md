# Smart Email Analyser

An intelligent email monitoring application that reads your Gmail,
analyses emails using Azure AI, and sends WhatsApp notifications
for important emails.

## Features

- Reads your Gmail automatically (configurable days)
- Summarizes each email using Azure OpenAI
- Detects sentiment using Azure AI Language
- Classifies importance: URGENT / IMPORTANT / NORMAL / SPAM
- Sends instant WhatsApp alert for URGENT and IMPORTANT emails
- Daily digest every morning via WhatsApp
- Search past emails using RAG (Azure AI Search + OpenAI)
- Ask AI questions about your emails

## Azure Services used

- Azure AI Language — sentiment, NER, key phrases, language detection
- Azure OpenAI — summarization, importance classification, RAG answers
- Azure AI Search — vector search, hybrid search, email indexing

## Other services

- Gmail API — read emails
- Twilio — WhatsApp notifications

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# Fill in your credentials in .env
streamlit run app.py
```

## How to use

1. Enter your WhatsApp number in sidebar
2. Choose how many days to monitor (1, 3, 7, 14, 30)
3. Click Connect Gmail → sign in
4. Click Fetch and analyse emails
5. Important emails → WhatsApp sent automatically
6. Search emails using RAG in Search tab
7. Send daily digest from Daily Digest tab

## Files

| File | Purpose |
|------|---------|
| app.py | Streamlit dashboard |
| gmail_reader.py | Gmail API integration |
| email_analyser.py | Azure AI analysis |
| rag_pipeline.py | Azure AI Search RAG |
| notifier.py | Twilio WhatsApp |
| scheduler.py | Background email monitoring |
| .env.example | Credentials template |
