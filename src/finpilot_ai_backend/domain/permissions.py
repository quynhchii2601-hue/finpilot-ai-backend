"""Business roles and the minimum permissions assigned by the SRS use-case matrix."""

from enum import StrEnum


class BusinessRole(StrEnum):
    OWNER = "business_owner"
    CHIEF_ACCOUNTANT = "chief_accountant"
    ACCOUNTING_STAFF = "accounting_staff"


class Permission(StrEnum):
    VIEW_DASHBOARD = "view_dashboard"
    VIEW_DOCUMENTS = "view_documents"
    VIEW_REPORTS = "view_reports"
    UPLOAD_DOCUMENTS = "upload_documents"
    PROCESS_DOCUMENTS = "process_documents"
    VIEW_LEDGER = "view_ledger"
    VIEW_RECONCILIATION = "view_reconciliation"
    VIEW_STATEMENTS = "view_statements"
    MANAGE_MEMBERS = "manage_members"
    AUTHORIZE_FULL_AUTO = "authorize_full_auto"
    VIEW_AUTO_POSTING_HISTORY = "view_auto_posting_history"
    EDIT_DRAFT_JOURNALS = "edit_draft_journals"
    APPROVE_JOURNALS = "approve_journals"
    MANAGE_LEDGER = "manage_ledger"
    PERFORM_RECONCILIATION = "perform_reconciliation"
    CONFIRM_STATEMENTS = "confirm_statements"
    CONFIGURE_ACCOUNTING = "configure_accounting"
    CONFIRM_AUTOMATION_POLICY = "confirm_automation_policy"


_READ_AND_DOCUMENT_PERMISSIONS = frozenset(
    {
        Permission.VIEW_DASHBOARD,
        Permission.VIEW_DOCUMENTS,
        Permission.VIEW_REPORTS,
        Permission.UPLOAD_DOCUMENTS,
        Permission.PROCESS_DOCUMENTS,
        Permission.VIEW_LEDGER,
        Permission.VIEW_RECONCILIATION,
        Permission.VIEW_STATEMENTS,
        Permission.VIEW_AUTO_POSTING_HISTORY,
    }
)

ROLE_PERMISSIONS: dict[BusinessRole, frozenset[Permission]] = {
    BusinessRole.OWNER: _READ_AND_DOCUMENT_PERMISSIONS
    | {Permission.MANAGE_MEMBERS, Permission.AUTHORIZE_FULL_AUTO},
    BusinessRole.CHIEF_ACCOUNTANT: _READ_AND_DOCUMENT_PERMISSIONS
    | {
        Permission.EDIT_DRAFT_JOURNALS,
        Permission.APPROVE_JOURNALS,
        Permission.MANAGE_LEDGER,
        Permission.PERFORM_RECONCILIATION,
        Permission.CONFIRM_STATEMENTS,
        Permission.CONFIGURE_ACCOUNTING,
        Permission.CONFIRM_AUTOMATION_POLICY,
    },
    BusinessRole.ACCOUNTING_STAFF: _READ_AND_DOCUMENT_PERMISSIONS
    | {Permission.EDIT_DRAFT_JOURNALS, Permission.PERFORM_RECONCILIATION},
}


def has_permission(role: BusinessRole | str, permission: Permission) -> bool:
    try:
        resolved_role = BusinessRole(role)
    except ValueError:
        return False
    return permission in ROLE_PERMISSIONS[resolved_role]
