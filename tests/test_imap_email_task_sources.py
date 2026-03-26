from email.message import EmailMessage

from app.services.task_sources import get_task_source_adapter


def build_email_message(subject, body, sender="alerts@example.com",
                        recipient="user@example.com", message_id=None,
                        date_header="Thu, 26 Mar 2026 08:30:00 +0000"):
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = recipient
    message["Date"] = date_header
    if message_id:
        message["Message-ID"] = message_id
    message.set_content(body)
    return message.as_bytes()


class FakeImapClient(object):
    def __init__(self, mailbox_messages, uidvalidity=777):
        self.mailbox_messages = mailbox_messages
        self.uidvalidity = uidvalidity
        self.selected_mailbox = None
        self.readonly = None
        self.logged_out = False

    def select(self, mailbox, readonly=False):
        self.selected_mailbox = mailbox
        self.readonly = readonly
        return "OK", [b"2"]

    def response(self, code):
        if code == "UIDVALIDITY":
            return "OK", [str(self.uidvalidity).encode("utf-8")]
        return "NO", []

    def uid(self, command, *args):
        if command == "search":
            criteria = " ".join([
                arg.decode("utf-8") if isinstance(arg, bytes) else str(arg)
                for arg in args
                if arg is not None
            ])
            start_uid = 1
            if "UID " in criteria:
                uid_part = criteria.split("UID ", 1)[1].split()[0]
                start_uid = int(uid_part.split(":", 1)[0])
            uids = [
                str(item["uid"]).encode("utf-8")
                for item in self.mailbox_messages
                if item["uid"] >= start_uid
            ]
            return "OK", [b" ".join(uids)]

        if command == "fetch":
            uid = int(args[0])
            message = next(item for item in self.mailbox_messages if item["uid"] == uid)
            flags = " ".join(message.get("flags") or [])
            metadata = (
                '* {0} FETCH (UID {0} FLAGS ({1}) INTERNALDATE "{2}" BODY[] {{{3}}}'.format(
                    uid,
                    flags,
                    message.get("internaldate") or "26-Mar-2026 08:30:00 +0000",
                    len(message["raw_message"]),
                )
            ).encode("utf-8")
            return "OK", [(metadata, message["raw_message"]), b")"]

        raise AssertionError("Unexpected IMAP command: {0}".format(command))

    def logout(self):
        self.logged_out = True
        return "BYE", [b"LOGOUT requested"]


def create_imap_task_source(client, auth_headers, default_list, auth_config=None,
                            sync_config=None):
    response = client.post(
        "/api/task-sources",
        json={
            "provider": "imap_email",
            "name": "收件箱",
            "list_id": default_list,
            "auth_config": auth_config or {
                "host": "imap.example.com",
                "port": 993,
                "username": "bot@example.com",
                "password": "app-password",
            },
            "sync_config": sync_config or {
                "mailbox": "INBOX",
                "sync_interval_minutes": 5,
                "max_messages_per_sync": 50,
                "default_tags": ["email", "inbox"],
            },
        },
        headers=auth_headers,
    )
    assert response.status_code == 201
    return response.get_json()


def test_create_imap_task_source_requires_host(client, auth_headers, default_list):
    response = client.post(
        "/api/task-sources",
        json={
            "provider": "imap_email",
            "list_id": default_list,
            "auth_config": {
                "username": "bot@example.com",
                "password": "app-password",
            },
        },
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.get_json()["message"] == "IMAP host is required"


def test_create_imap_task_source_masks_password(client, auth_headers, default_list):
    response = client.post(
        "/api/task-sources",
        json={
            "provider": "imap_email",
            "list_id": default_list,
            "auth_config": {
                "host": "imap.example.com",
                "port": 993,
                "username": "bot@example.com",
                "password": "app-password",
            },
            "sync_config": {
                "mailbox": "INBOX",
            },
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    assert response.get_json()["auth_config"]["password"] == "***word"


def test_sync_imap_task_source_creates_local_tasks(client, auth_headers,
                                                   default_list, monkeypatch):
    task_source = create_imap_task_source(client, auth_headers, default_list)
    adapter = get_task_source_adapter("imap_email")
    fake_client = FakeImapClient([
        {
            "uid": 101,
            "flags": ["\\Flagged"],
            "raw_message": build_email_message(
                "处理客户升级申请",
                "请今天内处理这封邮件对应的客户升级申请。",
                message_id="<mail-101@example.com>",
            ),
        }
    ])
    monkeypatch.setattr(adapter, "_connect", lambda source: fake_client)

    response = client.post(
        "/api/task-sources/{0}/sync".format(task_source["id"]),
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert len(data["tasks"]) == 1
    assert data["tasks"][0]["title"] == "处理客户升级申请"
    assert sorted(data["tasks"][0]["tags"]) == ["email", "inbox"]
    assert data["tasks"][0]["priority"] == "high"
    assert data["tasks"][0]["source"]["provider"] == "imap_email"
    assert "发件人: alerts@example.com" in data["tasks"][0]["description"]
    assert "接收时间:" in data["tasks"][0]["description"]
    assert "请今天内处理这封邮件对应的客户升级申请。" in data["tasks"][0]["description"]
    assert "收件人:" not in data["tasks"][0]["description"]


def test_sync_imap_task_source_is_incremental_and_read_only(
    client,
    auth_headers,
    default_list,
    monkeypatch,
):
    task_source = create_imap_task_source(client, auth_headers, default_list)
    adapter = get_task_source_adapter("imap_email")
    fake_client = FakeImapClient([
        {
            "uid": 7,
            "flags": [],
            "raw_message": build_email_message(
                "第一封邮件",
                "需要跟进第一封邮件。",
                message_id="<mail-7@example.com>",
            ),
        }
    ])
    monkeypatch.setattr(adapter, "_connect", lambda source: fake_client)

    first_response = client.post(
        "/api/task-sources/{0}/sync".format(task_source["id"]),
        headers=auth_headers,
    )
    second_response = client.post(
        "/api/task-sources/{0}/sync".format(task_source["id"]),
        headers=auth_headers,
    )

    assert first_response.status_code == 200
    assert len(first_response.get_json()["tasks"]) == 1
    assert second_response.status_code == 200
    assert second_response.get_json()["tasks"] == []
    assert fake_client.readonly is True
    assert fake_client.logged_out is True


def test_sync_imap_task_source_filters_by_subject_keywords(
    client,
    auth_headers,
    default_list,
    monkeypatch,
):
    task_source = create_imap_task_source(
        client,
        auth_headers,
        default_list,
        sync_config={
            "mailbox": "INBOX",
            "sync_interval_minutes": 5,
            "max_messages_per_sync": 50,
            "subject_keywords": ["告警", "工单"],
            "default_tags": ["email"],
        },
    )
    adapter = get_task_source_adapter("imap_email")
    fake_client = FakeImapClient([
        {
            "uid": 11,
            "flags": [],
            "raw_message": build_email_message(
                "系统告警: 数据库延迟升高",
                "需要处理这封告警邮件。",
                message_id="<mail-11@example.com>",
            ),
        },
        {
            "uid": 12,
            "flags": [],
            "raw_message": build_email_message(
                "团队周报",
                "这封邮件不应被导入。",
                message_id="<mail-12@example.com>",
            ),
        },
    ])
    monkeypatch.setattr(adapter, "_connect", lambda source: fake_client)

    response = client.post(
        "/api/task-sources/{0}/sync".format(task_source["id"]),
        headers=auth_headers,
    )

    assert response.status_code == 200
    data = response.get_json()
    assert len(data["tasks"]) == 1
    assert data["tasks"][0]["title"] == "系统告警: 数据库延迟升高"


def test_create_imap_task_source_rejects_invalid_subject_keywords(
    client,
    auth_headers,
    default_list,
):
    response = client.post(
        "/api/task-sources",
        json={
            "provider": "imap_email",
            "list_id": default_list,
            "auth_config": {
                "host": "imap.example.com",
                "port": 993,
                "username": "bot@example.com",
                "password": "app-password",
            },
            "sync_config": {
                "mailbox": "INBOX",
                "subject_keywords": 123,
            },
        },
        headers=auth_headers,
    )

    assert response.status_code == 400
    assert response.get_json()["message"] == "subject_keywords must be an array"
