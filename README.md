# Support Ticketing Platform

A Django REST API for managing support tickets across organizations. Customers open and track tickets. Agents handle tickets, add internal notes, and request AI-assisted replies. Organization admins manage memberships and publish knowledge articles. PostgreSQL stores tickets and SLA events, pgvector retrieves relevant passages, and Ollama generates drafts locally for staff review.

## Windows setup

Install Python 3.12, PostgreSQL with the `vector` extension available, and Ollama for Windows. See the [pgvector Windows instructions](https://github.com/pgvector/pgvector#windows) and [Ollama Windows instructions](https://docs.ollama.com/windows).

From the project root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

For a fresh PostgreSQL installation, connect to `psql` as a database administrator. Create the application role and the development and test databases:

```sql
CREATE ROLE support_app LOGIN;
\password support_app
CREATE DATABASE support_ticketing OWNER support_app;
CREATE DATABASE test_support_ticketing OWNER support_app;

\connect support_ticketing
CREATE EXTENSION IF NOT EXISTS vector;

\connect test_support_ticketing
CREATE EXTENSION IF NOT EXISTS vector;
```

Create a local `.env` beside `manage.py` and set `DB_PASSWORD` to the password you entered. Django connects to PostgreSQL at `127.0.0.1:5432` as `support_app`. Git ignores `.env`.

```dotenv
DB_PASSWORD=replace-with-your-local-password
```

```powershell
python manage.py migrate
python manage.py createsuperuser
ollama pull qwen2.5:1.5b
python manage.py shell -c "from knowledge.draft_relevance import get_relevance_model; get_relevance_model(local_files_only=False)"
python manage.py runserver
```

Ollama serves draft requests locally. The relevance model downloads during setup, and MiniLM downloads on the first indexing or evaluation run.

## Try it with synthetic data

1. In [Django admin](http://127.0.0.1:8000/admin/), create an organization with slug `northwind`. Create test users and add `customer`, `agent`, and `admin` memberships to that organization.
2. In the same admin, create a knowledge document with slug `password-reset` and a draft revision numbered `1`. For example, the article can tell customers to select **Forgot password** on the sign-in page, enter their account email, and follow the reset link.
3. Sign in as the organization admin and submit `POST {}` to `/api/v1/organizations/northwind/knowledge-documents/password-reset/revisions/1/publish/`. Then run `python manage.py index_knowledge northwind` in PowerShell.
4. Sign in as the customer and create a ticket at `/api/v1/organizations/northwind/tickets/`. Example JSON: `{"subject":"Password reset","description":"I forgot my password. What do I do?"}`.
5. Sign in as the agent and submit `POST {}` to `/api/v1/organizations/northwind/tickets/<id>/reply-suggestion/`. Review the `suggestion`, `draft_status`, and `sources` fields. The draft requires staff review before sending.
6. As the agent, submit `{"status":"resolved","resolution":"Select Forgot password and follow the reset email."}` to the ticket's `/transition/` endpoint. Read `/events/` on the same ticket to see the status change.

## Tests and evaluation

```powershell
python manage.py check
python manage.py test --keepdb
python manage.py evaluate_retrieval --check-relevance
```

On the synthetic benchmark, retrieval found the expected article in the top three for **20/20** answerable questions. The draft relevance check retained the expected article for **15/20** and blocked **4/4** unanswerable questions. These results measure retrieval and passage selection on a small synthetic set.

## SLA scanner

Run `python manage.py scan_sla` to record overdue first-response and resolution breaches. On Windows, Task Scheduler can run `.venv\Scripts\pythonw.exe` with the full path to `scripts\run_sla_scan.py` as its argument and the project root as its working directory. Set a five-minute trigger under your Windows account and check `%LOCALAPPDATA%\SupportTicketingPlatform\sla-scan.log` for exit code `0`.