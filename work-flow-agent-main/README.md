# Work-flow Agent 🚀

A FastAPI-based autonomous agent framework that breaks down complex user goals into structured tasks, executes them in the background, utilizes **Ollama (Llama 3)** for intelligent task planning and content generation, and handles secure JWT authentication, SQLite database tracking, and automatic email notifications via SMTP.

---

## 🌟 Key Features

- **Autonomous Task Breakdown**: Translates high-level goals (e.g., "Create a meeting report") into granular, structured tasks using local LLMs.
- **AI-Powered Execution**: Automatically writes reports and drafts detailed email content tailored to your goals.
- **Background Task Processing**: Executes long-running tasks asynchronously using FastAPI's background tasks without blocking API requests.
- **Secure Authentication**: Built-in User Signup and Login endpoints using **OAuth2 with JWT (JSON Web Tokens)** and password hashing via **Bcrypt**.
- **Interactive UI**: A simple, pre-built web interface powered by **Jinja2** templates.
- **SMTP Email Notifications**: Automated delivery of generated reports and workflow completion alerts straight to your inbox.
- **Comprehensive Logging**: Real-time action logs to monitor execution progress and debugging.

---

## 🏗️ Project Structure

```text
work-flow-agent/
├── backend/
│   ├── templates/          # UI templates (Jinja2)
│   │   └── index.html      # Main interface
│   ├── database.py         # SQLAlchemy connection & session setup
│   ├── main.py             # FastAPI endpoints, auth & agent core logic
│   ├── models.py           # Database models (User, Workflow, Task, Log)
│   └── requirements.txt    # Python dependencies
├── .gitignore              # Git ignore rules
├── LICENSE                 # License file
└── README.md               # Documentation (this file)
```

---

## ⚙️ Prerequisites

To run this project, make sure you have the following installed:

1. **Python 3.8+**
2. **Ollama** (with the `llama3` model downloaded)
   ```bash
   ollama pull llama3
   ```
3. An **SMTP Host** (such as Gmail) to send outgoing emails.

---

## 🚀 Quick Start & Installation

### 1. Clone the repository
```bash
git clone https://github.com/Charan934648/work-flow-agent.git
cd work-flow-agent
```

### 2. Set up a Virtual Environment
```bash
python -m venv venv
# On Windows (PowerShell)
.\venv\Scripts\Activate.ps1
# On macOS/Linux
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r backend/requirements.txt
```

### 4. Configure Environment Variables
Create a `.env` file in the root directory (or set them directly in your environment):
```env
SENDER_EMAIL=your-sender-email@gmail.com
EMAIL_APP_PASSWORD=your-gmail-app-password
RECEIVER_EMAIL=your-recipient-email@gmail.com
```
> **Note**: For Gmail, use an [App Password](https://support.google.com/accounts/answer/185833) rather than your standard account password.

### 5. Start the Application
Make sure your Ollama service is running locally (`ollama serve`), then run:
```bash
cd backend
uvicorn main:app --reload
```
Open your browser and navigate to:
- **API Health Check**: `http://localhost:8000/`
- **Interactive Web UI**: `http://localhost:8000/ui`

---

## 🔌 API Reference

### 🔐 Authentication
| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/signup` | `POST` | Create a new user account |
| `/login` | `POST` | Authenticate and retrieve JWT Access Token |
| `/me` | `GET` | Retrieve logged-in user profile info |

### 🛠️ Workflows
| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/create-workflow` | `POST` | Define a goal and automatically split it into tasks |
| `/workflows` | `GET` | List all workflows for the authenticated user |
| `/workflows/{id}` | `GET` | Retrieve a specific workflow and its tasks |
| `/workflows/{id}/execute` | `POST` | Trigger asynchronous workflow execution |
| `/workflows/{id}` | `DELETE` | Delete a workflow, along with its tasks and logs |

### 📋 Logs
| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/logs` | `GET` | Retrieve real-time progress logs of running workflows |
| `/logs` | `DELETE` | Clear all saved workflow logs |

---

## 🛠️ Built With

- [FastAPI](https://fastapi.tiangolo.com/) - High-performance web framework for APIs.
- [SQLAlchemy](https://www.sqlalchemy.org/) - SQL toolkit and Object-Relational Mapper (ORM) using SQLite.
- [Ollama](https://ollama.com/) - Run large language models (Llama 3) locally.
- [Jinja2](https://jinja.palletsprojects.com/) - Modern and designer-friendly templating language.
- [Jose (JWT)](https://python-jose.readthedocs.io/) - Secure token encoding/decoding.
