from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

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


class CustomerInvitationForm(forms.Form):
    email = forms.EmailField(label="Customer email")


class CustomerSignupForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "first_name", "last_name")
