import json
import psycopg2
import psycopg2.extras
from dotenv import load_dotenv
import os

load_dotenv()

def get_connection():
    return psycopg2.connect(
        dbname=os.getenv("POSTGRES_DB"),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        host=os.getenv("POSTGRES_HOST"),
        cursor_factory=psycopg2.extras.RealDictCursor  # rows come back as dicts, not tuples
    )

def overlap_score(item_tags: list, jd_terms: set) -> int:
    """Counts how many of an item's tags appear in the JD's extracted terms.
    Plain set intersection - no fuzzy matching, fully deterministic and explainable."""
    return len(set(t.lower() for t in item_tags) & jd_terms)

def match_projects(cur, jd_terms: set, top_n: int = 3):
    cur.execute("SELECT * FROM projects")
    projects = cur.fetchall()
    scored = [(overlap_score(p["tags"], jd_terms), p) for p in projects]
    scored.sort(key=lambda x: x[0], reverse=True)
    return [p for score, p in scored[:top_n]]

def skill_score(skill: dict, jd_analysis: dict) -> int:
    """Weighted score: an exact match against the JD's explicit required_skills
    counts far more than a generic shared tag, since a literal requirement match
    is a much stronger signal than two things both being loosely 'ai'-flavored."""
    name_lower = skill["name"].lower()
    required = set(s.lower() for s in jd_analysis["normalized_skills"])
    tags = set(t.lower() for t in skill["tags"])
    keywords = set(k.lower() for k in jd_analysis.get("top_keywords", []))

    score = 0
    if name_lower in required:
        score += 10          # exact JD requirement match - strongest signal
    score += len(tags & keywords)  # generic theme overlap - weak signal, small weight
    return score

def reorder_skills(cur, jd_analysis: dict):
    cur.execute("SELECT * FROM skills")
    skills = cur.fetchall()
    scored = [(skill_score(s, jd_analysis), s) for s in skills]
    scored.sort(key=lambda x: x[0], reverse=True)
    return [s for score, s in scored]

def get_experience(cur):
    cur.execute("SELECT * FROM experience ORDER BY display_order")
    return cur.fetchall()

def pick_narrative(cur, section: str, jd_terms: set):
    cur.execute("SELECT * FROM narrative_bank WHERE section = %s", (section,))
    entries = cur.fetchall()
    if not entries:
        return None
    scored = [(overlap_score(e["tags"], jd_terms), e) for e in entries]
    scored.sort(key=lambda x: x[0], reverse=True)
    return scored[0][1]  # best match; ties go to whichever Postgres returned first

def run_matcher(jd_analysis: dict) -> dict:
    # Combine normalized skills + top keywords into one term set for broad matching
    jd_terms = set(s.lower() for s in jd_analysis["normalized_skills"])
    jd_terms |= set(k.lower() for k in jd_analysis.get("top_keywords", []))

    conn = get_connection()
    cur = conn.cursor()

    result = {
        "matched_projects": match_projects(cur, jd_terms),
        "reordered_skills": reorder_skills(cur, jd_analysis),
        "experience": get_experience(cur),
        "hook": pick_narrative(cur, "hook", jd_terms),
        "adaptability": pick_narrative(cur, "adaptability", jd_terms),
    }

    cur.close()
    conn.close()
    return result

if __name__ == "__main__":
    with open("data/jd_analysis.json") as f:
        jd_analysis = json.load(f)

    matched = run_matcher(jd_analysis)

    with open("data/matched_data.json", "w") as f:
        json.dump(matched, f, indent=2, default=str)  # default=str handles datetime fields

    print(f"Top projects: {[p['title'] for p in matched['matched_projects']]}")
    print(f"Top 5 reordered skills: {[s['name'] for s in matched['reordered_skills'][:5]]}")
    print(f"Selected adaptability story: {matched['adaptability']['content'][:80]}...")
    print("\n--- Full match saved to data/matched_data.json ---")