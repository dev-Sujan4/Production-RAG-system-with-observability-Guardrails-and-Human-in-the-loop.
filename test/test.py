import os
import httpx
from dotenv import load_dotenv
from pinecone import Pinecone

load_dotenv()

# Test 1: Pinecone embeddings
client = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
embedding_response = client.inference.embed(
    model=os.environ["PINECONE_EMBED_MODEL"],
    inputs=["Hello Amazon Bedrock"],
    parameters={"input_type": "passage", "dimension": 1024},
)

print("Embedding dimension:", len(embedding_response[0]["values"]))

# Test 2: Groq chat
chat_response = httpx.post(
    "https://api.groq.com/openai/v1/chat/completions",
    headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"},
    json={
        "model": os.environ["GROQ_CHAT_MODEL"],
        "messages": [{"role": "user", "content": "Explain RAG in one sentence."}],
        "max_completion_tokens": 200,
        "reasoning_effort": "low",
    },
    timeout=30,
)
chat_response.raise_for_status()

print(
    "Groq Response:",
    chat_response.json()["choices"][0]["message"]["content"]
)