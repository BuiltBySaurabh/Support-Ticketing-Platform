from django import forms

from tickets.models import Ticket


class OrganizationTicketFilterForm(forms.Form):
    status = forms.ChoiceField(
        choices=[("", "All statuses"), *Ticket.Status.choices],
        required=False,
    )
    assignee = forms.ChoiceField(required=False)
    overdue_only = forms.BooleanField(label="Overdue only", required=False)

    def __init__(self, *args, assignees, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assignee"].choices = [
            ("", "All assignees"),
            ("unassigned", "Unassigned"),
            *((str(member.pk), member.user.get_username()) for member in assignees),
        ]
