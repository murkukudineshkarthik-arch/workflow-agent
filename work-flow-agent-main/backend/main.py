import os
import time
import smtplib
import requests

from enum import Enum
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from jose import JWTError, jwt
from fastapi import (
    FastAPI,
    BackgroundTasks,
    Request,
    Depends,
    HTTPException,
    status,
)
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel

from database import engine, SessionLocal, Base
from models import UserDB, WorkflowDB, TaskDB, LogDB
import requests
requests.adapters.DEFAULT_RETRIES = 5

# ---------------------------
# App setup
# ---------------------------
app = FastAPI()
templates = Jinja2Templates(directory="templates")
Base.metadata.create_all(bind=engine)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

SECRET_KEY = "your_super_secret_key"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login")



# ---------------------------
# Request / Enum Models
# ---------------------------
class WorkflowRequest(BaseModel):
    goal: str


class WorkflowStatus(str, Enum):
    pending = "pending"
    running = "running"
    completed = "completed"


class StatusUpdateRequest(BaseModel):
    status: WorkflowStatus


class SignupRequest(BaseModel):
    username: str
    email: str
    password: str


class LoginRequest(BaseModel):
    username: str
    password: str


# ---------------------------
# Home + UI
# ---------------------------
@app.get("/")
def home():
    return {"message": "Backend is running 🚀"}


@app.get("/ui", response_class=HTMLResponse)
def show_ui(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


# ---------------------------
# Email
# ---------------------------
def send_email(to_email: str, subject: str, body: str):
    sender_email = os.getenv("SENDER_EMAIL")
    app_password = os.getenv("EMAIL_APP_PASSWORD")

    print("send_email called")
    print("sender_email:", sender_email)
    print("receiver_email:", to_email)

    if not sender_email or not app_password:
        print("Email skipped: missing SENDER_EMAIL or EMAIL_APP_PASSWORD")
        return

    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = sender_email
    msg["To"] = to_email

    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(sender_email, app_password)
            server.send_message(msg)

        print("Email sent successfully")

    except Exception as e:
        print("Email error:", e)


# ---------------------------
# Logs
# ---------------------------
def add_log(db, workflow_id: int, message: str):
    log = LogDB(workflow_id=workflow_id, message=message)
    db.add(log)
    db.commit()


# ---------------------------
# Task Generation
# ---------------------------
def fallback_generate_tasks(goal: str):
    goal_lower = goal.lower()

    if "report" in goal_lower:
        task_list = [
            "Collect required data",
            "Prepare the report",
            "Review the report",
            "Send the report by email",
        ]
    elif "email" in goal_lower:
        task_list = [
            "Draft the email",
            "Review the email",
            "Send the email",
        ]
    elif "meeting" in goal_lower:
        task_list = [
            "Check available time",
            "Create meeting schedule",
            "Send meeting invitation",
        ]
    else:
        task_list = [
            "Understand the goal",
            "Break the goal into steps",
            "Execute the workflow",
        ]

    return [{"name": task, "status": "pending"} for task in task_list]


def generate_tasks(goal: str):
    prompt = f"""
Break the goal into tasks.

Goal: {goal}

STRICT RULES:
- Only tasks
- No introduction
- No explanation
- No sentences like "Here are..."
"""

    try:
        response = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "llama3",
                "prompt": prompt,
                "stream": False,
            },
            timeout=60,
        )

        response.raise_for_status()
        result = response.json()
        output = result.get("response", "").strip()

        raw_lines = output.split("\n")
        tasks = []

        for line in raw_lines:
            line = line.strip().strip("- ").strip()

            if not line:
                continue

            lower_line = line.lower()
            if lower_line.startswith("here are"):
                continue
            if lower_line.startswith("step-by-step"):
                continue
            if lower_line.startswith("tasks:"):
                continue
            if "workflow" in lower_line:
                continue

            tasks.append({
                "name": line,
                "status": "pending",
            })

        if tasks:
            return tasks

        return fallback_generate_tasks(goal)

    except Exception as e:
        print("Ollama error:", e)
        return fallback_generate_tasks(goal)


# ---------------------------
# Content Generation
# ---------------------------
def generate_content(goal: str):
    prompt = f"""
Write a detailed and well-structured report.

Topic: {goal}

Include:
- Title
- Introduction
- Main Content with headings
- Conclusion
"""

    try:
        import requests

        response = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": "llama3",
                "prompt": prompt,
                "stream": False   # IMPORTANT
            },
            timeout=300   # 🔥 VERY IMPORTANT
        )

        response.raise_for_status()
        result = response.json()

        content = result.get("response", "").strip()

        print("\n✅ GENERATED FROM OLLAMA:\n", content)

        return content if content else "No content generated"

    except Exception as e:
        print("❌ Ollama failed:", e)

        return f"""
Title: {goal}

Introduction:
This report discusses {goal}.

Main Content:
This topic is important in modern technology.

Conclusion:
This concludes the report.
"""

# ---------------------------
# JWT Helpers
# ---------------------------
def create_access_token(data: dict, expires_delta: timedelta | None = None):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=15)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(token: str = Depends(oauth2_scheme)):
    db = SessionLocal()

    try:
        credentials_exception = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            username = payload.get("sub")

            if username is None:
                raise credentials_exception

        except JWTError:
            raise credentials_exception

        user = db.query(UserDB).filter(UserDB.username == username).first()

        if user is None:
            raise credentials_exception

        return user

    finally:
        db.close()


# ---------------------------
# Workflow Status Helper
# ---------------------------
def recompute_workflow_status(db, workflow_id: int):
    workflow = db.query(WorkflowDB).filter(WorkflowDB.id == workflow_id).first()
    if not workflow:
        return None

    tasks = db.query(TaskDB).filter(TaskDB.workflow_id == workflow_id).all()

    if not tasks:
        workflow.status = "pending"
    else:
        statuses = [task.status for task in tasks]

        if all(status == "completed" for status in statuses):
            workflow.status = "completed"
        elif any(status == "running" for status in statuses):
            workflow.status = "running"
        else:
            workflow.status = "pending"

    db.commit()
    db.refresh(workflow)
    return workflow


# ---------------------------
# Background Execution
# ---------------------------
def run_workflow_in_background(workflow_id: int):
    db = SessionLocal()

    try:
        workflow = db.query(WorkflowDB).filter(WorkflowDB.id == workflow_id).first()
        if not workflow:
            return

        if workflow.status == "completed":
            return
        
        workflow.status = "running"
        db.commit()

        tasks = db.query(TaskDB).filter(TaskDB.workflow_id == workflow_id).all()

        for i, task in enumerate(tasks):
            if task.status == "completed":
                continue

            add_log(db, workflow_id, f"Workflow {workflow_id} - Task {i+1} started: {task.name}")

            task.status = "running"
            db.commit()

            time.sleep(2)
            print("Running task:", task.name)
            
            # detect report or email tasks
            if "report" in workflow.goal.lower() or "email" in workflow.goal.lower():
    
                add_log(db, workflow_id, "Generating content using AI...")

                content = generate_content(workflow.goal)

                add_log(db, workflow_id, "Content generated successfully")

    # print to terminal (debug)
                print("Generated Content:\n", content)

    # send email
                send_email(
                to_email=os.getenv("RECEIVER_EMAIL"), 
                subject=f"Workflow Output: {workflow.goal}",
                body=content
                )

                add_log(db, workflow_id, "Content emailed successfully")

        workflow.status = "completed"
        db.commit()

        add_log(db, workflow_id, f"Workflow {workflow_id} completed successfully")

        send_email(
            to_email=os.getenv("RECEIVER_EMAIL", "example@gmail.com"),
            subject=f"Workflow {workflow_id} Completed",
            body=f"The workflow '{workflow.goal}' has completed successfully.",
        )

    except Exception as e:
        print("Background execution error:", e)
        try:
            workflow = db.query(WorkflowDB).filter(WorkflowDB.id == workflow_id).first()
            if workflow:
                workflow.status = "pending"
                db.commit()
            add_log(db, workflow_id, f"Workflow failed: {str(e)}")
        except Exception as inner_error:
            print("Log/save error:", inner_error)

    finally:
        db.close()


# ---------------------------
# Auth Routes
# ---------------------------
@app.post("/signup")
def signup(data: SignupRequest):
    db = SessionLocal()

    try:
        existing_user = db.query(UserDB).filter(
            (UserDB.username == data.username) | (UserDB.email == data.email)
        ).first()

        if existing_user:
            return {"error": "Username or email already exists"}

        safe_password = data.password[:72]
        hashed_password = pwd_context.hash(safe_password)

        new_user = UserDB(
            username=data.username,
            email=data.email,
            password_hash=hashed_password,
        )

        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        return {
            "message": "User created successfully ✅",
            "user": {
                "id": new_user.id,
                "username": new_user.username,
                "email": new_user.email,
            },
        }

    finally:
        db.close()


@app.post("/login")
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    db = SessionLocal()

    try:
        user = db.query(UserDB).filter(UserDB.username == form_data.username).first()

        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid username or password",
            )

        if not pwd_context.verify(form_data.password[:72], user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid username or password",
            )

        access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": user.username},
            expires_delta=access_token_expires,
        )

        return {
            "access_token": access_token,
            "token_type": "bearer",
        }

    finally:
        db.close()


@app.get("/me")
def read_current_user(current_user: UserDB = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
    }


# ---------------------------
# Workflow Routes
# ---------------------------
@app.post("/create-workflow")
def create_workflow(
    data: WorkflowRequest,
    current_user: UserDB = Depends(get_current_user),
):
    tasks_data = generate_tasks(data.goal)
    db = SessionLocal()

    try:
        db_workflow = WorkflowDB(
            goal=data.goal,
            status="pending",
            user_id=current_user.id,
        )

        db.add(db_workflow)
        db.commit()
        db.refresh(db_workflow)

        db_tasks = []
        for task in tasks_data:
            db_task = TaskDB(
                name=task["name"],
                status="pending",
                workflow_id=db_workflow.id,
            )
            db.add(db_task)
            db.commit()
            db.refresh(db_task)
            db_tasks.append(db_task)

        workflow = {
            "id": db_workflow.id,
            "goal": db_workflow.goal,
            "status": db_workflow.status,
            "tasks": [
                {"id": t.id, "name": t.name, "status": t.status}
                for t in db_tasks
            ],
        }

        return {
            "message": "Workflow created successfully ✅",
            "workflow": workflow,
        }

    finally:
        db.close()


@app.get("/workflows")
def get_workflows(current_user: UserDB = Depends(get_current_user)):
    db = SessionLocal()

    try:
        db_workflows = db.query(WorkflowDB).filter(
            WorkflowDB.user_id == current_user.id
        ).all()

        workflows_list = []
        for wf in db_workflows:
            workflows_list.append({
                "id": wf.id,
                "goal": wf.goal,
                "status": wf.status,
                "tasks": [
                    {"id": t.id, "name": t.name, "status": t.status}
                    for t in wf.tasks
                ],
            })

        return {
            "total_workflows": len(workflows_list),
            "workflows": workflows_list,
        }

    finally:
        db.close()


@app.get("/workflows/{workflow_id}")
def get_workflow_by_id(
    workflow_id: int,
    current_user: UserDB = Depends(get_current_user),
):
    db = SessionLocal()

    try:
        wf = db.query(WorkflowDB).filter(
            WorkflowDB.id == workflow_id,
            WorkflowDB.user_id == current_user.id,
        ).first()

        if not wf:
            return {"error": "Workflow not found"}

        return {
            "id": wf.id,
            "goal": wf.goal,
            "status": wf.status,
            "tasks": [
                {"id": t.id, "name": t.name, "status": t.status}
                for t in wf.tasks
            ],
        }

    finally:
        db.close()


@app.put("/workflows/{workflow_id}/status")
def update_workflow_status(
    workflow_id: int,
    data: StatusUpdateRequest,
    current_user: UserDB = Depends(get_current_user),
):
    db = SessionLocal()

    try:
        workflow = db.query(WorkflowDB).filter(
            WorkflowDB.id == workflow_id,
            WorkflowDB.user_id == current_user.id,
        ).first()

        if not workflow:
            return {"error": "Workflow not found"}

        workflow.status = data.status
        db.commit()
        db.refresh(workflow)

        return {
            "message": "Workflow status updated successfully ✅",
            "workflow": {
                "id": workflow.id,
                "goal": workflow.goal,
                "status": workflow.status,
            },
        }

    finally:
        db.close()


@app.put("/workflows/{workflow_id}/tasks/{task_id}/status")
def update_task_status(
    workflow_id: int,
    task_id: int,
    data: StatusUpdateRequest,
    current_user: UserDB = Depends(get_current_user),
):
    db = SessionLocal()

    try:
        workflow = db.query(WorkflowDB).filter(
            WorkflowDB.id == workflow_id,
            WorkflowDB.user_id == current_user.id,
        ).first()

        if not workflow:
            return {"error": "Workflow not found"}

        task = db.query(TaskDB).filter(
            TaskDB.id == task_id,
            TaskDB.workflow_id == workflow_id,
        ).first()

        if not task:
            return {"error": "Task not found"}

        task.status = data.status
        db.commit()

        workflow = recompute_workflow_status(db, workflow_id)

        return {
            "message": "Task status updated successfully ✅",
            "workflow_status": workflow.status if workflow else "unknown",
        }

    finally:
        db.close()


@app.post("/workflows/{workflow_id}/execute")
def execute_workflow(
    workflow_id: int,
    background_tasks: BackgroundTasks,
    current_user: UserDB = Depends(get_current_user),
):
    db = SessionLocal()

    try:
        workflow = db.query(WorkflowDB).filter(
            WorkflowDB.id == workflow_id,
            WorkflowDB.user_id == current_user.id,
        ).first()

        if not workflow:
            return {"error": "Workflow not found"}

        if workflow.status == "running":
            return {"message": "Workflow is already running ⚠️"}

        if workflow.status == "completed":
            return {"message": "Workflow is already completed ✅"}

        background_tasks.add_task(run_workflow_in_background, workflow_id)

        return {
            "message": "Workflow execution started in background ✅",
            "workflow_id": workflow_id,
        }

    finally:
        db.close()


@app.delete("/workflows/{workflow_id}")
def delete_workflow(
    workflow_id: int,
    current_user: UserDB = Depends(get_current_user),
):
    db = SessionLocal()

    try:
        workflow = db.query(WorkflowDB).filter(
            WorkflowDB.id == workflow_id,
            WorkflowDB.user_id == current_user.id,
        ).first()

        if not workflow:
            return {"error": "Workflow not found"}

        db.query(TaskDB).filter(TaskDB.workflow_id == workflow_id).delete()
        db.query(LogDB).filter(LogDB.workflow_id == workflow_id).delete()
        db.delete(workflow)

        db.commit()

        return {"message": "Workflow deleted successfully 🗑️"}

    finally:
        db.close()

@app.delete("/logs")
def clear_logs(current_user: UserDB = Depends(get_current_user)):
    db = SessionLocal()

    try:
        user_workflows = db.query(WorkflowDB).filter(
            WorkflowDB.user_id == current_user.id
        ).all()

        workflow_ids = [wf.id for wf in user_workflows]

        if not workflow_ids:
            return {"message": "No logs to clear"}

        db.query(LogDB).filter(LogDB.workflow_id.in_(workflow_ids)).delete(
            synchronize_session=False
        )
        db.commit()

        return {"message": "Logs cleared successfully 🧹"}

    finally:
        db.close()

@app.get("/logs")
def get_logs(current_user: UserDB = Depends(get_current_user)):
    db = SessionLocal()

    try:
        user_workflows = db.query(WorkflowDB).filter(
            WorkflowDB.user_id == current_user.id
        ).all()

        workflow_ids = [wf.id for wf in user_workflows]

        if not workflow_ids:
            return {"total_logs": 0, "logs": []}

        db_logs = db.query(LogDB).filter(LogDB.workflow_id.in_(workflow_ids)).all()

        logs_list = []
        for log in db_logs:
            logs_list.append({
                "id": log.id,
                "workflow_id": log.workflow_id,
                "message": log.message,
            })

        return {
            "total_logs": len(logs_list),
            "logs": logs_list,
        }

    finally:
        db.close()