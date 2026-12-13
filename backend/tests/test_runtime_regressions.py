from types import SimpleNamespace

import pytest

from app.db.models import (
    ApprovalRequest,
    DemoEmailDraft,
    OrganizationPolicy,
    QueueJob,
    WorkflowTemplate,
)
from app.db.seed import seed_database
from app.db.session import SessionLocal, init_db
from app.queueing import retry_failed_job
from app.workflows.dag import PersistedDAGScheduler, validate_dag


def _seeded_db():
    init_db(drop_existing=True)
    db = SessionLocal()
    seed_database(db)
    return db


def test_failed_queue_job_cannot_retry_past_max_attempts(monkeypatch):
    db = _seeded_db()
    try:
        exhausted = QueueJob(
            organization_id="demo-org",
            status="failed",
            attempts=3,
            max_attempts=3,
        )
        db.add(exhausted)
        db.commit()

        with pytest.raises(ValueError, match="max_attempts"):
            retry_failed_job(db, exhausted.id)

        retryable = QueueJob(
            organization_id="demo-org",
            status="failed",
            attempts=2,
            max_attempts=3,
        )
        db.add(retryable)
        db.commit()
        monkeypatch.setattr(
            "app.queueing.get_settings",
            lambda: SimpleNamespace(local_sync_worker=False),
        )

        assert retry_failed_job(db, retryable.id).status == "queued"
    finally:
        db.close()


def test_custom_connector_action_is_approval_gated_and_executes_after_approval():
    db = _seeded_db()
    try:
        definition = {
            "nodes": [
                {
                    "node_id": "export",
                    "node_type": "connector_action",
                    "config": {
                        "connector_id": "email_demo",
                        "action": "create_draft",
                    },
                }
            ],
            "edges": [],
        }
        assert validate_dag(definition) == []
        assert validate_dag(
            {
                "nodes": [
                    {
                        "node_id": "bad",
                        "node_type": "connector_action",
                        "config": {
                            "connector_id": "missing",
                            "action": "send",
                        },
                    }
                ]
            }
        )

        policy = (
            db.query(OrganizationPolicy)
            .filter_by(organization_id="demo-org", is_default=True)
            .one()
        )
        policy.allowed_template_slugs = [
            *(policy.allowed_template_slugs or []),
            "custom_connector_gate",
        ]
        template = WorkflowTemplate(
            organization_id="demo-org",
            slug="custom_connector_gate",
            name="Custom connector gate",
            description="Regression fixture",
            definition_json=definition,
        )
        db.add(template)
        db.commit()
        db.refresh(template)

        before = db.query(DemoEmailDraft).count()
        scheduler = PersistedDAGScheduler(db, "demo-org", "admin@example.com", "admin")
        run = scheduler.create_run(
            template,
            {"to": "reviewer@example.com", "subject": "Approved draft"},
        )
        run = scheduler.run_until_blocked(run)

        assert run.status == "waiting_for_approval"
        assert db.query(DemoEmailDraft).count() == before
        step = run.steps[0]
        assert step.status == "waiting_for_approval"
        approval = (
            db.query(ApprovalRequest)
            .filter_by(workflow_run_id=run.id, status="pending")
            .one()
        )
        assert approval.payload["node_id"] == "export"

        approval.status = "approved"
        db.commit()
        run = scheduler.approve_and_resume(approval, True, "Reviewed")

        assert run.status == "completed"
        assert db.query(DemoEmailDraft).count() == before + 1
        assert (
            db.query(ApprovalRequest).filter_by(id=approval.id).one().status
            == "approved"
        )
    finally:
        db.close()
