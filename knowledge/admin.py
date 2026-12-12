from django.contrib import admin

from .models import KnowledgeDocument, KnowledgeRevision


@admin.register(KnowledgeDocument)
class KnowledgeDocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "organization", "slug", "created_at")
    list_filter = ("organization",)
    list_select_related = ("organization",)
    search_fields = ("title", "slug")


@admin.register(KnowledgeRevision)
class KnowledgeRevisionAdmin(admin.ModelAdmin):
    list_display = ("document", "number", "status", "created_at")
    list_filter = ("status", "document__organization")
    list_select_related = ("document",)

    def get_readonly_fields(self, request, obj=None):
        if obj is not None:
            return ("document", "number", "status")
        return ("status",)

    def has_change_permission(self, request, obj=None):
        if obj is not None and obj.status != KnowledgeRevision.Status.DRAFT:
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return False