from pydantic import BaseModel
from celery_worker import generate_resume_task
from celery.result import AsyncResult




from authlib.integrations.starlette_client import OAuth
from starlette.middleware.sessions import SessionMiddleware
from starlette.requests import Request
from starlette.responses import RedirectResponse





class ResumeRequest(BaseModel):
    jd_text: str
    company_name: str
    role_title: str

class ResumeResponse(BaseModel):
    output_path: str
    message: str



from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from graph_pipeline import app as pipeline_app
import os

api = FastAPI(title="Agentic Resume Builder")


class ResumeRequest(BaseModel):
    jd_text: str
    company_name: str
    role_title: str


class ResumeResponse(BaseModel):
    output_path: str
    message: str


@api.post("/generate-resume")
async def generate_resume_endpoint(request: ResumeRequest):
    """Queues the pipeline as a background job and returns immediately with
    a job ID - the caller polls /job-status/{job_id} to check progress,
    instead of waiting the full pipeline duration for a response."""
    task = generate_resume_task.delay(
        request.jd_text, request.company_name, request.role_title
    )
    return {"job_id": task.id, "status": "queued"}


@api.get("/job-status/{job_id}")
async def job_status(job_id: str):
    result = AsyncResult(job_id, app=generate_resume_task.app)
    if result.state == "PENDING":
        return {"status": "pending"}
    elif result.state == "SUCCESS":
        return {"status": "done", "output_path": result.result["output_path"]}
    elif result.state == "FAILURE":
        return {"status": "failed", "error": str(result.info)}
    return {"status": result.state}


@api.get("/download-resume/{filename}")
async def download_resume(filename: str):
    """Serves the actual generated .docx file for download, given its filename."""
    filepath = f"data/{filename}"
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(
        filepath,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=filename
    )


@api.get("/health")
async def health_check():
    """A trivial endpoint that just confirms the server is alive - a standard
    practice for any real API, used by monitoring tools and load balancers
    to check 'is this service actually up' without triggering real work."""
    return {"status": "ok"}


# Session middleware is required by Authlib to temporarily store OAuth state
# between the redirect-to-Google step and the callback step
api.add_middleware(SessionMiddleware, secret_key=os.getenv("SESSION_SECRET", "dev-secret-change-me"))

oauth = OAuth()
oauth.register(
    name="google",
    client_id=os.getenv("GOOGLE_CLIENT_ID"),
    client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)


@api.get("/login")
async def login(request: Request):
    """Starts the OAuth flow - redirects the user to Google's own login page."""
    redirect_uri = "http://localhost:8000/auth/callback"
    return await oauth.google.authorize_redirect(request, redirect_uri)


@api.get("/auth/callback")
async def auth_callback(request: Request):
    """Google redirects here after the user logs in. We exchange the temporary
    code for the user's basic profile info, then store it in the session -
    no password ever passes through our code at any point."""
    token = await oauth.google.authorize_access_token(request)
    user_info = token.get("userinfo")
    request.session["user"] = dict(user_info)
    return RedirectResponse(url="/profile")


@api.get("/profile")
async def profile(request: Request):
    """A simple protected-ish route showing the logged-in user's info from
    the session - proving the OAuth flow actually captured real identity."""
    user = request.session.get("user")
    if not user:
        return RedirectResponse(url="/login")
    return {"logged_in_as": user.get("email"), "name": user.get("name")}


@api.get("/logout")
async def logout(request: Request):
    request.session.pop("user", None)
    return {"message": "logged out"}