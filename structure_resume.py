from google import genai
from google.genai import types
import json
from extract_text import extract_raw_text

client = genai.Client()

STRUCTURING_PROMPT = """You are extracting structured resume data from raw resume text.
Return ONLY valid JSON matching this exact schema — no preamble, no markdown fences.

{
  "narrative": {
    "hook": [{"content": "string", "tags": ["lowercase", "tags"]}],
    "adaptability": [{"content": "string", "tags": ["lowercase", "tags"]}],
    "gap": [],
    "close": []
  },
  "experience": [
    {
      "company": "string",
      "role": "string",
      "date_range": "string",
      "raw_bullets": ["each bullet point as a separate string"],
      "tags": ["lowercase", "keyword", "tags", "for", "this", "role"]
    }
  ],
  "skills": [
    {
      "name": "single skill name, e.g. Python",
      "category": "one of: ml | backend | frontend | data | tools | soft",
      "proficiency": "'familiar' if source says 'familiarity with X' or 'quick to learn X', else null",
      "tags": ["lowercase tags"]
    }
  ],
  "projects": [
    {
      "title": "string",
      "project_type": "project",
      "tech_stack": ["tech", "used"],
      "impact_stat": "the quantified outcome if stated, else null",
      "one_liner": "a short single-sentence version",
      "full_description": "the fuller description as given",
      "tags": ["lowercase", "tags"],
      "date_range": "string or null"
    }
  ]
}

CRITICAL EXHAUSTIVENESS RULES — read the entire source text section by section before answering:
1. The SKILLS section is organized into sub-categories (e.g. "Data & Analytics:", "Programming & Tools:", "Core CS:", "AI/ML:", "Web & DevOps:"). Process every single sub-category, every comma-separated item becomes its own skill object. Do not stop partway.
2. For "narrative.hook": if a SUMMARY section exists, create ONE entry from it. If no summary exists, leave the list empty.
3. For "narrative.adaptability": look at LEADERSHIP, COMMUNITY, ACTIVITIES, or similar sections. Create ONE SEPARATE entry for EACH distinct role or activity listed there (e.g. if there are 4 leadership/activity lines, produce 4 separate entries, not 1). Rewrite each into a short STAR-style paragraph (Situation, Task, Action, Result) in first person where the source gives enough detail to do so; otherwise keep it close to the original wording. Tag each entry with 2-3 lowercase keywords describing the type of skill it demonstrates (e.g. "leadership", "public-speaking", "team-coordination", "creative-direction").
4. Before finalizing, re-count: does your skills array cover every item in every sub-category? Does your adaptability array have one entry per distinct leadership/activity line in the source? If not, go back and add what's missing.
5. Do not invent facts, numbers, or skills not present in the source text. Only narrative entries may be lightly rewritten into STAR structure — everything else should stay close to the source wording.
6. Leave narrative.gap and narrative.close as empty lists — those aren't derivable from a standard resume.
"""

def structure_resume(raw_text: str) -> dict:
    response = client.models.generate_content(
        model="gemini-3.1-flash-lite",
        contents=raw_text,
        config=types.GenerateContentConfig(
            system_instruction=STRUCTURING_PROMPT,
            max_output_tokens=8000
        )
    )
    raw = response.text.strip()
    raw = raw.replace("```json", "").replace("```", "").strip()
    return json.loads(raw)

if __name__ == "__main__":
    text = extract_raw_text("data/raw_resumes/master_resume.docx")
    structured = structure_resume(text)

    with open("data/structured_resume.json", "w") as f:
        json.dump(structured, f, indent=2)

    print(json.dumps(structured, indent=2))
    print(f"\n--- Saved to data/structured_resume.json for review ---")
