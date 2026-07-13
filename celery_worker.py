from celery import Celery
import asyncio
from graph_pipeline import app as pipeline_app

celery_app = Celery(
    "resume_builder",
    broker="redis://localhost:6379/0",
    backend="redis://localhost:6379/0"
)


@celery_app.task(bind=True)
def generate_resume_task(self, jd_text: str, company_name: str, role_title: str):
    """Runs the full LangGraph pipeline as a background job. Celery tasks run
    synchronously within their own worker process, so we use asyncio.run()
    here to execute the async pipeline - this is a different context from
    FastAPI's own async event loop, and needs its own."""
    initial_state = {
        "jd_text": jd_text,
        "company_name": company_name,
        "role_title": role_title,
    }
    result = asyncio.run(pipeline_app.ainvoke(initial_state))
    return {"output_path": result["output_path"]}