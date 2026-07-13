from google import genai
from google.genai import types
from dotenv import load_dotenv
from company_research_agent import retrieve_relevant_research
import json

load_dotenv()

_genai_client = None


def get_genai_client():
    """Creates the Gemini client only on first actual use, not at import time -
    decouples importing this file (for pure functions like compute_skill_gaps)
    from needing a live API key."""
    global _genai_client
    if _genai_client is None:
        _genai_client = genai.Client()
    return _genai_client



import re

def compute_skill_gaps(jd_analysis: dict, your_skills: list[dict]) -> list[str]:
    """Set difference with word-boundary-aware normalization. Catches 'React JS'
    (JD) matching 'React' (your skill) since they're separate words, while correctly
    NOT matching 'Java' (JD) against 'JavaScript' (your skill), since 'java' isn't
    a standalone word inside 'javascript' - just a substring."""
    your_skill_names = set(s["name"].lower() for s in your_skills)
    required = set(jd_analysis["normalized_skills"])

    gaps = []
    for req in required:
        has_it = any(
            re.search(rf'\b{re.escape(skill)}\b', req) or re.search(rf'\b{re.escape(req)}\b', skill)
            for skill in your_skill_names
        )
        if not has_it:
            gaps.append(req)
    return sorted(gaps)


def call_writer(system_prompt: str, context: str) -> str:
    """One narrow LLM call, one job. Every section uses this same helper -
    what changes per section is only the prompt and the context fed in."""
    response = get_genai_client().models.generate_content(
        model="gemini-3.1-flash-lite",
        contents=context,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            max_output_tokens=400
        )
    )
    return response.text.strip()


def write_hook(matched: dict, company_name: str, jd_analysis: dict) -> str:
    company_context = "\n".join(retrieve_relevant_research(company_name, "company mission and vision"))
    prompt = f"""You are rewriting a resume "about me" hook for a specific job application.
Rewrite the ORIGINAL HOOK below to subtly connect to the COMPANY CONTEXT, in the same
first-person, factual tone. Keep it to 2-3 sentences. Do not invent facts, numbers, or
claims not present in the original hook. Match this tone: {jd_analysis['tone']}."""
    context = f"ORIGINAL HOOK:\n{matched['hook']['content']}\n\nCOMPANY CONTEXT:\n{company_context}"
    return call_writer(prompt, context)


def write_adaptability(matched: dict, jd_analysis: dict) -> str:
    prompt = f"""You are lightly adapting a resume leadership/adaptability story for a
specific job's tone. Keep the ORIGINAL STORY's facts, structure, and outcome EXACTLY as
given. You may only adjust word choice for tone - do NOT add any new specific claims,
methods, or details that aren't explicitly present in the original (for example, do not
add words like "protocols," "metrics," or "workflows" unless the original already used
them). Match this tone: {jd_analysis['tone']}. Keep it to 2-3 sentences."""
    return call_writer(prompt, matched['adaptability']['content'])


def write_intro(jd_analysis: dict, gaps: list[str], role_title: str, company_name: str) -> str:
    role_context = "\n".join(retrieve_relevant_research(company_name, f"what does the {role_title} role involve"))
    prompt = """You are writing a short connecting paragraph (2-3 sentences) for a resume,
bridging the candidate's background to this specific role. It must do two things:
1. Show clear understanding of what this role and company actually do, based on the ROLE CONTEXT given.
2. If SKILL GAPS are listed, honestly acknowledge them using a "quick to learn X" framing -
   never claim experience with a gap skill, never hide that it's a gap.
Do not invent facts. Keep it confident but honest."""
    context = f"ROLE CONTEXT:\n{role_context}\n\nSKILL GAPS:\n{', '.join(gaps) if gaps else 'None'}"
    return call_writer(prompt, context)


def write_projects(matched: dict, jd_analysis: dict) -> str:
    projects_text = "\n\n".join(
        f"Title: {p['title']}\nTech: {', '.join(p['tech_stack'])}\nDescription: {p['full_description']}"
        for p in matched['matched_projects']
    )
    prompt = f"""You are writing resume bullet points for the projects below, tailored to a
job requiring these skills: {', '.join(jd_analysis['required_skills'])}. For EACH project,
write ONE punchy bullet point (max 25 words) that mirrors the JD's language where genuinely
applicable. Do not invent metrics, numbers, or outcomes not present in the source description.
Format as a markdown list, one bullet per project, project title in bold."""
    return call_writer(prompt, projects_text)


def write_skills_line(matched: dict, jd_analysis: dict, company_name: str, role_title: str) -> dict:
    # ALL core skills kept, just reordered by relevance - never truncated.
    # Dropping a real skill because one JD didn't mention it risks looking like
    # you're hiding capability, which is worse than a slightly longer skills line.
    core_skills = [s for s in matched['reordered_skills'] if s.get('proficiency') != 'familiar']
    all_core_names = [s['name'] for s in core_skills]

    prompt = """Format a resume skills line from the pre-ranked CORE SKILLS list given
(already ordered most-to-least relevant - preserve this order exactly). Output as a
single comma-separated line, including EVERY skill given - do not omit any for length.
Do not add any skills not in the list."""
    core_line = call_writer(prompt, ", ".join(all_core_names))

    gaps = compute_skill_gaps(jd_analysis, matched['reordered_skills'])
    quick_to_learn_line = write_quick_to_learn(gaps, jd_analysis, company_name, role_title)

    return {
        "core_skills_line": core_line,
        "quick_to_learn_line": quick_to_learn_line,
        "skill_gaps": gaps
    }


def write_close(jd_analysis: dict, role_title: str, company_name: str) -> str:
    goal_context = "\n".join(retrieve_relevant_research(company_name, "company goals and challenges"))
    prompt = """You are writing a 1-2 sentence resume closing statement expressing genuine
interest in contributing to the company's stated goals/challenges below. Be specific to
what's actually in the COMPANY GOALS text - avoid generic phrases like "passionate about
technology". Do not invent facts about the company."""
    return call_writer(prompt, f"COMPANY GOALS:\n{goal_context}")


def write_quick_to_learn(gaps: list[str], jd_analysis: dict, company_name: str, role_title: str) -> str | None:
    """Writes a natural 'quick to learn' line using ONLY this specific JD's real
    skill gaps - never reuses gap-framing from a different past application, since
    what you're 'quick to learn' should always be relative to the job actually
    being applied to right now, not carried over from old resume content."""
    if not gaps:
        return None
    prompt = f"""Write ONE short resume line (max 20 words) naturally expressing
eagerness to quickly pick up the specific skills listed below, tailored to the
{role_title} role at {company_name}. Do not use generic filler like "fast learner"
alone - name the actual skills. Do not invent skills not in the list."""
    return call_writer(prompt, ", ".join(gaps))


def write_experience_bullets(matched: dict, jd_analysis: dict) -> list[str]:
    exp = matched['experience'][0]
    bullets_text = "\n".join(exp['raw_bullets'])
    prompt = f"""Lightly reword these resume experience bullets to naturally echo
relevant terms from this JD where genuinely applicable: {', '.join(jd_analysis['required_skills'])}.
Do NOT invent new achievements, metrics, or responsibilities - only adjust word choice.
Keep the same number of bullets. One rewritten bullet per line, no bullet symbols or numbering."""
    result = call_writer(prompt, bullets_text)
    return [line.strip("-* ").strip() for line in result.split("\n") if line.strip()]


def write_resume(matched: dict, jd_analysis: dict, company_name: str, role_title: str) -> dict:
    skills_data = write_skills_line(matched, jd_analysis, company_name, role_title)

    return {
        "hook": write_hook(matched, company_name, jd_analysis),
        "adaptability": write_adaptability(matched, jd_analysis),
        "intro": write_intro(jd_analysis, skills_data["skill_gaps"], role_title, company_name),
        "experience_bullets": write_experience_bullets(matched, jd_analysis),
        "projects": write_projects(matched, jd_analysis),
        "core_skills_line": skills_data["core_skills_line"],
        "quick_to_learn_line": skills_data["quick_to_learn_line"],
        "skill_gaps": skills_data["skill_gaps"],
        "gap": None,
        "close": write_close(jd_analysis, role_title, company_name),
    }


if __name__ == "__main__":
    with open("data/matched_data.json") as f:
        matched = json.load(f)
    with open("data/jd_analysis.json") as f:
        jd_analysis = json.load(f)

    resume_sections = write_resume(matched, jd_analysis, "Yardstick", "Software Engineer Intern")

    with open("data/written_resume.json", "w") as f:
        json.dump(resume_sections, f, indent=2)

    for section, content in resume_sections.items():
        print(f"\n=== {section.upper()} ===")
        print(content)              