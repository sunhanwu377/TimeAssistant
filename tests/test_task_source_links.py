from datetime import datetime

from app.models.task_source_link import TaskSourceLink


def test_task_source_link_set_payload_serializes_datetime_values():
    link = TaskSourceLink()

    link.set_payload(
        {
            "external_updated_at": datetime(2026, 4, 2, 21, 17, 14),
            "nested": {
                "completed_at": datetime(2026, 4, 3, 8, 30, 0),
            },
        }
    )

    payload = link.payload
    assert isinstance(payload["external_updated_at"], str)
    assert "T" in payload["external_updated_at"]
    assert isinstance(payload["nested"]["completed_at"], str)
    assert "T" in payload["nested"]["completed_at"]
