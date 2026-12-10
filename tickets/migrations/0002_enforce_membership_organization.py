from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("organizations", "0002_membership_organization_key"),
        ("tickets", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
                ALTER TABLE tickets_ticket
                ADD CONSTRAINT ticket_requester_same_organization_fk
                    FOREIGN KEY (requester_id, organization_id)
                    REFERENCES organizations_membership (id, organization_id),
                ADD CONSTRAINT ticket_assignee_same_organization_fk
                    FOREIGN KEY (assignee_id, organization_id)
                    REFERENCES organizations_membership (id, organization_id);
            """,
            reverse_sql="""
                ALTER TABLE tickets_ticket
                DROP CONSTRAINT ticket_assignee_same_organization_fk,
                DROP CONSTRAINT ticket_requester_same_organization_fk;
            """,
        ),
    ]