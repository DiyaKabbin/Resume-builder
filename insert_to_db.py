import json
import psycopg2
from dotenv import load_dotenv
import os

load_dotenv()  # reads .env and loads it into the environment

def get_connection():
    return psycopg2.connect(
        dbname=os.getenv("POSTGRES_DB"),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        host=os.getenv("POSTGRES_HOST")
    )

def insert_data(structured: dict):
    conn = get_connection()
    cur = conn.cursor()

    # --- Narrative bank: loop through each section (hook, adaptability, gap, close) ---
    for section, entries in structured["narrative"].items():
        for entry in entries:
            cur.execute(
                """INSERT INTO narrative_bank (section, content, tags)
                   VALUES (%s, %s, %s)""",
                (section, entry["content"], entry["tags"])
            )
    print(f"Inserted narrative entries.")

    # --- Experience ---
    for i, exp in enumerate(structured["experience"]):
        cur.execute(
            """INSERT INTO experience (company, role, date_range, raw_bullets, tags, display_order)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (exp["company"], exp["role"], exp["date_range"], exp["raw_bullets"], exp["tags"], i + 1)
        )
    print(f"Inserted {len(structured['experience'])} experience rows.")

    # --- Skills ---
    for skill in structured["skills"]:
        cur.execute(
            """INSERT INTO skills (name, category, proficiency, tags)
               VALUES (%s, %s, %s, %s)""",
            (skill["name"], skill["category"], skill["proficiency"], skill["tags"])
        )
    print(f"Inserted {len(structured['skills'])} skill rows.")

    # --- Projects ---
    for proj in structured["projects"]:
        cur.execute(
            """INSERT INTO projects (title, project_type, tech_stack, impact_stat, one_liner, full_description, tags, date_range)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (proj["title"], proj["project_type"], proj["tech_stack"], proj["impact_stat"],
             proj["one_liner"], proj["full_description"], proj["tags"], proj["date_range"])
        )
    print(f"Inserted {len(structured['projects'])} project rows.")

    conn.commit()  # actually saves everything permanently
    cur.close()
    conn.close()
    print("\nAll data committed to resume_builder.")

if __name__ == "__main__":
    with open("data/structured_resume.json") as f:
        structured = json.load(f)

    insert_data(structured)