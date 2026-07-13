from google import genai
from google.genai import types
from dotenv import load_dotenv
import json

load_dotenv()
client = genai.Client()

JD_ANALYZER_PROMPT = """You are a job description analyzer for a resume-tailoring pipeline.
Extract structured signals from the job description. Return ONLY valid JSON —
no preamble, no markdown fences, no explanation.

{
  "required_skills": ["Python", "Docker", "SQL"],
  "seniority": "intern | entry | mid | senior",
  "tone": "formal | casual | technical | mission-driven",
  "company_signals": ["short phrases describing culture/domain cues, e.g. 'fast iteration', 'safety-critical'"],
  "top_keywords": ["top 5 recurring technical or domain terms in the JD"]
}

Rules:
- List required_skills as they'd naturally be named (title-case common tech terms).
- Only include skills actually stated or clearly implied as required/preferred, not skills you assume are relevant.
- Keep company_signals to 2-4 short phrases, not full sentences.
"""

# Deterministic synonym map: common JD phrasing -> your database's canonical skill tags.
# Deliberately NOT an LLM call - cheap, fast, fully predictable, easy to extend by hand.
SKILL_SYNONYMS = {
    "containerization": "docker",
    "container orchestration": "kubernetes",
    "computer vision": "cv",
    "ml": "machine learning",
    "deep learning": "deep learning",
    "version control": "git",
    "ci/cd pipelines": "ci/cd",
    "rest apis": "fastapi",
    "restful apis": "fastapi",
    "sql databases": "dbms",
}

def normalize_skill(skill: str) -> str:
    key = skill.strip().lower()
    return SKILL_SYNONYMS.get(key, key)

def analyze_jd(jd_text: str) -> dict:
    response = client.models.generate_content(
        model="gemini-3.1-flash-lite",
        contents=jd_text,
        config=types.GenerateContentConfig(
            system_instruction=JD_ANALYZER_PROMPT,
            max_output_tokens=1000
        )
    )
    raw = response.text.strip()
    raw = raw.replace("```json", "").replace("```", "").strip()
    result = json.loads(raw)

    # Add a normalized version alongside the raw extraction, so Agent 2
    # can match against your tags without losing the original JD wording.
    result["normalized_skills"] = [normalize_skill(s) for s in result["required_skills"]]
    return result

if __name__ == "__main__":
    with open("data/job_descriptions/sample_jd.txt") as f:
        jd_text = f.read()

    analysis = analyze_jd(jd_text)

    with open("data/jd_analysis.json", "w") as f:
        json.dump(analysis, f, indent=2)

    print(json.dumps(analysis, indent=2))
    print("\n--- Saved to data/jd_analysis.json ---")