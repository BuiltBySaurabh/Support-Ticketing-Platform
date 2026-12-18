const portal = document.querySelector("#ticket-portal");
const organization = document.querySelector("#organization");
const role = document.querySelector("#organization-role");
const message = document.querySelector("#ticket-message");
const table = document.querySelector("#ticket-table");
const rows = document.querySelector("#ticket-rows");
const pagination = document.querySelector("#ticket-pagination");
const previous = document.querySelector("#previous-page");
const next = document.querySelector("#next-page");
const newTicketLink = document.querySelector("#new-ticket-link");
const dashboardLink = document.querySelector("#organization-dashboard-link");
const heading = document.querySelector("#ticket-heading");
const queueFilter = document.querySelector("#queue-filter");
const statusFilter = document.querySelector("#ticket-status");

const roleLabels = { customer: "Customer", agent: "Agent", admin: "Administrator" };
const statusLabels = {
    open: "Open",
    in_progress: "In progress",
    resolved: "Resolved",
    closed: "Closed",
};

let memberships = [];
let currentPage = 1;
let latestRequest = 0;

async function getJson(url) {
    const response = await fetch(url, {
        headers: { Accept: "application/json" },
    });

    if (!response.ok) {
        throw new Error(`Request failed with HTTP ${response.status}`);
    }

    return response.json();
}

async function loadTickets(page = 1) {
    const request = ++latestRequest;
    const membership = memberships[organization.selectedIndex];

    rows.replaceChildren();
    table.hidden = true;
    pagination.hidden = true;
    role.textContent = `Role: ${roleLabels[membership.role]}`;

    const slug = encodeURIComponent(membership.organization_slug);
    const isCustomer = membership.role === "customer";
    const title = isCustomer ? "My tickets" : "Ticket queue";
    const detailUrl = isCustomer ? portal.dataset.ticketDetailUrl : portal.dataset.staffDetailUrl;

    heading.textContent = title;
    document.title = `${title} Â· Support Desk`;
    newTicketLink.hidden = !isCustomer;
    newTicketLink.href = portal.dataset.newTicketUrl.replace("org-placeholder", slug);
    dashboardLink.hidden = membership.role !== "admin";
    dashboardLink.href = portal.dataset.dashboardUrl.replace("org-placeholder", slug);
    queueFilter.hidden = isCustomer;

    message.textContent = "Loading your tickets…";
    const url = new URL(
        portal.dataset.ticketUrl.replace(
            "org-placeholder",
            slug
        ),
        window.location.origin
    );
    url.searchParams.set("page", page);
    if (!isCustomer && statusFilter.value) {
        url.searchParams.set("status", statusFilter.value);
    }

    try {
        const data = await getJson(url);
        if (request !== latestRequest) return;

        for (const ticket of data.results) {
            const row = rows.insertRow();
            row.insertCell().textContent = `#${ticket.id}`;
            const link = document.createElement("a");
            link.href = detailUrl
                .replace("org-placeholder", slug)
                .replace(/0\/$/, `${ticket.id}/`);
            link.textContent = ticket.subject;
            row.insertCell().append(link);
            row.insertCell().textContent = statusLabels[ticket.status] ?? ticket.status;
        }

        currentPage = page;
        table.hidden = data.results.length === 0;
        const noTickets = isCustomer ? "You have no tickets here yet." : "No tickets match this filter.";
        message.textContent = table.hidden ? noTickets : "";
        previous.disabled = !data.previous;
        next.disabled = !data.next;
        pagination.hidden = previous.disabled && next.disabled;
    } catch {
        if (request === latestRequest) {
            message.textContent = "Could not load your tickets. Refresh to try again.";
        }
    }
}

async function initialize() {
    try {
        const account = await getJson(portal.dataset.meUrl);
        memberships = account.memberships;

        if (memberships.length === 0) {
            message.textContent = "You do not have an active organization membership.";
            return;
        }

        for (const membership of memberships) {
            organization.add(new Option(
                `${membership.organization_name} (${roleLabels[membership.role]})`
            ));
        }

        const requestedSlug = new URLSearchParams(window.location.search).get("organization");
        const requestedIndex = memberships.findIndex(
            (membership) => membership.organization_slug === requestedSlug
        );
        if (requestedIndex !== -1) {
            organization.selectedIndex = requestedIndex;
        }

        organization.disabled = false;
        await loadTickets();
    } catch {
        message.textContent = "Could not load your organizations. Try signing in again.";
    }
}

organization.addEventListener("change", () => {
    statusFilter.value = "";
    loadTickets();
});
statusFilter.addEventListener("change", () => loadTickets());
previous.addEventListener("click", () => loadTickets(currentPage - 1));
next.addEventListener("click", () => loadTickets(currentPage + 1));

initialize();
