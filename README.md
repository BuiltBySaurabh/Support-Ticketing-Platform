# Support Ticketing Platform

A multi-organization support desk built with Django, Django REST Framework, and PostgreSQL. Customers join by invitation, raise tickets, and follow public replies. Agents use a ticket queue to claim issues, write replies and internal notes, and resolve tickets. Organization admins can invite customers, assign tickets, and monitor overdue SLA deadlines. The platform admin manages organizations and memberships through Django Admin. Published knowledge articles power local AI reply drafts through pgvector and Ollama.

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

## Try the portal with synthetic data

1. In [Django Admin](http://127.0.0.1:8000/admin/), create an active organization and add users with **Tenant administrator** and **Agent** memberships in that organization.
2. Sign in at the [portal](http://127.0.0.1:8000/) as the organization admin. Select the organization and open **Organization dashboard → Invite customer**. Enter a test email and copy the invitation link. The link expires after 48 hours and can be used once.
3. Open the invitation in a private browser window. Create the customer account, then use **My Tickets → New ticket** to submit an issue.
4. As the organization admin, open the ticket from the dashboard, select an agent under **Assign to**, and click **Save assignment**. The dashboard can filter tickets by status, assignee, or overdue SLA deadlines.
5. As the agent, open the ticket from **Ticket Queue**. Click **Start work**, post a public reply, and optionally add an internal note. Enter a public resolution and click **Resolve ticket** when the issue is fixed.
6. As the customer, open the ticket from **My Tickets**. Check its status and public replies. While a ticket is open or in progress, use **Add a reply** to answer the agent. Internal notes are visible to staff.

### Try the local AI draft

Create a knowledge document and draft revision in Django Admin. As the organization admin, publish it by sending `POST {}` to `/api/v1/organizations/<slug>/knowledge-documents/<document-slug>/revisions/<number>/publish/`. Then index the published article:

```powershell
python manage.py index_knowledge your-organization-slug
```

With Ollama running, open a matching active ticket as an agent and click **Suggest reply**. Review the draft and knowledge sources. **Use draft** copies the text into an empty public reply field for editing. **Post message** sends it. If the available passages do not support a draft, the agent can still write a reply manually.

## Tests and evaluation

```powershell
python manage.py check
python manage.py test --keepdb
python manage.py evaluate_retrieval --check-relevance
```

On the synthetic benchmark, retrieval found the expected article in the top three for **20/20** answerable questions. The draft relevance check retained the expected article for **15/20** and blocked **4/4** unanswerable questions. These results measure retrieval and passage selection on a small synthetic set.

## SLA scanner

Run `python manage.py scan_sla` to record overdue first-response and resolution breaches. On Windows, Task Scheduler can run `.venv\Scripts\pythonw.exe` with the full path to `scripts\run_sla_scan.py` as its argument and the project root as its working directory. Set a five-minute trigger under your Windows account and check `%LOCALAPPDATA%\SupportTicketingPlatform\sla-scan.log` for exit code `0`.