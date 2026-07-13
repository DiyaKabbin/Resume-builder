from docx import Document

def extract_raw_text(filepath: str) -> str:
    doc = Document("data/raw_resumes/DiyaKabbin_Resume.docx")
    full_text = []
    for para in doc.paragraphs:
        if para.text.strip():  # skip empty lines
            full_text.append(para.text)
    return "\n".join(full_text)

if __name__ == "__main__":
    text = extract_raw_text("data/raw_resumes/master_resume.docx")
    print(text)
    print(f"\n--- Extracted {len(text)} characters ---")