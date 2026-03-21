import re
from datetime import datetime

from app.extensions import db
from app.models import Task, WebhookTaskLink
from app.services.tasks import ensure_user_tags, next_sort_order
from app.services.webhooks.base import BaseWebhookHandler


class MemosWebhookHandler(BaseWebhookHandler):
    """Convert Memos webhook payloads into internal task operations.

    The current integration intentionally only consumes checklist rows inside
    `data.content`. Each `+ [ ]` or `+ [x]` row becomes its own task so later
    memo edits can synchronize task status item-by-item.
    """
    provider = "memos"
    supported_events = ("memo.created", "memo.updated", "memo.deleted")
    todo_pattern = re.compile(r"^\+\s\[( |x|X)\]\s+(.+?)\s*$")

    def handle_event(self, webhook_config, event, data, payload):
        """Route one Memos event to create, update or delete sync."""
        external_id = data.get("id")
        if external_id in (None, ""):
            raise ValueError("Webhook payload missing memo id")

        external_id = str(external_id)
        links = self._get_links(webhook_config.id, external_id)

        if event == "memo.deleted":
            return self._delete_tasks(links, event, external_id)

        todo_items = self._extract_todo_items(data.get("content"))
        if not todo_items:
            return {
                "provider": self.provider,
                "event": event,
                "action": "ignored",
                "external_id": external_id,
                "tasks": [],
            }

        return self._sync_tasks(webhook_config, links, event, payload,
                                external_id, todo_items)

    def _sync_tasks(self, webhook_config, links, event, payload, external_id,
                    todo_items):
        # One memo can contain multiple checklist rows, so keep a stable
        # "memo_id:line_index" link for each row.
        """Upsert one internal task per parsed checklist row."""
        tags = self._build_tags(webhook_config)
        ensure_user_tags(webhook_config.user_id, tags)

        existing_links = {link.external_id: link for link in links}
        affected_tasks = []

        for item in todo_items:
            item_external_id = "{0}:{1}".format(external_id, item["index"])
            link = existing_links.get(item_external_id)
            task = link.task if link is not None else None

            if task is None:
                task = Task(
                    title=item["title"],
                    description=item["title"],
                    user_id=webhook_config.user_id,
                    list_id=webhook_config.list_id,
                    sort_order=next_sort_order(webhook_config.user_id,
                                               webhook_config.list_id),
                )
                db.session.add(task)
                db.session.flush()

            task.title = item["title"]
            task.description = item["title"]
            task.status = "completed" if item["completed"] else "pending"
            task.completed_at = datetime.utcnow(
            ) if item["completed"] else None
            task.set_tags(tags)

            if link is None:
                link = WebhookTaskLink(
                    webhook_config_id=webhook_config.id,
                    provider=self.provider,
                    resource_type="memo_todo",
                    external_id=item_external_id,
                    task_id=task.id,
                )
                db.session.add(link)

            link.task_id = task.id
            link.last_event = event
            link.set_payload(payload)
            affected_tasks.append(task.to_dict())

        db.session.commit()

        return {
            "provider": self.provider,
            "event": event,
            "action": "created" if event == "memo.created" else "updated",
            "tasks": affected_tasks,
            "external_id": external_id,
        }

    def _delete_tasks(self, links, event, external_id):
        """Delete all internal tasks derived from one memo."""
        if not links:
            return {
                "provider": self.provider,
                "event": event,
                "action": "ignored",
                "external_id": external_id,
            }

        deleted_task_ids = []
        for link in links:
            if link.task is not None:
                deleted_task_ids.append(link.task.id)
                db.session.delete(link.task)
            db.session.delete(link)
        db.session.commit()
        return {
            "provider": self.provider,
            "event": event,
            "action": "deleted",
            "task_ids": deleted_task_ids,
            "external_id": external_id,
        }

    def _get_links(self, webhook_config_id, external_id):
        """Load all row-level task links previously created from one memo."""
        prefix = "{0}:".format(external_id)
        return (WebhookTaskLink.query.filter_by(
            webhook_config_id=webhook_config_id,
            provider=self.provider,
            resource_type="memo_todo",
        ).filter(WebhookTaskLink.external_id.like(prefix + "%")).order_by(
            WebhookTaskLink.external_id.asc()).all())

    def _extract_todo_items(self, content):
        """Extract checklist rows from memo content.

        Only `+ [ ] title` and `+ [x] title` rows are considered actionable.
        Plain memo text is ignored by design.
        """
        items = []
        for index, raw_line in enumerate((content or "").splitlines()):
            match = self.todo_pattern.match(raw_line.strip())
            if match is None:
                continue
            items.append({
                "index": index,
                "completed": match.group(1).lower() == "x",
                "title": match.group(2).strip()[:200],
            })
        return items

    def _build_tags(self, webhook_config):
        """Compose provider default tags plus configured integration tags."""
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
