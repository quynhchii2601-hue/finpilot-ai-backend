import pytest

from finpilot_ai_backend.domain.permissions import (
    ROLE_PERMISSIONS,
    BusinessRole,
    Permission,
    has_permission,
)


@pytest.mark.parametrize(
    ("role", "expected"),
    [
        (
            BusinessRole.OWNER,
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
                Permission.MANAGE_MEMBERS,
                Permission.AUTHORIZE_FULL_AUTO,
            },
        ),
        (
            BusinessRole.CHIEF_ACCOUNTANT,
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
                Permission.EDIT_DRAFT_JOURNALS,
                Permission.APPROVE_JOURNALS,
                Permission.MANAGE_LEDGER,
                Permission.PERFORM_RECONCILIATION,
                Permission.CONFIRM_STATEMENTS,
                Permission.CONFIGURE_ACCOUNTING,
                Permission.CONFIRM_AUTOMATION_POLICY,
            },
        ),
        (
            BusinessRole.ACCOUNTING_STAFF,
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
                Permission.EDIT_DRAFT_JOURNALS,
                Permission.PERFORM_RECONCILIATION,
            },
        ),
    ],
)
def test_role_permission_matrix_is_exact(role, expected):
    assert ROLE_PERMISSIONS[role] == expected
    assert all(has_permission(role, permission) for permission in expected)
    assert all(not has_permission(role, permission) for permission in set(Permission) - expected)


def test_unknown_role_is_denied_by_default():
    assert not has_permission("support_admin", Permission.MANAGE_LEDGER)
