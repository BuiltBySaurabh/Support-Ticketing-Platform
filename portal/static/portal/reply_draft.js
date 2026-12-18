const draftPanel = document.querySelector("#reply-draft");
const draftForm = draftPanel.closest("form");
const suggestButton = document.querySelector("#suggest-reply");
const useButton = document.querySelector("#use-draft");
const draftMessage = document.querySelector("#draft-message");
const preview = document.querySelector("#draft-preview");
const draftText = document.querySelector("#draft-text");
const sources = document.querySelector("#draft-sources");
const sourceList = document.querySelector("#draft-source-list");

const fallbackMessages = {
    no_sources: "There are no indexed knowledge passages for this ticket.",
    low_relevance: "The available passages are too weak a match for a draft.",
    insufficient_context: "The available passages do not support a reply.",
    relevance_unavailable: "The knowledge relevance check is unavailable.",
    unsafe_context: "The input safety check flagged the ticket or a passage.",
    unsafe_draft: "The output safety check withheld the draft.",
    timeout: "Ollama took too long to respond.",
    unavailable: "The draft service is unavailable.",
};

suggestButton.addEventListener("click", async () => {
    suggestButton.disabled = true;
    preview.hidden = true;
    draftText.textContent = "";
    sources.hidden = true;
    sources.open = false;
    sourceList.replaceChildren();
    draftMessage.textContent = "Generating a reply draft…";

    try {
        const response = await fetch(draftPanel.dataset.url, {
            method: "POST",
            headers: {
                Accept: "application/json",
                "Content-Type": "application/json",
                "X-CSRFToken": draftForm.elements.csrfmiddlewaretoken.value,
            },
            body: "{}",
        });

        if (!response.ok) {
            draftMessage.textContent = "Could not request a draft. You can still write a reply.";
            return;
        }

        const data = await response.json();
        for (const source of data.sources ?? []) {
            const item = document.createElement("li");
            item.className = "ticket-text";
            item.textContent = source.text;
            sourceList.append(item);
        }
        sources.hidden = sourceList.childElementCount === 0;

        if (data.draft_status === "generated" && data.suggestion?.trim()) {
            draftText.textContent = data.suggestion;
            preview.hidden = false;
            draftMessage.textContent = "Review the suggested reply before using it.";
        } else {
            draftMessage.textContent = (
                fallbackMessages[data.draft_status] ?? "No draft is available."
            ) + " You can still write a reply.";
        }
    } catch {
        draftMessage.textContent = "Could not load a draft. You can still write a reply.";
    } finally {
        suggestButton.disabled = false;
    }
});

useButton.addEventListener("click", () => {
    const visibility = draftForm.elements.namedItem("visibility");
    const body = draftForm.elements.namedItem("body");

    if (visibility.value !== "public") {
        draftMessage.textContent = "Select Public reply to use the suggested draft.";
        return;
    }

    if (body.value.trim()) {
        draftMessage.textContent = "The message already contains text. Clear it before using the draft.";
        return;
    }

    body.value = draftText.textContent;
    body.focus();
    draftMessage.textContent = "Draft copied. Review it, then click Post message when ready.";
});