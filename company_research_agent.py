from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from google import genai
from google.genai import types
from dotenv import load_dotenv
import psycopg2
import psycopg2.extras
from pgvector.psycopg2 import register_vector
import asyncio
import os
from pgvector import Vector

load_dotenv()

_genai_client = None

def get_genai_client():
    """Creates the Gemini client only on first actual use, not at import time.
    This decouples importing this file (e.g. for pure functions like chunk_text)
    from needing a live API key - a real fix for the exact bug where GitHub
    Actions failed just importing the module for unrelated pure-function tests."""
    global _genai_client
    if _genai_client is None:
        _genai_client = genai.Client()
    return _genai_client


TAVILY_MCP_URL = f"https://mcp.tavily.com/mcp/?tavilyApiKey={os.getenv('TAVILY_API_KEY')}"


def get_connection():
    conn = psycopg2.connect(
        dbname=os.getenv("POSTGRES_DB"),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        host=os.getenv("POSTGRES_HOST"),
        cursor_factory=psycopg2.extras.RealDictCursor
    )
    register_vector(conn)  # teaches psycopg2 how to send/receive VECTOR values
    return conn


async def research_company(company_name: str, role_title: str) -> str:
    """Calls Tavily's tavily_research tool via MCP - synthesizes across
    multiple sources into one coherent answer, rather than raw search snippets."""
    query = (
        f"What is {company_name}'s mission, product focus, and recent work? "
        f"What does the {role_title} role likely involve day-to-day at this company?"
    )
    async with streamablehttp_client(TAVILY_MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool("tavily_research", {"input": query})
            # MCP tool results come back as a list of content blocks; we want the text
            return "\n".join(block.text for block in result.content if hasattr(block, "text"))


def chunk_text(text: str, max_chars: int = 500) -> list[str]:
    """Splits text into chunks for embedding. Tries paragraph boundaries first
    (splitting on blank lines or markdown headers), then falls back to hard
    character-based splitting for any paragraph that's still too long on its own -
    guarantees no chunk exceeds max_chars regardless of the source's formatting."""
    import re

    # Split on blank lines OR markdown headers (## Something) - handles both
    # loosely-formatted prose and structured markdown research output
    rough_pieces = re.split(r'\n\s*\n|\n(?=#{1,3}\s)', text)
    rough_pieces = [p.strip() for p in rough_pieces if p.strip()]

    chunks = []
    for piece in rough_pieces:
        if len(piece) <= max_chars:
            chunks.append(piece)
        else:
            # Hard fallback: split oversized pieces into max_chars-sized slices
            for i in range(0, len(piece), max_chars):
                chunks.append(piece[i:i + max_chars].strip())

    return chunks


def embed_chunk(text: str) -> list[float]:
    response = get_genai_client().models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config=types.EmbedContentConfig(output_dimensionality=768)
    )
    return response.embeddings[0].values


def store_research(company_name: str, chunks: list[str]):
    conn = get_connection()
    cur = conn.cursor()
    for chunk in chunks:
        embedding = embed_chunk(chunk)
        cur.execute(
            """INSERT INTO company_research (company_name, chunk_content, embedding)
               VALUES (%s, %s, %s)""",
            (company_name, chunk, Vector(embedding))
        )
    conn.commit()
    cur.close()
    conn.close()
    print(f"Stored {len(chunks)} research chunks for {company_name}.")


def retrieve_relevant_research(company_name: str, question: str, top_n: int = 3) -> list[str]:
    question_embedding = embed_chunk(question)
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """SELECT chunk_content FROM company_research
           WHERE company_name = %s
           ORDER BY embedding <=> %s
           LIMIT %s""",
        (company_name, Vector(question_embedding), top_n)
    )
    results = [row["chunk_content"] for row in cur.fetchall()]
    cur.close()
    conn.close()
    return results


async def run_research_pipeline(company_name: str, role_title: str):
    raw_research = await research_company(company_name, role_title)
    chunks = chunk_text(raw_research)
    store_research(company_name, chunks)


if __name__ == "__main__":
    asyncio.run(run_research_pipeline("Yardstick", "Software Engineer Intern"))

    print("\n--- Testing retrieval ---")
    relevant = retrieve_relevant_research("Yardstick", "What does the company value and focus on?")
    for chunk in relevant:
        print(f"\n{chunk[:200]}...")