import docx
import re
import json
import shutil


def replace_paragraph_text(paragraph, new_text):
    if not paragraph.runs:
        paragraph.add_run(new_text)
        return
    paragraph.runs[0].text = new_text
    for run in paragraph.runs[1:]:
        run.text = ""


def delete_paragraph(paragraph):
    """Physically removes a paragraph from the document - used to clear out
    original skill-category lines we're replacing with fewer, tailored lines."""
    p = paragraph._element
    p.getparent().remove(p)


def find_section_paragraph(doc, heading_text, offset=1):
    for i, para in enumerate(doc.paragraphs):
        if para.text.strip().upper() == heading_text.upper():
            return doc.paragraphs[i + offset]
    return None


def parse_project_bullets(projects_markdown: str) -> dict:
    pattern = r"\*\*(.+?)\*\*:\s*(.+)"
    matches = re.findall(pattern, projects_markdown)
    return {title.strip(): desc.strip() for title, desc in matches}


def reorder_project_blocks(doc, desired_order: list[str]):
    paragraphs = doc.paragraphs
    blocks = {}
    for i, para in enumerate(paragraphs):
        for title in desired_order:
            if title.lower() in para.text.lower() and i + 1 < len(paragraphs):
                blocks[title] = (paragraphs[i], paragraphs[i + 1])
    if len(blocks) != len(desired_order):
        return
    anchor = list(blocks.values())[0][0]._element
    for title in reversed(desired_order):
        title_para, desc_para = blocks[title]
        anchor.addprevious(title_para._element)
        anchor.addprevious(desc_para._element)


def generate_resume(written: dict, matched: dict, output_path: str):
    shutil.copy("data/raw_resumes/DiyaKabbin_Resume.docx", output_path)
    doc = docx.Document(output_path)

    # 1. Summary
    summary_para = find_section_paragraph(doc, "SUMMARY")
    if summary_para:
        replace_paragraph_text(summary_para, written["hook"])

    # 2. Experience bullets - map by position (same count assumed)
    exp_start_idx = None
    for i, para in enumerate(doc.paragraphs):
        if "AI/ML Intern" in para.text:
            exp_start_idx = i + 1
            break
    if exp_start_idx:
        for offset, bullet in enumerate(written["experience_bullets"]):
            idx = exp_start_idx + offset
            if idx < len(doc.paragraphs):
                replace_paragraph_text(doc.paragraphs[idx], bullet)

    # 3. Skills section - clear all original lines, insert tailored ones
    skills_heading_idx = None
    for i, para in enumerate(doc.paragraphs):
        if para.text.strip().upper() == "SKILLS":
            skills_heading_idx = i
            break
    if skills_heading_idx is not None:
        # Original layout has 5 skill-category lines after the heading -
        # reuse the first for core skills, second for quick-to-learn, delete the rest
        skill_paras = doc.paragraphs[skills_heading_idx + 1: skills_heading_idx + 6]
        replace_paragraph_text(skill_paras[0], written["core_skills_line"])
        if written["quick_to_learn_line"]:
            replace_paragraph_text(skill_paras[1], f"Quick to learn: {written['quick_to_learn_line']}")
            for p in skill_paras[2:]:
                delete_paragraph(p)
        else:
            for p in skill_paras[1:]:
                delete_paragraph(p)

    # 4. Projects - update descriptions, then physically reorder
    project_bullets = parse_project_bullets(written["projects"])
    for i, para in enumerate(doc.paragraphs):
        for title, bullet in project_bullets.items():
            if title.lower() in para.text.lower() and i + 1 < len(doc.paragraphs):
                replace_paragraph_text(doc.paragraphs[i + 1], bullet)

    desired_order = [p["title"] for p in matched["matched_projects"]]
    reorder_project_blocks(doc, desired_order)

    doc.save(output_path)
    print(f"Saved tailored resume to {output_path}")


if __name__ == "__main__":
    with open("data/written_resume.json") as f:
        written = json.load(f)
    with open("data/matched_data.json") as f:
        matched = json.load(f)

    generate_resume(written, matched, "data/tailored_resume_yardstick.docx")