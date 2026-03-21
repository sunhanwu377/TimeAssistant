from app.extensions import db
from app.models import Task, WebhookTaskLink
from app.services.tasks import ensure_user_tags, next_sort_order
from app.services.webhooks.base import BaseWebhookHandler


class MemosWebhookHandler(BaseWebhookHandler):
    provider = "memos"
    supported_events = ("memo.created", "memo.updated", "memo.deleted")

    def handle_event(self, webhook_config, event, data, payload):
        external_id = data.get("id")
        if external_id in (None, ""):
            raise ValueError("Webhook payload missing memo id")

        external_id = str(external_id)
        link = WebhookTaskLink.query.filter_by(
            webhook_config_id=webhook_config.id,
            provider=self.provider,
            resource_type="memo",
            external_id=external_id,
        ).first()

        if event == "memo.deleted":
            return self._delete_task(link, event, payload, external_id)

        return self._upsert_task(webhook_config, link, event, data, payload, external_id)

    def _upsert_task(self, webhook_config, link, event, data, payload, external_id):
        content = (data.get("content") or "").strip()
        title = self._build_title(content, external_id)
        tags = self._build_tags(webhook_config)
        task = link.task if link is not None else None
        if task is None:
            task = Task(
                title=title,
                description=content or None,
                status="pending",
                user_id=webhook_config.user_id,
                list_id=webhook_config.list_id,
                sort_order=next_sort_order(webhook_config.user_id, webhook_config.list_id),
            )
            db.session.add(task)
            db.session.flush()
        task.title = title
        task.description = content or task.description
        task.status = "pending"

        task.set_tags(tags)
        ensure_user_tags(webhook_config.user_id, tags)

        if link is None:
            link = WebhookTaskLink(
                webhook_config_id=webhook_config.id,
                provider=self.provider,
                resource_type="memo",
                external_id=external_id,
                task_id=task.id,
            )
            db.session.add(link)

        link.task_id = task.id
        link.last_event = event
        link.set_payload(payload)
        db.session.commit()

        return {
            "provider": self.provider,
            "event": event,
            "action": "created" if event == "memo.created" else "updated",
            "task": task.to_dict(),
            "external_id": external_id,
        }

    def _delete_task(self, link, event, payload, external_id):
        if link is None or link.task is None:
            return {
                "provider": self.provider,
                "event": event,
                "action": "ignored",
                "external_id": external_id,
            }

        task_id = link.task.id
        db.session.delete(link.task)
        db.session.delete(link)
        db.session.commit()
        return {
            "provider": self.provider,
            "event": event,
            "action": "deleted",
            "task_id": task_id,
            "external_id": external_id,
        }

    def _build_title(self, content, external_id):
        if not content:
            return "Memo {0}".format(external_id)
        first_line = content.splitlines()[0].strip()
        return first_line[:200] or "Memo {0}".format(external_id)

    def _build_tags(self, webhook_config):
        default_tags = webhook_config.config.get("default_tags") or []
        normalized_tags = ["memos"]
        seen = {"memos"}
        for tag in default_tags:
            if not isinstance(tag, str):
                continue
            cleaned = tag.strip().lower()
            if cleaned and cleaned not in seen:
                normalized_tags.append(cleaned)
                seen.add(cleaned)
        return normalized_tags
