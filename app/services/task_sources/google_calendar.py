from datetime import datetime, timezone
from urllib import error, request

from app.common.time import to_utc_naive, utc_now
from app.services.task_sources.base import BaseTaskSourceAdapter


class GoogleCalendarIcsAdapter(BaseTaskSourceAdapter):
    provider = "google_calendar"

    def get_capabilities(self):
        return ["pull", "import_tasks"]

    def validate_config(self, auth_config, sync_config, existing_source=None):
        feed_url = str((sync_config or {}).get("feed_url") or "").strip()
        if not feed_url:
            raise ValueError("Google Calendar 订阅地址不能为空")
        if not feed_url.startswith(("http://", "https://")):
            raise ValueError("Google Calendar 订阅地址必须是 http 或 https")
        sync_interval_minutes = (sync_config or {}).get("sync_interval_minutes", 5)
        try:
            sync_interval_minutes = int(sync_interval_minutes)
        except (TypeError, ValueError):
            raise ValueError("sync_interval_minutes must be an integer")
        if sync_interval_minutes < 1:
            raise ValueError("sync_interval_minutes must be greater than or equal to 1")
        lookback_days = (sync_config or {}).get("lookback_days", 7)
        try:
            lookback_days = int(lookback_days)
        except (TypeError, ValueError):
            raise ValueError("lookback_days must be an integer")
        if lookback_days < 0:
            raise ValueError("lookback_days must be greater than or equal to 0")

    def pull_changes(self, task_source):
        ics_text = self._fetch_ics(task_source)
        return self._parse_ics(ics_text)

    def create_remote_task(self, task_source, task):
        raise ValueError("Google Calendar 订阅仅支持单向同步")

    def update_remote_task(self, task_source, task, link):
        raise ValueError("Google Calendar 订阅仅支持单向同步")

    def complete_remote_task(self, task_source, task, link):
        raise ValueError("Google Calendar 订阅仅支持单向同步")

    def reopen_remote_task(self, task_source, task, link):
        raise ValueError("Google Calendar 订阅仅支持单向同步")

    def delete_remote_task(self, task_source, task, link):
        raise ValueError("Google Calendar 订阅仅支持单向同步")

    def _fetch_ics(self, task_source):
        feed_url = str(task_source.sync_config.get("feed_url") or "").strip()
        if not feed_url:
            raise ValueError("Google Calendar 订阅地址不能为空")
        req = request.Request(feed_url, headers={"Accept": "text/calendar"})
        try:
            with request.urlopen(req, timeout=20) as response:
                return response.read().decode("utf-8", errors="replace")
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore").strip()
            raise ValueError(detail or "Google Calendar 订阅请求失败，HTTP {0}".format(exc.code))
        except error.URLError as exc:
            raise ValueError("Google Calendar 订阅请求失败: {0}".format(exc.reason))

    def _parse_ics(self, ics_text):
        events = []
        current = None
        component = ""
        current_alarm = None
        for line in self._unfold_ics_lines(ics_text or ""):
            if line == "BEGIN:VEVENT":
                current = {"alarms": []}
                component = "VEVENT"
                continue
            if line == "BEGIN:VTODO":
                current = {"alarms": []}
                component = "VTODO"
                continue
            if line == "BEGIN:VALARM" and current is not None:
                current_alarm = {}
                continue
            if line == "END:VALARM":
                if current is not None and current_alarm is not None:
                    current.setdefault("alarms", []).append(current_alarm)
                current_alarm = None
                continue
            if line in {"END:VEVENT", "END:VTODO"}:
                if current is not None:
                    normalized = self._normalize_component(current, component)
                    if normalized is not None:
                        events.append(normalized)
                current = None
                component = ""
                continue
            if current is None or ":" not in line:
                continue
            key, value = line.split(":", 1)
            property_name = key.split(";", 1)[0]
            target = current_alarm if current_alarm is not None else current
            target[property_name] = value
        return events

    def _normalize_component(self, payload, component):
        uid = payload.get("UID")
        description = self._normalize_text(payload.get("DESCRIPTION"))
        title = str(payload.get("SUMMARY") or "").strip()
        if not title or title.lower() == "no task":
            title = self._derive_title_from_description(description)
        if not uid or not title:
            return None

        status = "pending"
        if str(payload.get("STATUS") or "").upper() == "COMPLETED" or payload.get("COMPLETED"):
            status = "completed"

        start_value = payload.get("DTSTART")
        due_value = (
            payload.get("DUE")
            or payload.get("DTEND")
            or payload.get("DTSTART")
        )
        start_at = self._parse_ics_datetime(start_value)
        due_date = self._parse_ics_datetime(due_value or payload.get("DTEND"))
        external_updated_at = self._parse_ics_datetime(
            payload.get("LAST-MODIFIED") or payload.get("DTSTAMP")
        ) or utc_now()

        tags = []
        raw_categories = payload.get("CATEGORIES")
        if raw_categories:
            tags = [
                item.strip().lower()
                for item in raw_categories.split(",")
                if item.strip()
            ]
        notify_offset_minutes = self._extract_alarm_offset_minutes(
            payload.get("alarms") or []
        )

        return {
            "external_id": str(uid),
            "title": title[:200],
            "description": None,
            "status": status,
            "completed": status == "completed",
            "start_at": start_at,
            "due_date": due_date,
            "priority": self._map_priority(payload.get("PRIORITY")),
            "notify_enabled": notify_offset_minutes is not None,
            "notify_offset_minutes": notify_offset_minutes,
            "tags": tags,
            "raw": {
                "component": component,
                "fields": payload,
            },
            "external_updated_at": external_updated_at,
        }

    def _unfold_ics_lines(self, ics_text):
        unfolded = []
        for raw_line in ics_text.splitlines():
            line = raw_line.rstrip("\r")
            if line.startswith((" ", "\t")) and unfolded:
                unfolded[-1] += line[1:]
            else:
                unfolded.append(line)
        return unfolded

    def _normalize_text(self, value):
        text = str(value or "").strip()
        if not text:
            return None
        return text.replace("\\n", "\n")

    def _derive_title_from_description(self, description):
        if not description:
            return ""
        for line in description.splitlines():
            cleaned = line.strip()
            if cleaned:
                return cleaned
        return ""

    def _map_priority(self, priority):
        try:
            value = int(priority)
        except (TypeError, ValueError):
            return "q4"
        if value <= 3:
            return "q1"
        if value <= 5:
            return "q2"
        if value <= 7:
            return "q3"
        return "q4"

    def _extract_alarm_offset_minutes(self, alarms):
        for alarm in alarms:
            if not isinstance(alarm, dict):
                continue
            trigger = str(alarm.get("TRIGGER") or "").strip().upper()
            if not trigger.startswith("-PT"):
                continue
            if not trigger.endswith(("M", "H")):
                continue
            try:
                if trigger.endswith("M"):
                    return int(trigger[3:-1])
                return int(trigger[3:-1]) * 60
            except (TypeError, ValueError):
                continue
        return None

    def _parse_ics_datetime(self, value):
        if not value:
            return None
        normalized = str(value).strip()
        try:
            if len(normalized) == 8:
                parsed = datetime.strptime(normalized, "%Y%m%d")
                return to_utc_naive(parsed)
            if normalized.endswith("Z"):
                parsed = datetime.strptime(normalized, "%Y%m%dT%H%M%SZ")
                return parsed.replace(tzinfo=timezone.utc).astimezone(timezone.utc).replace(tzinfo=None)
            if "T" in normalized:
                parsed = datetime.strptime(normalized, "%Y%m%dT%H%M%S")
                return to_utc_naive(parsed)
        except ValueError:
            return None
        return None
