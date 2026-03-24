import re

from app.common.time import utc_now
from app.extensions import db
from app.models import Task, TaskSourceLink
from app.services.tasks import ensure_user_tags, next_sort_order
from app.services.webhooks.base import BaseWebhookHandler


class MemosWebhookHandler(BaseWebhookHandler):
    """Convert Memos webhook payloads into internal task operations.

    The integration always imports actionable memos. Incoming Memos tags are
    mapped into TimeAssistant task tags when present. Checklist-style memos
    expand into one task per row; plain memos become a single task.
    """
    provider = "memos"
    supported_events = ("memo.created", "memo.updated", "memo.deleted")
    todo_pattern = re.compile(r"^[+-]\s\[( |x|X)\]\s+(.+?)\s*$")

    def validate_payload(self, payload):
        if not isinstance(payload, dict):
            raise ValueError("Webhook payload must be a JSON object")

        event = payload.get("event") or payload.get("activityType")
        if isinstance(event, str) and event.startswith("memos."):
            event = event[len("memos."):]
        data = payload.get("data")
        if not isinstance(data, dict):
            memo = payload.get("memo")
            if isinstance(memo, dict):
                data = dict(memo)
                if data.get("id") in (None, ""):
                    if data.get("uid") not in (None, ""):
                        data["id"] = str(data["uid"])
                    elif data.get("name"):
                        data["id"] = str(data["name"])

        if not event:
            raise ValueError("Webhook payload missing event")
        if event not in self.supported_events:
            raise ValueError("Unsupported event: {0}".format(event))
        if not isinstance(data, dict):
            raise ValueError("Webhook payload missing data")

        return event, data

    def handle_event(self, task_source, event, data, payload):
        """Route one Memos event to create, update or delete sync."""
        external_id = data.get("id")
        if external_id in (None, ""):
            raise ValueError("Webhook payload missing memo id")

        external_id = str(external_id)
        links = self._get_links(task_source.id, external_id)

        if event == "memo.deleted":
            return self._delete_tasks(links, event, external_id)

        memo_tags = self._extract_memo_tags(data)
        todo_items = self._extract_task_items(data.get("content"))
        if not todo_items:
            return {
                "provider": self.provider,
                "event": event,
                "action": "ignored",
                "external_id": external_id,
                "tasks": [],
            }

        return self._sync_tasks(task_source, links, event, payload,
                                external_id, todo_items, memo_tags)

    def _sync_tasks(self, task_source, links, event, payload, external_id,
                    todo_items, memo_tags):
        # One memo can contain multiple checklist rows, so keep a stable
        # "memo_id:line_index" link for each row.
        """Upsert one internal task per parsed checklist row."""
        tags = self._build_tags(task_source, memo_tags)
        ensure_user_tags(task_source.user_id, tags)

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
                    user_id=task_source.user_id,
                    list_id=task_source.list_id,
                    sort_order=next_sort_order(task_source.user_id,
                                               task_source.list_id),
                    source_kind=task_source.source_type,
                    source_provider=task_source.provider,
                    source_label=task_source.name,
                    source_external_id=item_external_id,
                    source_sync_mode=task_source.sync_mode,
                    source_task_source_id=task_source.id,
                    created_via="task_source",
                )
                db.session.add(task)
                db.session.flush()

            task.title = item["title"]
            task.description = item["description"]
            task.status = "completed" if item["completed"] else "pending"
            task.completed_at = utc_now() if item["completed"] else None
            task.set_tags(tags)
            task.source_kind = task_source.source_type
            task.source_provider = task_source.provider
            task.source_label = task_source.name
            task.source_external_id = item_external_id
            task.source_sync_mode = task_source.sync_mode
            task.source_task_source_id = task_source.id
            task.created_via = "task_source"

            if link is None:
                link = TaskSourceLink(
                    task_source_id=task_source.id,
                    resource_type="memo_todo",
                    external_id=item_external_id,
                    external_parent_id=external_id,
                    task_id=task.id,
                )
                db.session.add(link)

            link.task_id = task.id
            link.last_event = event
            link.last_sync_direction = "pull"
            link.last_pulled_at = utc_now()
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

    def _get_links(self, task_source_id, external_id):
        """Load all row-level task links previously created from one memo."""
        prefix = "{0}:".format(external_id)
        return (TaskSourceLink.query.filter_by(
            task_source_id=task_source_id,
            resource_type="memo_todo",
        ).filter(TaskSourceLink.external_id.like(prefix + "%")).order_by(
            TaskSourceLink.external_id.asc()).all())

    def _extract_task_items(self, content):
        """Extract task items from memo content.

        Checklist rows still expand into multiple tasks. If no checklist rows
        are found, a plain memo becomes one pending task.
        """
        raw_lines = (content or "").splitlines()
        items = []
        cleaned_lines = []

        for index, raw_line in enumerate(raw_lines):
            stripped = raw_line.strip()
            if not stripped:
                continue
            if stripped.startswith("#"):
                continue
            match = self.todo_pattern.match(stripped)
            if match is not None:
                items.append({
                    "index": index,
                    "completed": match.group(1).lower() == "x",
                    "title": match.group(2).strip()[:200],
                    "description": match.group(2).strip()[:200],
                })
                continue
            cleaned_lines.append(stripped)

        if items:
            return items
        if not cleaned_lines:
            return []

        normalized_content = "\n".join(cleaned_lines)[:1000]
        return [{
            "index": 0,
            "completed": False,
            "title": cleaned_lines[0][:200],
            "description": normalized_content,
        }]

    def _extract_memo_tags(self, data):
        raw_tags = data.get("tags")
        if not isinstance(raw_tags, list):
            return []

        normalized_tags = []
        seen = set()
        for tag in raw_tags:
            if isinstance(tag, dict):
                value = tag.get("name") or tag.get("value") or tag.get("tag")
            else:
                value = tag
            if not isinstance(value, str):
                continue
            cleaned = value.strip().lstrip("#").lower()
            if cleaned and cleaned not in seen:
                normalized_tags.append(cleaned)
                seen.add(cleaned)
        return normalized_tags

    def _build_tags(self, task_source, memo_tags):
        """Compose provider default tags plus incoming memo tags."""
        default_tags = task_source.sync_config.get("default_tags") or []
        normalized_tags = ["memos"]
        seen = {"memos"}
        for tag in list(default_tags) + list(memo_tags):
            if not isinstance(tag, str):
                continue
            cleaned = tag.strip().lower()
            if cleaned and cleaned not in seen:
                normalized_tags.append(cleaned)
                seen.add(cleaned)
        return normalized_tags
