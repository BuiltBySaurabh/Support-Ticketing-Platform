const form = document.querySelector("#new-ticket-form");
const message = document.querySelector("#form-message");
const submit = form.querySelector("button[type='submit']");

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const subject = form.elements.subject.value.trim();
    const description = form.elements.description.value.trim();
    if (!subject || !description) {
        message.textContent = "Enter a subject and describe the issue.";
        return;
    }

    submit.disabled = true;
    message.textContent = "Submitting your ticket…";

    try {
        const response = await fetch(form.action, {
            method: "POST",
            headers: {
                Accept: "application/json",
                "Content-Type": "application/json",
                "X-CSRFToken": form.elements.csrfmiddlewaretoken.value,
            },
            body: JSON.stringify({ subject, description }),
        });
        const data = await response.json();

        if (response.ok) {
            window.location.assign(
                form.dataset.detailUrl.replace(/0\/$/, `${data.id}/`)
            );
            return;
        }

        message.textContent = data.detail
            || Object.values(data).flat().join(" ")
            || "Could not create the ticket.";
    } catch {
        message.textContent = "Could not confirm submission. Check My Tickets before retrying.";
    }

    submit.disabled = false;
});