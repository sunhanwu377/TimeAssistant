from datetime import datetime as real_datetime
from email import message_from_string
from email.header import decode_header, make_header
import json
from urllib.parse import parse_qs, urlparse

import app.services.notifications as notifications_module


def test_send_bark_supports_basic_auth(monkeypatch):
    captured = {}

    class FakeResponse:
        def read(self):
            return b"ok"

    def fake_urlopen(req, timeout=10):
        captured["url"] = req.full_url
        captured["auth"] = req.get_header("Authorization")
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(notifications_module, "urlopen", fake_urlopen)

    task = type("Task", (), {"title": "Bark auth task"})()
    notifications_module._send_bark(
        task,
        {
            "base_url": "https://bark.example.com",
            "device_key": "device123",
            "username": "demo",
            "password": "secret",
        },
        "hello",
    )

    parsed = urlparse(captured["url"])
    query = parse_qs(parsed.query, keep_blank_values=True)
    assert captured["url"].startswith("https://bark.example.com/device123/?")
    assert captured["auth"] == "Basic ZGVtbzpzZWNyZXQ="
    assert captured["timeout"] == 10
    assert query["title"] == ["Bark auth task"]
    assert query["body"] == [""]
    assert query["group"] == ["TimeAssistant"]


def test_send_bark_falls_back_to_post_after_403(monkeypatch):
    requests = []

    class FakeResponse:
        def read(self):
            return b"ok"

    def fake_urlopen(req, timeout=10):
        requests.append({
            "url": req.full_url,
            "method": req.get_method(),
            "data": req.data,
            "user_agent": req.get_header("User-agent"),
            "accept": req.get_header("Accept"),
            "content_type": req.get_header("Content-type"),
            "timeout": timeout,
        })
        if len(requests) == 1:
            raise notifications_module.HTTPError(
                req.full_url, 403, "Forbidden", {}, None
            )
        return FakeResponse()

    monkeypatch.setattr(notifications_module, "urlopen", fake_urlopen)

    task = type("Task", (), {
        "title": "Bark fallback",
        "description": "desc",
        "priority": "high",
    })()
    notifications_module._send_bark(
        task,
        {
            "base_url": "https://bark.example.com",
            "device_key": "device123",
        },
        "hello bark",
    )

    assert len(requests) == 2
    assert requests[0]["method"] == "GET"
    first_query = parse_qs(
        urlparse(requests[0]["url"]).query, keep_blank_values=True
    )
    assert requests[0]["url"].startswith("https://bark.example.com/device123/?")
    assert requests[0]["user_agent"] == "TimeAssistant/1.0 (+https://timeassistant.local)"
    assert requests[0]["accept"] == "application/json, text/plain, */*"
    assert first_query["title"] == ["Bark fallback"]
    assert first_query["body"] == ["desc"]
    assert first_query["group"] == ["TimeAssistant"]
    assert first_query["level"] == ["critical"]
    assert first_query["volume"] == ["5"]
    assert first_query["volumn"] == ["5"]
    assert requests[1]["method"] == "POST"
    assert requests[1]["url"] == "https://bark.example.com/device123/"
    assert requests[1]["content_type"] == "application/x-www-form-urlencoded"
    second_query = parse_qs(
        requests[1]["data"].decode("utf-8"), keep_blank_values=True
    )
    assert second_query["title"] == ["Bark fallback"]
    assert second_query["body"] == ["desc"]
    assert second_query["group"] == ["TimeAssistant"]
    assert second_query["level"] == ["critical"]
    assert second_query["volume"] == ["5"]
    assert second_query["volumn"] == ["5"]
    assert requests[1]["timeout"] == 10


def test_send_gotify_falls_back_to_header_after_403(monkeypatch):
    requests = []

    class FakeResponse:
        def read(self):
            return b'{"ok":true}'

    def fake_urlopen(req, timeout=10):
        header_map = dict(req.header_items())
        requests.append({
            "url": req.full_url,
            "method": req.get_method(),
            "data": req.data,
            "headers": header_map,
            "content_type": req.get_header("Content-type"),
            "user_agent": req.get_header("User-agent"),
            "accept": req.get_header("Accept"),
            "timeout": timeout,
        })
        if len(requests) == 1:
            raise notifications_module.HTTPError(
                req.full_url, 403, "Forbidden", {}, None
            )
        return FakeResponse()

    monkeypatch.setattr(notifications_module, "urlopen", fake_urlopen)

    task = type("Task", (), {"title": "Gotify fallback", "id": 42})()
    notifications_module._send_gotify(
        task,
        {
            "base_url": "https://gotify.example.com",
            "token": "abc123",
            "priority": 7,
        },
        "hello gotify",
    )

    assert len(requests) == 2
    assert requests[0]["method"] == "POST"
    assert requests[0]["url"] == "https://gotify.example.com/message?token=abc123"
    assert "X-gotify-key" not in requests[0]["headers"]
    assert requests[0]["content_type"] == "application/json"
    assert requests[0]["user_agent"] == "TimeAssistant/1.0 (+https://timeassistant.local)"
    assert requests[1]["method"] == "POST"
    assert requests[1]["url"] == "https://gotify.example.com/message"
    assert requests[1]["headers"]["X-gotify-key"] == "abc123"
    assert requests[1]["timeout"] == 10


def test_send_gotify_uses_concise_task_content(monkeypatch):
    requests = []

    class FakeResponse:
        def read(self):
            return b'{"ok":true}'

    def fake_urlopen(req, timeout=10):
        requests.append(json.loads(req.data.decode("utf-8")))
        return FakeResponse()

    monkeypatch.setattr(notifications_module, "urlopen", fake_urlopen)

    task = type("Task", (), {
        "title": "Gotify 简洁提醒",
        "description": "这里只保留任务描述",
        "priority": "high",
        "id": 99,
    })()
    notifications_module._send_gotify(
        task,
        {
            "base_url": "https://gotify.example.com",
            "token": "abc123",
        },
        "legacy message",
    )

    assert len(requests) == 1
    assert requests[0]["title"] == "Gotify 简洁提醒"
    assert requests[0]["message"] == "这里只保留任务描述"
    assert requests[0]["priority"] == 8


def test_send_feishu_supports_app_credentials(monkeypatch):
    requests = []

    class FakeResponse:
        def __init__(self, body):
            self._body = body

        def read(self):
            return self._body

    def fake_urlopen(req, timeout=10):
        requests.append({
            "url": req.full_url,
            "method": req.get_method(),
            "headers": dict(req.header_items()),
            "body": req.data.decode("utf-8") if req.data else "",
            "timeout": timeout,
        })
        if "tenant_access_token" in req.full_url:
            return FakeResponse(
                b'{"code":0,"tenant_access_token":"tenant-token"}'
            )
        return FakeResponse(b'{"code":0,"data":{"message_id":"om_xxx"}}')

    monkeypatch.setattr(notifications_module, "urlopen", fake_urlopen)

    notifications_module._send_feishu(
        {
            "app_id": "cli_xxx",
            "app_secret": "sec_xxx",
        },
        "hello feishu",
        default_receive_email="alice@example.com",
    )

    assert len(requests) == 2
    assert requests[0]["url"].endswith("/open-apis/auth/v3/tenant_access_token/internal")
    assert '"app_id": "cli_xxx"' in requests[0]["body"]
    assert '"app_secret": "sec_xxx"' in requests[0]["body"]
    assert requests[1]["url"].endswith("/open-apis/im/v1/messages?receive_id_type=email")
    assert requests[1]["headers"]["Authorization"] == "Bearer tenant-token"
    assert '"receive_id": "alice@example.com"' in requests[1]["body"]
    assert '"msg_type": "text"' in requests[1]["body"]


def test_upsert_and_get_notify_config(client, auth_headers):
    upsert_response = client.put(
        "/api/notify-configs/email",
        json={
            "enabled": True,
            "config": {
                "host": "smtp.example.com",
                "port": 587,
                "username": "bot@example.com",
                "password": "secret",
                "sender": "bot@example.com",
                "recipients": ["alice@example.com"],
            },
        },
        headers=auth_headers,
    )

    assert upsert_response.status_code == 200
    data = upsert_response.get_json()
    assert data["provider"] == "email"
    assert data["config"]["host"] == "smtp.example.com"

    get_response = client.get("/api/notify-configs/email",
                              headers=auth_headers)
    assert get_response.status_code == 200
    assert get_response.get_json()["config"]["recipients"] == [
        "alice@example.com"
    ]


def test_upsert_and_get_feishu_notify_config(client, auth_headers):
    upsert_response = client.put(
        "/api/notify-configs/feishu",
        json={
            "enabled": True,
            "config": {
                "app_id": "cli_xxx",
                "app_secret": "sec_xxx",
            },
        },
        headers=auth_headers,
    )

    assert upsert_response.status_code == 200
    data = upsert_response.get_json()
    assert data["provider"] == "feishu"
    assert data["config"]["app_id"] == "cli_xxx"
    assert data["config"]["app_secret"].startswith("***")

    get_response = client.get("/api/notify-configs/feishu", headers=auth_headers)
    assert get_response.status_code == 200
    assert get_response.get_json()["provider"] == "feishu"


def test_test_feishu_notify_config(client, auth_headers, monkeypatch):
    sent = {}

    def fake_send_user_message(provider, config, title, message, user=None):
        sent["provider"] = provider
        sent["config"] = config
        sent["title"] = title
        sent["message"] = message
        sent["user_email"] = getattr(user, "email", None)

    monkeypatch.setattr(
        "app.api.notifications.send_user_message",
        fake_send_user_message,
    )

    client.put(
        "/api/notify-configs/feishu",
        json={
            "enabled": True,
            "config": {"app_id": "cli_xxx", "app_secret": "sec_xxx"},
        },
        headers=auth_headers,
    )

    response = client.post(
        "/api/notify-configs/feishu/test",
        json={
            "title": "飞书联调测试",
            "message": "请确认这条测试消息已经收到。",
        },
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.get_json()["provider"] == "feishu"
    assert sent["provider"] == "feishu"
    assert sent["title"] == "飞书联调测试"
    assert sent["message"] == "请确认这条测试消息已经收到。"
    assert sent["user_email"] == "alice@example.com"


def test_send_email_uses_html_template(monkeypatch):
    captured = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout=10):
            captured["host"] = host
            captured["port"] = port
            captured["timeout"] = timeout

        def starttls(self):
            captured["starttls"] = True

        def login(self, username, password):
            captured["login"] = (username, password)

        def sendmail(self, sender, recipients, raw_message):
            captured["sender"] = sender
            captured["recipients"] = recipients
            captured["raw_message"] = raw_message

        def quit(self):
            captured["quit"] = True

    monkeypatch.setattr(notifications_module.smtplib, "SMTP", FakeSMTP)

    task = type("Task", (), {
        "title": "邮件提醒测试",
        "description": "请在今天内完成周报",
        "status": "in_progress",
        "priority": "high",
        "start_at": real_datetime.strptime("2026-03-30T09:00:00", "%Y-%m-%dT%H:%M:%S"),
        "due_date": real_datetime.strptime("2026-03-30T18:00:00", "%Y-%m-%dT%H:%M:%S"),
        "list_id": 3,
        "get_notify_at": lambda self=None: real_datetime.strptime("2026-03-30T17:30:00", "%Y-%m-%dT%H:%M:%S"),
    })()

    notifications_module._send_email(
        task,
        {
            "host": "smtp.example.com",
            "port": 587,
            "username": "bot@example.com",
            "password": "secret",
            "sender": "bot@example.com",
            "recipients": ["alice@example.com"],
            "use_tls": True,
        },
        "fallback plain text",
    )

    parsed = message_from_string(captured["raw_message"])
    payloads = parsed.get_payload()
    assert str(make_header(decode_header(parsed["Subject"]))) == "TimeAssistant 任务提醒 | 邮件提醒测试"
    assert parsed.is_multipart()
    assert any(part.get_content_type() == "text/plain" for part in payloads)
    assert any(part.get_content_type() == "text/html" for part in payloads)
    html_part = next(
        part for part in payloads if part.get_content_type() == "text/html"
    )
    html_body = html_part.get_payload(decode=True).decode("utf-8")
    assert "TimeAssistant" in html_body
    assert "邮件提醒测试" in html_body
    assert "请在今天内完成周报" in html_body


def test_send_email_falls_back_to_task_user_email(monkeypatch):
    captured = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout=10):
            captured["host"] = host
            captured["port"] = port

        def starttls(self):
            pass

        def login(self, username, password):
            captured["login"] = (username, password)

        def sendmail(self, sender, recipients, raw_message):
            captured["sender"] = sender
            captured["recipients"] = recipients

        def quit(self):
            pass

    monkeypatch.setattr(notifications_module.smtplib, "SMTP", FakeSMTP)

    task = type("Task", (), {
        "title": "默认收件人",
        "description": "",
        "status": "pending",
        "priority": "medium",
        "start_at": None,
        "due_date": real_datetime.strptime("2026-03-30T18:00:00", "%Y-%m-%dT%H:%M:%S"),
        "list_id": 1,
        "user": type("User", (), {"email": "owner@example.com"})(),
        "get_notify_at": lambda self=None: real_datetime.strptime("2026-03-30T17:30:00", "%Y-%m-%dT%H:%M:%S"),
    })()

    notifications_module._send_email(
        task,
        {
            "host": "smtp.example.com",
            "port": 587,
            "username": "bot@example.com",
            "password": "secret",
            "sender": "bot@example.com",
            "recipients": [],
            "use_tls": True,
        },
        "fallback plain text",
    )

    assert captured["sender"] == "bot@example.com"
    assert captured["recipients"] == ["owner@example.com"]


def test_process_due_notifications_uses_selected_channels(
        client, auth_headers, default_list, monkeypatch):
    sent = []

    def fake_send_notification(provider, task, config, notify_at):
        sent.append({
            "provider": provider,
            "task_id": task.id,
            "notify_at": notify_at.isoformat() + "Z",
            "config": config,
        })

    monkeypatch.setattr(notifications_module, "send_notification",
                        fake_send_notification)

    client.put(
        "/api/notify-configs/feishu",
        json={
            "enabled": True,
            "config": {
                "app_id": "cli_xxx",
                "app_secret": "sec_xxx",
            },
        },
        headers=auth_headers,
    )
    client.put(
        "/api/notify-configs/gotify",
        json={
            "enabled": True,
            "config": {
                "base_url": "https://gotify.example.com",
                "token": "abc"
            },
        },
        headers=auth_headers,
    )

    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Notify me",
            "list_id": default_list,
            "start_at": "2026-03-30T09:00:00",
            "notify_enabled": True,
            "notify_offset_minutes": 30,
            "notify_channels": ["feishu", "gotify"],
        },
        headers=auth_headers,
    )
    assert create_response.status_code == 201
    task_id = create_response.get_json()["id"]

    process_response = client.post(
        "/api/notifications/process-due",
        json={"now": "2026-03-30T08:35:00"},
        headers=auth_headers,
    )

    assert process_response.status_code == 200
    data = process_response.get_json()
    assert data["sent_count"] == 2
    assert len(sent) == 2
    assert sorted(item["provider"] for item in sent) == ["feishu", "gotify"]

    task_response = client.get("/api/tasks/{0}".format(task_id),
                               headers=auth_headers)
    assert task_response.status_code == 200
    assert task_response.get_json()["notified_at"].startswith(
        "2026-03-30T08:35:00")

    second_process_response = client.post(
        "/api/notifications/process-due",
        json={"now": "2026-03-30T08:40:00"},
        headers=auth_headers,
    )
    assert second_process_response.status_code == 200
    assert second_process_response.get_json()["sent_count"] == 0


def test_task_with_notify_enabled_requires_channels_and_schedule(
        client, auth_headers, default_list):
    no_channels_response = client.post(
        "/api/tasks",
        json={
            "title": "Broken notify",
            "list_id": default_list,
            "start_at": "2026-03-30T09:00:00",
            "notify_enabled": True,
        },
        headers=auth_headers,
    )
    assert no_channels_response.status_code == 400

    no_schedule_response = client.post(
        "/api/tasks",
        json={
            "title": "Broken notify",
            "list_id": default_list,
            "notify_enabled": True,
            "notify_channels": ["bark"],
        },
        headers=auth_headers,
    )
    assert no_schedule_response.status_code == 400


def test_process_due_notifications_uses_local_now_when_now_is_omitted(
        client, auth_headers, default_list, monkeypatch):
    sent = []

    def fake_send_notification(provider, task, config, notify_at):
        sent.append({
            "provider": provider,
            "task_id": task.id,
            "notify_at": notify_at.isoformat() + "Z",
        })

    monkeypatch.setattr(
        notifications_module,
        "utc_now",
        lambda: real_datetime.strptime(
            "2026-03-30T00:58:00", "%Y-%m-%dT%H:%M:%S"
        ),
    )
    monkeypatch.setattr(notifications_module, "send_notification",
                        fake_send_notification)

    client.put(
        "/api/notify-configs/bark",
        json={
            "enabled": True,
            "config": {
                "base_url": "https://api.day.app",
                "device_key": "abc123"
            },
        },
        headers=auth_headers,
    )

    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Local notify",
            "list_id": default_list,
            "due_date": "2026-03-30T09:00:00",
            "notify_enabled": True,
            "notify_offset_minutes": 2,
            "notify_channels": ["bark"],
        },
        headers=auth_headers,
    )
    assert create_response.status_code == 201

    process_response = client.post(
        "/api/notifications/process-due",
        json={},
        headers=auth_headers,
    )

    assert process_response.status_code == 200
    data = process_response.get_json()
    assert data["sent_count"] == 1
    assert len(sent) == 1
    assert sent[0]["provider"] == "bark"


def test_updating_non_notification_fields_does_not_resend_due_notification(
        client, auth_headers, default_list, monkeypatch):
    sent = []

    def fake_send_notification(provider, task, config, notify_at):
        sent.append({
            "provider": provider,
            "task_id": task.id,
            "notify_at": notify_at.isoformat() + "Z",
        })

    monkeypatch.setattr(notifications_module, "send_notification",
                        fake_send_notification)

    client.put(
        "/api/notify-configs/bark",
        json={
            "enabled": True,
            "config": {
                "base_url": "https://api.day.app",
                "device_key": "abc123"
            },
        },
        headers=auth_headers,
    )

    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Do not repeat",
            "list_id": default_list,
            "due_date": "2026-03-30T09:00:00",
            "notify_enabled": True,
            "notify_offset_minutes": 5,
            "notify_channels": ["bark"],
        },
        headers=auth_headers,
    )
    assert create_response.status_code == 201
    task_id = create_response.get_json()["id"]

    first_process_response = client.post(
        "/api/notifications/process-due",
        json={"now": "2026-03-30T08:56:00"},
        headers=auth_headers,
    )
    assert first_process_response.status_code == 200
    assert first_process_response.get_json()["sent_count"] == 1

    patch_response = client.patch(
        "/api/tasks/{0}".format(task_id),
        json={
            "description": "just editing description"
        },
        headers=auth_headers,
    )
    assert patch_response.status_code == 200
    assert patch_response.get_json()["notified_at"].startswith(
        "2026-03-30T08:56:00"
    )

    second_process_response = client.post(
        "/api/notifications/process-due",
        json={"now": "2026-03-30T08:57:00"},
        headers=auth_headers,
    )
    assert second_process_response.status_code == 200
    assert second_process_response.get_json()["sent_count"] == 0
    assert len(sent) == 1


def test_process_due_notifications_skips_overdue_tasks(
        client, auth_headers, default_list, monkeypatch):
    sent = []

    def fake_send_notification(provider, task, config, notify_at):
        sent.append({
            "provider": provider,
            "task_id": task.id,
            "notify_at": notify_at.isoformat() + "Z",
        })

    monkeypatch.setattr(notifications_module, "send_notification",
                        fake_send_notification)

    client.put(
        "/api/notify-configs/bark",
        json={
            "enabled": True,
            "config": {
                "base_url": "https://api.day.app",
                "device_key": "abc123"
            },
        },
        headers=auth_headers,
    )

    create_response = client.post(
        "/api/tasks",
        json={
            "title": "Overdue task",
            "list_id": default_list,
            "due_date": "2026-03-30T09:00:00",
            "notify_enabled": True,
            "notify_offset_minutes": 10,
            "notify_channels": ["bark"],
        },
        headers=auth_headers,
    )
    assert create_response.status_code == 201
    task_id = create_response.get_json()["id"]

    process_response = client.post(
        "/api/notifications/process-due",
        json={"now": "2026-03-30T09:05:00"},
        headers=auth_headers,
    )
    assert process_response.status_code == 200
    assert process_response.get_json()["sent_count"] == 0
    assert sent == []

    task_response = client.get(
        "/api/tasks/{0}".format(task_id),
        headers=auth_headers,
    )
    assert task_response.status_code == 200
    assert task_response.get_json()["notified_at"].startswith(
        "2026-03-30T09:05:00"
    )
