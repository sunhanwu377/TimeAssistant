import json
from urllib import error, parse, request

from app.common.time import parse_iso_datetime, serialize_datetime, utc_now
from app.services.task_sources.base import BaseTaskSourceAdapter


class TodoistAdapter(BaseTaskSourceAdapter):
    provider = "todoist"
    api_base = "https://api.todoist.com/api/v1"

    def get_capabilities(self):
        return ["pull", "push", "create", "update", "complete", "reopen", "delete"]

    def validate_config(self, auth_config, sync_config, existing_source=None):
        token = str((auth_config or {}).get("token") or "").strip()
        if not token and existing_source is None:
            raise ValueError("Todoist token is required")
        project_id = (sync_config or {}).get("project_id")
        if project_id not in (None, ""):
            try:
                int(project_id)
            except (TypeError, ValueError):
                raise ValueError("project_id must be an integer")
        sync_interval_minutes = (sync_config or {}).get("sync_interval_minutes", 5)
        if sync_interval_minutes not in (None, ""):
            try:
                sync_interval_minutes = int(sync_interval_minutes)
            except (TypeError, ValueError):
                raise ValueError("sync_interval_minutes must be an integer")
            if sync_interval_minutes < 1:
                raise ValueError("sync_interval_minutes must be greater than or equal to 1")

    def pull_changes(self, task_source):
        sync_config = task_source.sync_config
        query = {}
        if sync_config.get("project_id") not in (None, ""):
            query["project_id"] = str(sync_config["project_id"])
        payload = self._request_json(
            "GET",
            "/tasks",
            task_source,
            query=query,
        )
        if not isinstance(payload, list):
            if isinstance(payload, dict) and isinstance(payload.get("results"), list):
                payload = payload["results"]
            else:
                return []
        return [self._normalize_remote_task(item) for item in payload]

    def create_remote_task(self, task_source, task):
        body = self._build_task_payload(task_source, task, include_project=True)
        payload = self._request_json("POST", "/tasks", task_source, body=body)
        return self._normalize_remote_task(payload)

    def update_remote_task(self, task_source, task, link):
        body = self._build_task_payload(task_source, task, include_project=False)
        if not body:
            return self.get_remote_task(task_source, link.external_id)
        payload = self._request_json(
            "POST",
            "/tasks/{0}".format(link.external_id),
            task_source,
            body=body,
        )
        if payload in (None, ""):
            return self.get_remote_task(task_source, link.external_id)
        return self._normalize_remote_task(payload)

    def complete_remote_task(self, task_source, task, link):
        self._request_no_content(
            "POST",
            "/tasks/{0}/close".format(link.external_id),
            task_source,
        )
        return {"id": str(link.external_id), "is_completed": True}

    def reopen_remote_task(self, task_source, task, link):
        self._request_no_content(
            "POST",
            "/tasks/{0}/reopen".format(link.external_id),
            task_source,
        )
        return {"id": str(link.external_id), "is_completed": False}

    def delete_remote_task(self, task_source, task, link):
        self._request_no_content(
            "DELETE",
            "/tasks/{0}".format(link.external_id),
            task_source,
        )
        return {"id": str(link.external_id), "deleted": True}

    def get_remote_task(self, task_source, external_id):
        payload = self._request_json(
            "GET",
            "/tasks/{0}".format(external_id),
            task_source,
        )
        return self._normalize_remote_task(payload)

    def _build_task_payload(self, task_source, task, include_project):
        body = {}
        content = str(task.title or "").strip()
        if content:
            body["content"] = content[:255]
        if task.description:
            body["description"] = task.description[:1024]

        if task.due_date:
            body["due_datetime"] = serialize_datetime(task.due_date)
        elif task.start_at:
            body["due_datetime"] = serialize_datetime(task.start_at)

        priority_map = {
            "q1": 4,
            "high": 4,
            "q2": 3,
            "medium": 3,
            "q3": 2,
            "low": 1,
            "q4": 1,
        }
        body["priority"] = priority_map.get(task.priority, 1)

        labels = []
        for tag in task.tags:
            cleaned = str(tag or "").strip()
            if cleaned:
                labels.append(cleaned)
        if labels:
            body["labels"] = labels

        if include_project:
            project_id = task_source.sync_config.get("project_id")
            if project_id not in (None, ""):
                body["project_id"] = str(project_id)
        return body

    def _normalize_remote_task(self, payload):
        if not isinstance(payload, dict):
            raise ValueError("Invalid Todoist task payload")
        due_payload = payload.get("due") or {}
        due_value = (
            due_payload.get("datetime")
            or due_payload.get("date")
            or payload.get("due_datetime")
        )
        due_date = None
        if due_value:
            try:
                due_date = parse_iso_datetime(due_value)
            except ValueError:
                due_date = None
        return {
            "external_id": str(payload.get("id")),
            "title": str(payload.get("content") or "").strip(),
            "description": payload.get("description") or None,
            "status": "completed" if self._is_completed(payload) else "pending",
            "completed": self._is_completed(payload),
            "due_date": due_date,
            "priority": self._map_priority(payload.get("priority")),
            "tags": payload.get("labels") or [],
            "raw": payload,
            "external_updated_at": self._parse_updated_at(payload),
        }

    def _map_priority(self, priority):
        mapping = {
            4: "q1",
            3: "q2",
            2: "q3",
            1: "q4",
        }
        try:
            return mapping.get(int(priority), "q4")
        except (TypeError, ValueError):
            return "q4"

    def _build_headers(self, task_source):
        token = str(task_source.auth_config.get("token") or "").strip()
        if not token:
            raise ValueError("Todoist token is required")
        return {
            "Authorization": "Bearer {0}".format(token),
            "Content-Type": "application/json",
        }

    def _is_completed(self, payload):
        return bool(
            payload.get("checked")
            or payload.get("is_completed")
            or payload.get("completed_at")
        )

    def _parse_updated_at(self, payload):
        value = payload.get("updated_at") or payload.get("completed_at")
        if not value:
            return utc_now()
        try:
            return parse_iso_datetime(value)
        except ValueError:
            return utc_now()

    def _request_json(self, method, path, task_source, body=None, query=None):
        url = self.api_base + path
        if query:
            encoded = parse.urlencode(query)
            if encoded:
                url += "?" + encoded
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
            with request.urlopen(req, timeout=15) as response:
                text = response.read().decode("utf-8").strip()
                if not text:
                    return None
                return json.loads(text)
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore").strip()
            raise ValueError(detail or "Todoist request failed with HTTP {0}".format(exc.code))
        except error.URLError as exc:
            raise ValueError("Todoist request failed: {0}".format(exc.reason))

    def _request_no_content(self, method, path, task_source):
        url = self.api_base + path
        req = request.Request(
            url,
            headers=self._build_headers(task_source),
            method=method,
        )
        try:
            with request.urlopen(req, timeout=15):
                return None
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore").strip()
            raise ValueError(detail or "Todoist request failed with HTTP {0}".format(exc.code))
        except error.URLError as exc:
            raise ValueError("Todoist request failed: {0}".format(exc.reason))
