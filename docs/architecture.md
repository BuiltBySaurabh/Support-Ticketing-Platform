# Architecture

The portal and API run in one Django application. The portal uses Django templates and JavaScript, and authenticated API requests use the same Django session.

```mermaid
flowchart LR
    User["Customer, agent, or admin"] --> Portal["Django portal"]
    Portal --> API["Django REST Framework"]
    Portal --> DB[("PostgreSQL with pgvector")]
    API --> DB
    API --> Models["Local embedding and relevance models"]
    API --> Ollama["Local Ollama"]
    Scheduler["Windows Task Scheduler"] --> Scan["Django SLA scan command"]
    Scan --> DB
```

## Organization access

An active membership connects an account to an organization and defines its role there. The portal uses [the current-user API](../accounts/views.py) to populate the organization selector. [The ticket API](../tickets/views.py) and [portal views](../portal/views.py) enforce the selected organization's membership and scope their queries. Customers see their own tickets and public replies. Agents and organization admins see the organization's tickets and staff messages. A platform administrator can oversee multiple organizations through Django Admin.

[Customer invitations](../portal/onboarding.py) bind sign-up to the organization and email recorded by a tenant administrator. Redemption creates a customer membership and consumes the invitation in one database transaction.

## Ticket and SLA lifecycle

A customer creates a ticket. An agent claims it or an organization admin assigns it to eligible staff. A staff member can post a public reply or an internal note, and resolving the ticket records a public resolution and an audit event. The [ticket views](../tickets/views.py) enforce status changes.

[The SLA service](../tickets/sla.py) tracks first-response and resolution deadlines. The organization dashboard calculates overdue deadlines for active tickets. The scheduled scanner records breaches in the database, including work completed after its deadline. The [Windows launcher](../scripts/run_sla_scan.py) runs the scanner and logs its results.

## Local reply drafting

1. A tenant administrator publishes a knowledge article, and the [indexing command](../knowledge/management/commands/index_knowledge.py) splits the revision into passages and embeds them locally.
2. A staff member requests a draft. [pgvector retrieval](../knowledge/retrieval.py) searches published passages in the ticket's organization.
3. The [relevance check](../knowledge/draft_relevance.py) scores the candidates. [The draft service](../tickets/reply_drafts.py) checks the inputs, calls Ollama for a draft, and checks the output.
4. The staff member reviews the draft and sources before sending a public reply. When evidence is weak or generation fails, the portal offers a manual reply.

The [README](../README.md#tests-and-evaluation) reports retrieval and relevance results on the synthetic benchmark.
