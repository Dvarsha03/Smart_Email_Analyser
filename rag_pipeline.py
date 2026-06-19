import os
import json
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex, SearchField, SearchFieldDataType,
    SimpleField, SearchableField,
    VectorSearch, HnswAlgorithmConfiguration, VectorSearchProfile,
    SemanticConfiguration, SemanticSearch, SemanticPrioritizedFields,
    SemanticField
)
from azure.search.documents.models import VectorizedQuery
from azure.core.credentials import AzureKeyCredential
from openai import AzureOpenAI
from dotenv import load_dotenv

load_dotenv()

SEARCH_ENDPOINT = os.getenv("SEARCH_ENDPOINT")
SEARCH_KEY      = os.getenv("SEARCH_KEY")
INDEX_NAME      = os.getenv("SEARCH_INDEX", "emails-index")

def get_embedding(text):
    client = AzureOpenAI(
        azure_endpoint=os.getenv("OPENAI_ENDPOINT"),
        api_key=os.getenv("OPENAI_KEY"),
        api_version="2024-02-01"
    )
    response = client.embeddings.create(
        input=text[:8000],
        model=os.getenv("OPENAI_EMBEDDING_DEPLOYMENT")
    )
    return response.data[0].embedding

def create_index():
    client = SearchIndexClient(
        SEARCH_ENDPOINT,
        AzureKeyCredential(SEARCH_KEY)
    )
    fields = [
        SimpleField(name="id", type=SearchFieldDataType.String, key=True),
        SearchableField(name="subject", type=SearchFieldDataType.String),
        SearchableField(name="sender", type=SearchFieldDataType.String),
        SearchableField(name="date", type=SearchFieldDataType.String),
        SearchableField(name="summary", type=SearchFieldDataType.String),
        SearchableField(name="body", type=SearchFieldDataType.String),
        SimpleField(name="importance", type=SearchFieldDataType.String, filterable=True),
        SimpleField(name="sentiment", type=SearchFieldDataType.String, filterable=True),
        SearchField(
            name="content_vector",
            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
            searchable=True,
            vector_search_dimensions=1536,
            vector_search_profile_name="hnsw-profile"
        )
    ]
    vector_search = VectorSearch(
        algorithms=[HnswAlgorithmConfiguration(name="hnsw-algo")],
        profiles=[VectorSearchProfile(name="hnsw-profile", algorithm_configuration_name="hnsw-algo")]
    )
    semantic_config = SemanticConfiguration(
        name="semantic-config",
        prioritized_fields=SemanticPrioritizedFields(
            title_field=SemanticField(field_name="subject"),
            content_fields=[SemanticField(field_name="summary"), SemanticField(field_name="body")]
        )
    )
    index = SearchIndex(
        name=INDEX_NAME,
        fields=fields,
        vector_search=vector_search,
        semantic_search=SemanticSearch(configurations=[semantic_config])
    )
    result = client.create_or_update_index(index)
    print(f"Index '{result.name}' created successfully")

def index_email(analysed_email):
    client = SearchClient(
        SEARCH_ENDPOINT,
        INDEX_NAME,
        AzureKeyCredential(SEARCH_KEY)
    )
    text_to_embed = f"{analysed_email['subject']} {analysed_email['summary']}"
    document = {
        "id":             analysed_email['id'],
        "subject":        analysed_email['subject'],
        "sender":         analysed_email['sender'],
        "date":           analysed_email['date'],
        "summary":        analysed_email['summary'],
        "body":           analysed_email.get('body', ''),
        "importance":     analysed_email['importance']['importance'],
        "sentiment":      analysed_email['sentiment']['sentiment'],
        "content_vector": get_embedding(text_to_embed)
    }
    result = client.upload_documents(documents=[document])
    print(f"Indexed email: {analysed_email['subject']}")
    return result

def search_emails(query, top=5):
    client = SearchClient(
        SEARCH_ENDPOINT,
        INDEX_NAME,
        AzureKeyCredential(SEARCH_KEY)
    )
    query_vector = get_embedding(query)
    vector_query = VectorizedQuery(
        vector=query_vector,
        k_nearest_neighbors=top,
        fields="content_vector"
    )
    results = client.search(
        search_text=query,
        vector_queries=[vector_query],
        select=["id", "subject", "sender", "date", "summary", "importance", "sentiment"],
        top=top
    )
    emails = []
    for r in results:
        emails.append({
            "id":         r["id"],
            "subject":    r["subject"],
            "sender":     r["sender"],
            "date":       r["date"],
            "summary":    r["summary"],
            "importance": r["importance"],
            "sentiment":  r["sentiment"],
            "score":      r["@search.score"]
        })
    return emails

def answer_question(question, context_emails):
    client = AzureOpenAI(
        azure_endpoint=os.getenv("OPENAI_ENDPOINT"),
        api_key=os.getenv("OPENAI_KEY"),
        api_version="2024-02-01"
    )
    context = "\n\n".join([
        f"Email {i+1}:\nFrom: {e['sender']}\nSubject: {e['subject']}\nSummary: {e['summary']}"
        for i, e in enumerate(context_emails)
    ])
    response = client.chat.completions.create(
        model=os.getenv("OPENAI_GPT_DEPLOYMENT"),
        messages=[
            {
                "role": "system",
                "content": (
                    "You are an email assistant. Answer questions about emails "
                    "using only the provided email context. Be concise and helpful."
                )
            },
            {
                "role": "user",
                "content": f"Context emails:\n{context}\n\nQuestion: {question}"
            }
        ],
        max_tokens=300,
        temperature=0.3
    )
    return response.choices[0].message.content.strip()

if __name__ == "__main__":
    print("Creating search index...")
    create_index()
    print("RAG pipeline ready")
