"""Audit log: who did what, per organization."""

from backend.app.models import AuditEvent


def audit(db, user, action, target=None, details=None):
    db.add(AuditEvent(
        org_id=user.org_id, user_id=user.id,
        action=action, target=target, details=details,
    ))
