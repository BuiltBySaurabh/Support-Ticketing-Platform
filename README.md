# Support Ticketing Platform

A multi-organization support desk with a Django web portal and REST API. Customers join by invitation and follow their tickets through resolution. Agents manage the queue, and organization admins assign tickets and monitor overdue work.

[Windows setup](#windows-setup) · [Portal walkthrough](#try-the-portal-with-synthetic-data) · [Screenshots](#portal-screenshots) · [Architecture](docs/architecture.md) · [Contributing](CONTRIBUTING.md)

## Ticket workflow

```mermaid
flowchart LR
    Invite["Admin invites customer"] --> Create["Customer signs up and opens a ticket"]
    Create --> Assign["Agent claims it or admin assigns it"]
    Assign --> Work["Agent starts work and replies"]
    Work --> Resolve["Agent resolves the ticket"]
    Resolve --> Review["Customer reads the public resolution"]
```

During the conversation, customers can post public replies and staff can add internal notes. Staff can also request a local Ollama draft backed by published knowledge, review its sources, and edit it before sending. The organization dashboard shows SLA deadlines, and the platform administrator manages organizations through Django Admin.

## Portal screenshots

These views use synthetic tickets from the Northwind Demo organization.

### Customer · My Tickets

Customers can open a new ticket and track their existing requests.

![Customer ticket list showing a New ticket button and tickets with different statuses](docs/screenshots/customer-my-tickets.jpg)

### Agent · Ticket detail

Agents can review the conversation, request an AI draft, and resolve the ticket.

![Agent ticket detail showing public replies, an internal note, and the actions to suggest a reply or resolve the ticket](docs/screenshots/agent-ticket.jpg)

### Organization admin · Dashboard

Organization admins can filter tickets by status or assignee and see which tickets are overdue.

![Organization dashboard showing counts by status, filters, and overdue SLA deadlines](docs/screenshots/organization-dashboard.jpg)

## Windows setup

Install Python 3.12, PostgreSQL with the `vector` extension available, and Ollama for Windows. See the [pgvector Windows instructions](https://github.com/pgvector/pgvector#windows) and [Ollama Windows instructions](https://docs.ollama.com/windows).

Use PowerShell to clone the repository and set up the environment.

```powershell
git clone https://github.com/BuiltBySaurabh/Support-Ticketing-Platform.git
Set-Location .\Support-Ticketing-Platform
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
