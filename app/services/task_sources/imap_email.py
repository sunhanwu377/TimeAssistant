import email
import html
import imaplib
import re
from email.header import decode_header
from email.utils import parsedate_to_datetime

from app.common.time import serialize_datetime, to_utc_naive, utc_now
from app.services.task_sources.base import BaseTaskSourceAdapter


class ImapEmailAdapter(BaseTaskSourceAdapter):
    provider = "imap_email"

    def get_capabilities(self):
        return ["pull", "import_tasks"]

    def validate_config(self, auth_config, sync_config, existing_source=None):
        auth_config = auth_config or {}
        sync_config = sync_config or {}

        host = str(auth_config.get("host") or "").strip()
        username = str(auth_config.get("username") or "").strip()
        password = str(auth_config.get("password") or "").strip()
        if not host:
            raise ValueError("IMAP host is required")
        if not username:
            raise ValueError("IMAP username is required")
        if not password and existing_source is None:
            raise ValueError("IMAP password is required")

        port = auth_config.get("port", 993)
        try:
            port = int(port)
        except (TypeError, ValueError):
            raise ValueError("IMAP port must be an integer")
        if port < 1:
            raise ValueError("IMAP port must be greater than or equal to 1")

        mailbox = str(sync_config.get("mailbox") or "INBOX").strip()
        if not mailbox:
            raise ValueError("mailbox is required")

        sync_interval_minutes = sync_config.get("sync_interval_minutes", 5)
        try:
            sync_interval_minutes = int(sync_interval_minutes)
        except (TypeError, ValueError):
            raise ValueError("sync_interval_minutes must be an integer")
        if sync_interval_minutes < 1:
            raise ValueError("sync_interval_minutes must be greater than or equal to 1")

        max_messages_per_sync = sync_config.get("max_messages_per_sync", 50)
        try:
            max_messages_per_sync = int(max_messages_per_sync)
        except (TypeError, ValueError):
            raise ValueError("max_messages_per_sync must be an integer")
        if max_messages_per_sync < 1:
            raise ValueError("max_messages_per_sync must be greater than or equal to 1")

        subject_keywords = sync_config.get("subject_keywords") or []
        if isinstance(subject_keywords, str):
            subject_keywords = [item.strip() for item in subject_keywords.split(",")]
        if not isinstance(subject_keywords, list):
            raise ValueError("subject_keywords must be an array")
        for keyword in subject_keywords:
            if not isinstance(keyword, str):
                raise ValueError("subject_keywords must contain only strings")

    def pull_changes(self, task_source):
        client = self._connect(task_source)
        try:
            mailbox = str(task_source.sync_config.get("mailbox") or "INBOX").strip() or "INBOX"
            status, _ = client.select(mailbox, readonly=True)
            if status != "OK":
                raise ValueError("Failed to select mailbox")

            uidvalidity = self._read_uidvalidity(client)
            last_seen_uid = self._get_last_seen_uid(task_source, uidvalidity)
            unread_only = bool(task_source.sync_config.get("unread_only"))
            max_messages = max(1, int(task_source.sync_config.get("max_messages_per_sync", 50)))
            uids = self._search_message_uids(client, last_seen_uid, unread_only)
            if max_messages and len(uids) > max_messages:
                uids = uids[-max_messages:]

            messages = []
            highest_uid = last_seen_uid
            for uid in uids:
                remote_task = self._fetch_message(client, uid)
                if remote_task is None:
                    highest_uid = max(highest_uid, uid)
                    continue
                if not self._matches_subject_keywords(
                    remote_task["raw"].get("subject"),
                    task_source.sync_config.get("subject_keywords"),
                ):
                    highest_uid = max(highest_uid, uid)
                    continue
                messages.append(remote_task)
                highest_uid = max(highest_uid, uid)

            next_sync_config = dict(task_source.sync_config)
            next_sync_config["mailbox"] = mailbox
            next_sync_config["unread_only"] = unread_only
            next_sync_config["last_seen_uid"] = highest_uid
            if uidvalidity is not None:
                next_sync_config["uidvalidity"] = uidvalidity
            task_source.set_sync_config(next_sync_config)
            return messages
        finally:
            try:
                client.logout()
            except Exception:
                pass

    def create_remote_task(self, task_source, task):
        raise ValueError("IMAP 邮件收件箱仅支持单向同步")

    def update_remote_task(self, task_source, task, link):
        raise ValueError("IMAP 邮件收件箱仅支持单向同步")

    def complete_remote_task(self, task_source, task, link):
        raise ValueError("IMAP 邮件收件箱仅支持单向同步")

    def reopen_remote_task(self, task_source, task, link):
        raise ValueError("IMAP 邮件收件箱仅支持单向同步")

    def delete_remote_task(self, task_source, task, link):
        raise ValueError("IMAP 邮件收件箱仅支持单向同步")

    def _connect(self, task_source):
        auth_config = task_source.auth_config
        host = str(auth_config.get("host") or "").strip()
        username = str(auth_config.get("username") or "").strip()
        password = str(auth_config.get("password") or "").strip()
        port = int(auth_config.get("port") or 993)

        try:
            client = imaplib.IMAP4_SSL(host, port)
            client.login(username, password)
            return client
        except imaplib.IMAP4.error as exc:
            raise ValueError("IMAP authentication failed: {0}".format(exc))
        except OSError as exc:
            raise ValueError("IMAP connection failed: {0}".format(exc))

    def _read_uidvalidity(self, client):
        try:
            status, values = client.response("UIDVALIDITY")
        except Exception:
            return None
        if status != "OK" or not values:
            return None
        raw_value = values[-1]
        if isinstance(raw_value, bytes):
            raw_value = raw_value.decode("utf-8", errors="ignore")
        try:
            return int(str(raw_value).strip())
        except (TypeError, ValueError):
            return None

    def _get_last_seen_uid(self, task_source, uidvalidity):
        sync_config = task_source.sync_config
        saved_uidvalidity = sync_config.get("uidvalidity")
        if uidvalidity is not None and saved_uidvalidity not in (None, "", uidvalidity):
            return 0
        try:
            return max(0, int(sync_config.get("last_seen_uid") or 0))
        except (TypeError, ValueError):
            return 0

    def _search_message_uids(self, client, last_seen_uid, unread_only):
        criteria = []
        if unread_only:
            criteria.append("UNSEEN")
        else:
            criteria.append("ALL")
        criteria.append("UID")
        criteria.append("{0}:*".format(max(1, last_seen_uid + 1)))
        status, data = client.uid("search", None, *criteria)
        if status != "OK":
            raise ValueError("Failed to search mailbox messages")
        if not data or not data[0]:
            return []
        uids = []
        for item in data[0].split():
            try:
                uids.append(int(item))
            except (TypeError, ValueError):
                continue
        return uids

    def _fetch_message(self, client, uid):
        status, data = client.uid("fetch", str(uid), "(BODY.PEEK[] FLAGS INTERNALDATE)")
        if status != "OK" or not data:
            raise ValueError("Failed to fetch mailbox message UID {0}".format(uid))

        raw_message = None
        metadata = ""
        for item in data:
            if not isinstance(item, tuple):
                continue
            if item[1]:
                raw_message = item[1]
            header = item[0]
            if isinstance(header, bytes):
                header = header.decode("utf-8", errors="ignore")
            metadata = header or metadata

        if not raw_message:
            return None

        message = email.message_from_bytes(raw_message)
        subject = self._decode_header_value(message.get("Subject"))
        sender = self._decode_header_value(message.get("From"))
        message_id = self._normalize_message_id(message.get("Message-ID"))
        received_at = self._parse_received_at(message.get("Date")) or self._parse_internaldate(metadata) or utc_now()
        plain_text = self._extract_plain_text(message)
        flags = self._parse_flags(metadata)

        title = subject or sender or "邮件任务"
        description_parts = []
        if sender:
            description_parts.append("发件人: {0}".format(sender))
        if received_at:
            description_parts.append("接收时间: {0}".format(serialize_datetime(received_at)))
        if plain_text:
            description_parts.append("")
            description_parts.append(plain_text)
        description = "\n".join(description_parts).strip() or None

        external_id = message_id or "uid:{0}".format(uid)
        return {
            "external_id": external_id,
            "title": title[:200],
            "description": description,
            "status": "pending",
            "completed": False,
            "start_at": received_at,
            "due_date": None,
            "priority": "high" if "\\Flagged" in flags else "medium",
            "notify_enabled": False,
            "notify_offset_minutes": 30,
            "tags": [],
            "raw": {
                "uid": uid,
                "message_id": message_id,
                "subject": subject,
                "from": sender,
                "flags": sorted(flags),
            },
            "external_updated_at": received_at,
        }

    def _decode_header_value(self, value):
        if not value:
            return ""
        parts = []
        for chunk, encoding in decode_header(value):
            if isinstance(chunk, bytes):
                try:
                    parts.append(chunk.decode(encoding or "utf-8", errors="replace"))
                except LookupError:
                    parts.append(chunk.decode("utf-8", errors="replace"))
            else:
                parts.append(str(chunk))
        return "".join(parts).strip()

    def _normalize_message_id(self, value):
        cleaned = str(value or "").strip()
        if not cleaned:
            return None
        return cleaned

    def _parse_received_at(self, value):
        if not value:
            return None
        try:
            parsed = parsedate_to_datetime(value)
        except (TypeError, ValueError, IndexError, OverflowError):
            return None
        if parsed is None:
            return None
        return to_utc_naive(parsed)

    def _parse_internaldate(self, metadata):
        match = re.search(r'INTERNALDATE "([^"]+)"', metadata or "")
        if not match:
            return None
        return self._parse_received_at(match.group(1))

    def _parse_flags(self, metadata):
        match = re.search(r"FLAGS \(([^)]*)\)", metadata or "")
        if not match:
            return set()
        return {
            item.strip()
            for item in match.group(1).split()
            if str(item or "").strip()
        }

    def _extract_plain_text(self, message):
        if message.is_multipart():
            texts = []
            html_text = None
            for part in message.walk():
                if part.get_content_maintype() == "multipart":
                    continue
                if part.get("Content-Disposition", "").lower().startswith("attachment"):
                    continue
                content_type = part.get_content_type()
                payload = self._decode_payload(part)
                if not payload:
                    continue
                if content_type == "text/plain":
                    texts.append(payload)
                elif content_type == "text/html" and html_text is None:
                    html_text = self._strip_html(payload)
            if texts:
                return "\n\n".join([item for item in texts if item]).strip()
            return html_text

        payload = self._decode_payload(message)
        if message.get_content_type() == "text/html":
            return self._strip_html(payload)
        return payload

    def _decode_payload(self, part):
        payload = part.get_payload(decode=True)
        if payload is None:
            raw_payload = part.get_payload()
            return str(raw_payload or "").strip() or None
        charset = part.get_content_charset() or "utf-8"
        try:
            return payload.decode(charset, errors="replace").strip() or None
        except LookupError:
            return payload.decode("utf-8", errors="replace").strip() or None

    def _strip_html(self, text):
        if not text:
            return None
        normalized = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
        normalized = re.sub(r"</p\s*>", "\n\n", normalized, flags=re.IGNORECASE)
        normalized = re.sub(r"<[^>]+>", "", normalized)
        normalized = html.unescape(normalized)
        normalized = re.sub(r"\n{3,}", "\n\n", normalized)
        return normalized.strip() or None

    def _matches_subject_keywords(self, subject, subject_keywords):
        keywords = []
        for item in subject_keywords or []:
            cleaned = str(item or "").strip().lower()
            if cleaned:
                keywords.append(cleaned)
        if not keywords:
            return True

        normalized_subject = str(subject or "").strip().lower()
        if not normalized_subject:
            return False
        return any(keyword in normalized_subject for keyword in keywords)
