const actions = document.querySelector("#ticket-actions");
const message = document.querySelector("#ticket-action-message");
const buttons = actions.querySelectorAll("button[type='submit']");

actions.addEventListener("submit", async (event) => {
    event.preventDefault();

    const form = event.target;
    const fields = new FormData(form);
    const csrfToken = fields.get("csrfmiddlewaretoken");
    fields.delete("csrfmiddlewaretoken");

    buttons.forEach((button) => { button.disabled = true; });
    message.textContent = "Saving…";

    try {
        const response = await fetch(form.action, {
            method: "POST",
            headers: {
                Accept: "application/json",
                "Content-Type": "application/json",
                "X-CSRFToken": csrfToken,
            },
            body: JSON.stringify(Object.fromEntries(fields)),
        });

        if (response.ok) {
            window.location.assign(window.location.pathname);
            return;
        }

        const errors = await response.json().catch(() => ({}));
        message.textContent = errors.detail
            || Object.values(errors).flat().join(" ")
            || "The action could not be saved.";
    } catch {
        message.textContent = "Could not confirm the change. Refresh the ticket before retrying.";
    }

    buttons.forEach((button) => { button.disabled = false; });
});