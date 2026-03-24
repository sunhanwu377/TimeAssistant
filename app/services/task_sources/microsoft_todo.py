import json
from urllib import error, parse, request

from app.common.time import parse_iso_datetime, utc_now
from app.services.task_sources.base import BaseTaskSourceAdapter


class MicrosoftTodoAdapter(BaseTaskSourceAdapter):
    provider = "microsoft_todo"
    api_base = "https://graph.microsoft.com/v1.0"

    def get_capabilities(self):
        return ["pull", "push", "create", "update", "complete", "reopen", "delete"]

    def validate_config(self, auth_config, sync_config, existing_source=None):
        access_token = str((auth_config or {}).get("access_token") or "").strip()
        if not access_token and existing_source is None:
            raise ValueError("Microsoft To Do access token is required")
        todo_list_id = str((sync_config or {}).get("todo_list_id") or "").strip()
        if not todo_list_id:
            raise ValueError("Microsoft To Do list id is required")
        sync_interval_minutes = (sync_config or {}).get("sync_interval_minutes", 5)
        try:
            sync_interval_minutes = int(sync_interval_minutes)
        except (TypeError, ValueError):
            raise ValueError("sync_interval_minutes must be an integer")
        if sync_interval_minutes < 1:
            raise ValueError("sync_interval_minutes must be greater than or equal to 1")

    def pull_changes(self, task_source):
        payload = self._request_json(
            "GET",
            self._tasks_path(task_source),
            task_source,
        )
        tasks = payload.get("value") if isinstance(payload, dict) else None
        if not isinstance(tasks, list):
            return []
        return [self._normalize_remote_task(item) for item in tasks]

    def create_remote_task(self, task_source, task):
        payload = self._request_json(
            "POST",
            self._tasks_path(task_source),
            task_source,
            body=self._build_task_payload(task),
        )
        return self._normalize_remote_task(payload)

    def update_remote_task(self, task_source, task, link):
        payload = self._request_json(
            "PATCH",
            self._task_path(task_source, link.external_id),
            task_source,
            body=self._build_task_payload(task),
        )
        return self._normalize_remote_task(payload)

    def complete_remote_task(self, task_source, task, link):
        payload = self._request_json(
            "PATCH",
            self._task_path(task_source, link.external_id),
            task_source,
            body={
                "status": "completed",
                "completedDateTime": self._to_graph_datetime(task.completed_at or utc_now()),
            },
        )
        return self._normalize_remote_task(payload)

    def reopen_remote_task(self, task_source, task, link):
        payload = self._request_json(
            "PATCH",
            self._task_path(task_source, link.external_id),
            task_source,
            body={
                "status": "notStarted",
            },
        )
        return self._normalize_remote_task(payload)

    def delete_remote_task(self, task_source, task, link):
        self._request_no_content(
            "DELETE",
            self._task_path(task_source, link.external_id),
            task_source,
        )
        return {"id": str(link.external_id), "deleted": True}

    def _tasks_path(self, task_source):
        todo_list_id = str(task_source.sync_config.get("todo_list_id") or "").strip()
        if not todo_list_id:
            raise ValueError("Microsoft To Do list id is required")
        return "/me/todo/lists/{0}/tasks".format(parse.quote(todo_list_id, safe=""))

    def _task_path(self, task_source, external_id):
        return self._tasks_path(task_source) + "/{0}".format(parse.quote(str(external_id), safe=""))

    def _build_task_payload(self, task):
        body = {
            "title": str(task.title or "").strip()[:255],
            "status": "completed" if task.status == "completed" else "notStarted",
            "importance": self._map_priority_to_importance(task.priority),
            "categories": [str(tag or "").strip() for tag in task.tags if str(tag or "").strip()],
        }
        if task.description:
            body["body"] = {
                "content": task.description[:2048],
                "contentType": "text",
            }
        if task.start_at:
            body["startDateTime"] = self._to_graph_datetime(task.start_at)
        if task.due_date:
            body["dueDateTime"] = self._to_graph_datetime(task.due_date)
        notify_at = task.get_notify_at()
        if task.notify_enabled and notify_at:
            body["isReminderOn"] = True
            body["reminderDateTime"] = self._to_graph_datetime(notify_at)
        else:
            body["isReminderOn"] = False
        if task.status == "completed":
            body["completedDateTime"] = self._to_graph_datetime(task.completed_at or utc_now())
        return body

    def _normalize_remote_task(self, payload):
        if not isinstance(payload, dict):
            raise ValueError("Invalid Microsoft To Do task payload")
        return {
            "external_id": str(payload.get("id")),
            "title": str(payload.get("title") or "").strip(),
            "description": self._extract_body_text(payload.get("body")),
            "status": "completed" if str(payload.get("status") or "").lower() == "completed" else "pending",
            "completed": str(payload.get("status") or "").lower() == "completed",
            "start_at": self._parse_graph_datetime(payload.get("startDateTime")),
            "due_date": self._parse_graph_datetime(payload.get("dueDateTime")),
            "priority": self._map_importance_to_priority(payload.get("importance")),
            "notify_enabled": bool(payload.get("isReminderOn")),
            "notify_offset_minutes": self._derive_notify_offset_minutes(payload),
            "tags": payload.get("categories") or [],
            "raw": payload,
            "external_updated_at": self._parse_updated_at(payload),
        }

    def _extract_body_text(self, payload):
        if not isinstance(payload, dict):
            return None
        content = str(payload.get("content") or "").strip()
        return content or None

    def _derive_notify_offset_minutes(self, payload):
        if not payload.get("isReminderOn"):
            return None
        reminder_at = self._parse_graph_datetime(payload.get("reminderDateTime"))
        due_date = self._parse_graph_datetime(payload.get("dueDateTime"))
        start_at = self._parse_graph_datetime(payload.get("startDateTime"))
        reference = due_date or start_at
        if reminder_at is None or reference is None:
            return None
        minutes = int((reference - reminder_at).total_seconds() / 60)
        if minutes < 0:
            return None
        return minutes

    def _parse_graph_datetime(self, payload):
        if not isinstance(payload, dict):
            return None
        date_time = str(payload.get("dateTime") or "").strip()
        if not date_time:
            return None
        time_zone = str(payload.get("timeZone") or "UTC").strip() or "UTC"
        if date_time.endswith("Z") or "+" in date_time[10:] or "-" in date_time[10:]:
            value = date_time
        else:
            value = date_time + "Z" if time_zone.upper() == "UTC" else date_time
        try:
            return parse_iso_datetime(value)
        except ValueError:
            return None

    def _to_graph_datetime(self, value):
        if value is None:
            return None
        return {
            "dateTime": value.strftime("%Y-%m-%dT%H:%M:%S"),
            "timeZone": "UTC",
        }

    def _map_priority_to_importance(self, priority):
        mapping = {
            "q1": "high",
            "high": "high",
            "q2": "normal",
            "medium": "normal",
            "q3": "low",
            "low": "low",
            "q4": "low",
        }
        return mapping.get(priority, "normal")

    def _map_importance_to_priority(self, importance):
        mapping = {
            "high": "q1",
            "normal": "q2",
            "low": "q4",
        }
        return mapping.get(str(importance or "").lower(), "q4")

    def _parse_updated_at(self, payload):
        value = payload.get("lastModifiedDateTime") or payload.get("completedDateTime")
        if isinstance(value, dict):
            parsed = self._parse_graph_datetime(value)
            return parsed or utc_now()
        if not value:
            return utc_now()
        try:
            return parse_iso_datetime(str(value))
        except ValueError:
            return utc_now()

    def _build_headers(self, task_source):
        token = str(task_source.auth_config.get("access_token") or "").strip()
        if not token:
            raise ValueError("Microsoft To Do access token is required")
        return {
            "Authorization": "Bearer {0}".format(token),
            "Content-Type": "application/json",
        }

    def _request_json(self, method, path, task_source, body=None):
        url = self.api_base + path
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
        req = request.Request(
            url,
            data=data,
            headers=self._build_headers(task_source),
            method=method,
        )
        try:
            with request.urlopen(req, timeout=20) as response:
                text = response.read().decode("utf-8").strip()
                if not text:
                    return None
                return json.loads(text)
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore").strip()
            raise ValueError(detail or "Microsoft To Do request failed with HTTP {0}".format(exc.code))
        except error.URLError as exc:
            raise ValueError("Microsoft To Do request failed: {0}".format(exc.reason))

    def _request_no_content(self, method, path, task_source):
        req = request.Request(
            self.api_base + path,
            headers=self._build_headers(task_source),
            method=method,
        )
        try:
            with request.urlopen(req, timeout=20):
                return None
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore").strip()
            raise ValueError(detail or "Microsoft To Do request failed with HTTP {0}".format(exc.code))
        except error.URLError as exc:
            raise ValueError("Microsoft To Do request failed: {0}".format(exc.reason))
