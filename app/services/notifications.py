import ipaddress
import json
import logging
import smtplib
import socket
from base64 import b64encode
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

from app.common.priority import coerce_priority_for_display
from app.common.time import serialize_datetime, utc_now
from app.extensions import db
from app.models import NotificationConfig, Task, User

logger = logging.getLogger(__name__)

SUPPORTED_NOTIFY_PROVIDERS = (
    "email",
    "feishu",
    "dingtalk",
    "qq",
    "gotify",
    "bark",
)


def _read_response_body(response):
    if response is None:
        return ""
    try:
        body = response.read()
    except Exception:
        return ""
    if isinstance(body, bytes):
        return body.decode("utf-8", errors="replace")
    return str(body)


def _truncate_log_text(value, limit=500):
    text = value or ""
    if len(text) <= limit:
        return text
    return text[:limit] + "...<truncated>"


def _is_private_ip(hostname):
    try:
        ip = ipaddress.ip_address(hostname)
        return ip.is_private or ip.is_loopback or ip.is_reserved or ip.is_link_local
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror:
        # If DNS fails, do not treat as private automatically to avoid false positives in tests.
        return False
    for family, _, _, _, sockaddr in infos:
        if family == socket.AF_INET:
            ip_str = sockaddr[0]
        elif family == socket.AF_INET6:
            ip_str = sockaddr[0]
        else:
            continue
        ip = ipaddress.ip_address(ip_str)
        if ip.is_private or ip.is_loopback or ip.is_reserved or ip.is_link_local:
            return True
    return False


def _validate_outbound_host(hostname):
    if not hostname:
        raise ValueError("Missing host")
    if _is_private_ip(hostname):
        raise ValueError("Outbound host is not allowed")


def _validate_outbound_url(raw_url):
    parsed = urlparse(raw_url or "")
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only http/https webhook URLs are allowed")
    _validate_outbound_host(parsed.hostname)
    return parsed


def _build_task_message(task, notify_at):
    """Render a provider-agnostic notification body for one task."""
    return ("Task reminder\n"
            "Title: {title}\n"
            "List ID: {list_id}\n"
            "Status: {status}\n"
            "Start At: {start_at}\n"
            "Due Date: {due_date}\n"
            "Notify At: {notify_at}\n"
            "Description: {description}").format(
                title=task.title,
                list_id=task.list_id,
                status=task.status,
                start_at=serialize_datetime(task.start_at) if task.start_at else "-",
                due_date=serialize_datetime(task.due_date) if task.due_date else "-",
                notify_at=serialize_datetime(notify_at),
            description=task.description or "-",
            )


def _build_email_plain_text(task, notify_at):
    due_date = serialize_datetime(task.due_date) if task.due_date else "-"
    start_at = serialize_datetime(task.start_at) if task.start_at else "-"
    notify_time = serialize_datetime(notify_at) if notify_at else "-"
    description = task.description or "暂无任务描述"
    return (
        "TimeAssistant 任务提醒\n\n"
        "任务标题: {title}\n"
        "任务状态: {status}\n"
        "优先级: {priority}\n"
        "开始时间: {start_at}\n"
        "截止时间: {due_date}\n"
        "提醒时间: {notify_time}\n\n"
        "任务描述:\n{description}\n"
    ).format(
        title=task.title,
        status=task.status,
        priority=coerce_priority_for_display(getattr(task, "priority", "medium")),
        start_at=start_at,
        due_date=due_date,
        notify_time=notify_time,
        description=description,
    )


def _build_email_html(task, notify_at):
    due_date = serialize_datetime(task.due_date) if task.due_date else "未设置"
    start_at = serialize_datetime(task.start_at) if task.start_at else "未设置"
    notify_time = serialize_datetime(notify_at) if notify_at else "未设置"
    description = escape(task.description or "暂无任务描述").replace("\n", "<br />")
    title = escape(task.title)
    status = escape(task.status)
    priority = escape(
        coerce_priority_for_display(getattr(task, "priority", "medium"))
    )
    list_id = escape(str(getattr(task, "list_id", "-")))
    return """
<!doctype html>
<html lang="zh-CN">
  <body style="margin:0;padding:24px;background:#f4f7fb;font-family:'PingFang SC','Helvetica Neue','Microsoft YaHei',sans-serif;color:#102047;">
    <div style="max-width:640px;margin:0 auto;background:#ffffff;border:1px solid #d8dee9;">
      <div style="padding:22px 24px;background:linear-gradient(135deg,#4b6bfb 0%,#2f4fd8 100%);color:#ffffff;">
        <div style="font-size:13px;letter-spacing:0.08em;text-transform:uppercase;opacity:0.84;">TimeAssistant</div>
        <h1 style="margin:10px 0 0;font-size:24px;line-height:1.3;">任务提醒</h1>
      </div>
      <div style="padding:24px;">
        <div style="margin-bottom:18px;padding:18px;background:#f8faff;border-left:4px solid #4b6bfb;">
          <div style="font-size:12px;color:#5b6780;margin-bottom:8px;">即将到期任务</div>
          <div style="font-size:24px;font-weight:700;line-height:1.35;color:#102047;">{title}</div>
          <div style="margin-top:10px;font-size:14px;color:#44506a;">{description}</div>
        </div>
        <table role="presentation" style="width:100%;border-collapse:collapse;font-size:14px;">
          <tr><td style="padding:10px 0;color:#6b7688;width:108px;">任务状态</td><td style="padding:10px 0;color:#102047;font-weight:600;">{status}</td></tr>
          <tr><td style="padding:10px 0;color:#6b7688;">优先级</td><td style="padding:10px 0;color:#102047;font-weight:600;">{priority}</td></tr>
          <tr><td style="padding:10px 0;color:#6b7688;">所属清单</td><td style="padding:10px 0;color:#102047;font-weight:600;">#{list_id}</td></tr>
          <tr><td style="padding:10px 0;color:#6b7688;">开始时间</td><td style="padding:10px 0;color:#102047;">{start_at}</td></tr>
          <tr><td style="padding:10px 0;color:#6b7688;">截止时间</td><td style="padding:10px 0;color:#102047;">{due_date}</td></tr>
          <tr><td style="padding:10px 0;color:#6b7688;">提醒时间</td><td style="padding:10px 0;color:#102047;">{notify_time}</td></tr>
        </table>
      </div>
      <div style="padding:16px 24px;background:#f8faff;color:#6b7688;font-size:12px;border-top:1px solid #e4e9f3;">
        这封提醒邮件由 TimeAssistant 自动发送，请及时处理你的任务安排。
      </div>
    </div>
  </body>
</html>
    """.format(
        title=title,
        description=description,
        status=status,
        priority=priority,
        list_id=list_id,
        start_at=escape(start_at),
        due_date=escape(due_date),
        notify_time=escape(notify_time),
    )


def _build_general_message_html(title, message):
    safe_title = escape(title or "通知")
    safe_message = escape(message or "").replace("\n", "<br />")
    return """
<!doctype html>
<html lang="zh-CN">
  <body style="margin:0;padding:24px;background:#f4f7fb;font-family:'PingFang SC','Helvetica Neue','Microsoft YaHei',sans-serif;color:#102047;">
    <div style="max-width:640px;margin:0 auto;background:#ffffff;border:1px solid #d8dee9;">
      <div style="padding:22px 24px;background:linear-gradient(135deg,#4b6bfb 0%,#2f4fd8 100%);color:#ffffff;">
        <div style="font-size:13px;letter-spacing:0.08em;text-transform:uppercase;opacity:0.84;">TimeAssistant</div>
        <h1 style="margin:10px 0 0;font-size:24px;line-height:1.3;">{title}</h1>
      </div>
      <div style="padding:24px;font-size:14px;line-height:1.75;color:#44506a;">{message}</div>
    </div>
  </body>
</html>
    """.format(title=safe_title, message=safe_message)


def _build_email_message(subject, sender, recipients, plain_text, html_text):
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    msg.attach(MIMEText(plain_text, "plain", "utf-8"))
    msg.attach(MIMEText(html_text, "html", "utf-8"))
    return msg


def _resolve_email_recipients(task, config):
    recipients = config.get("recipients") or []
    if isinstance(recipients, str):
        recipients = [item.strip() for item in recipients.split(",") if item.strip()]
    recipients = [item for item in recipients if item]
    if recipients:
        return recipients

    user_email = getattr(getattr(task, "user", None), "email", None)
    if user_email:
        return [user_email]
    return []


def _is_bark_critical_priority(task):
    return coerce_priority_for_display(getattr(task, "priority", None)) == "high"


def _build_bark_params(task):
    params = {
        "title": task.title,
        "body": getattr(task, "description", None) or "",
        "group": "TimeAssistant",
    }
    if _is_bark_critical_priority(task):
        params["level"] = "critical"
        params["volume"] = 5
        params["volumn"] = 5
    return params


def _build_gotify_payload(task):
    priority = 5
    if _is_bark_critical_priority(task):
        priority = 8
    return {
        "title": task.title,
        "message": getattr(task, "description", None) or "",
        "priority": priority,
    }


def _json_post(url, payload, headers=None):
    """Send a simple JSON POST request for webhook-style providers."""
    parsed = _validate_outbound_url(url)
    body = json.dumps(payload).encode("utf-8")
    request_headers = {"Content-Type": "application/json"}
    if headers:
        request_headers.update(headers)
    req = Request(parsed.geturl(), data=body, headers=request_headers)
    urlopen(req, timeout=10).read()


def _send_email(task, config, message):
    host = config.get("host")
    port = config.get("port", 587)
    username = config.get("username")
    password = config.get("password")
    sender = config.get("sender") or username
    recipients = _resolve_email_recipients(task, config)
    use_tls = config.get("use_tls", True)

    if not host or not sender or not recipients:
        raise ValueError("Email config requires host, sender and recipients")

    subject = "TimeAssistant 任务提醒 | {0}".format(task.title)
    notify_at = task.get_notify_at()
    msg = _build_email_message(
        subject,
        sender,
        recipients,
        _build_email_plain_text(task, notify_at),
        _build_email_html(task, notify_at),
    )

    _validate_outbound_host(host)
    server = smtplib.SMTP(host, int(port), timeout=10)
    try:
        if use_tls:
            server.starttls()
        if username and password:
            server.login(username, password)
        server.sendmail(sender, recipients, msg.as_string())
    finally:
        server.quit()


def _normalize_recipients(recipients):
    if isinstance(recipients, str):
        return [item.strip() for item in recipients.split(",") if item.strip()]
    return [item for item in (recipients or []) if item]


def _send_email_message(config, title, message, html_text=None):
    host = config.get("host")
    port = config.get("port", 587)
    username = config.get("username")
    password = config.get("password")
    sender = config.get("sender") or username
    recipients = _normalize_recipients(config.get("recipients"))
    use_tls = config.get("use_tls", True)

    if not host or not sender or not recipients:
        raise ValueError("Email config requires host, sender and recipients")

    msg = _build_email_message(
        title,
        sender,
        recipients,
        message,
        html_text or _build_general_message_html(title, message),
    )

    _validate_outbound_host(host)
    server = smtplib.SMTP(host, int(port), timeout=10)
    try:
        if use_tls:
            server.starttls()
        if username and password:
            server.login(username, password)
        server.sendmail(sender, recipients, msg.as_string())
    finally:
        server.quit()


def get_enabled_notification_providers_for_user(user_id):
    return [
        item.provider
        for item in NotificationConfig.query.filter_by(
            user_id=user_id,
            enabled=True,
        ).all()
    ]


def send_email_message_to_user(user, title, plain_text, html_text=None):
    config = NotificationConfig.query.filter_by(
        user_id=user.id,
        provider="email",
        enabled=True,
    ).first()
    if config is None:
        raise ValueError("Email notification config not found")

    merged_config = dict(config.config)
    recipients = _normalize_recipients(merged_config.get("recipients"))
    if not recipients and getattr(user, "email", None):
        recipients = [user.email]
    merged_config["recipients"] = recipients
    _send_email_message(merged_config, title, plain_text, html_text)


def _send_feishu(config, message, default_receive_email=None):
    webhook_url = config.get("webhook_url")
    if webhook_url:
        _json_post(
            webhook_url,
            {"msg_type": "text", "content": {"text": message}},
        )
        return

    app_id = config.get("app_id") or config.get("client_id")
    app_secret = config.get("app_secret") or config.get("client_secret")
    receive_id = config.get("receive_id") or default_receive_email
    receive_id_type = config.get("receive_id_type") or (
        "email" if default_receive_email else "chat_id"
    )
    if not app_id or not app_secret or not receive_id:
        raise ValueError(
            "Feishu config requires app_id/app_secret and a resolvable user email"
        )

    auth_url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
    auth_payload = {
        "app_id": app_id,
        "app_secret": app_secret,
    }
    auth_body = json.dumps(auth_payload).encode("utf-8")
    auth_req = Request(
        auth_url,
        data=auth_body,
        headers={"Content-Type": "application/json"},
    )
    _validate_outbound_url(auth_url)
    auth_response = urlopen(auth_req, timeout=10)
    auth_data = json.loads(auth_response.read().decode("utf-8"))
    tenant_access_token = auth_data.get("tenant_access_token")
    if not tenant_access_token:
        raise ValueError("Feishu tenant_access_token not found in response")

    message_url = (
        "https://open.feishu.cn/open-apis/im/v1/messages"
        + "?receive_id_type="
        + receive_id_type
    )
    _validate_outbound_url(message_url)
    message_payload = {
        "receive_id": receive_id,
        "msg_type": "text",
        "content": json.dumps({"text": message}, ensure_ascii=True),
    }
    message_body = json.dumps(message_payload).encode("utf-8")
    message_req = Request(
        message_url,
        data=message_body,
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + tenant_access_token,
        },
    )
    urlopen(message_req, timeout=10).read()


def _send_dingtalk(config, message):
    webhook_url = config.get("webhook_url")
    if not webhook_url:
        raise ValueError("DingTalk config requires webhook_url")
    _json_post(webhook_url, {"msgtype": "text", "text": {"content": message}})


def _send_qq(config, message):
    webhook_url = config.get("webhook_url")
    if not webhook_url:
        raise ValueError("QQ config requires webhook_url")
    payload = config.get("payload", {})
    payload = payload.copy() if isinstance(payload, dict) else {}
    payload.setdefault("content", message)
    _json_post(webhook_url, payload)


def _send_gotify(task, config, message):
    base_url = (config.get("base_url") or "").rstrip("/")
    token = config.get("token")
    if not base_url or not token:
        raise ValueError("Gotify config requires base_url and token")
    message_url = base_url + "/message"
    payload = _build_gotify_payload(task)
    if "priority" in config and config.get("priority") not in (None, ""):
        payload["priority"] = int(config.get("priority", payload["priority"]))
    body = json.dumps(payload).encode("utf-8")
    full_url = message_url + "?token=" + token
    _validate_outbound_url(full_url)
    query_headers = {
        "Content-Type": "application/json",
        "User-Agent": "TimeAssistant/1.0 (+https://timeassistant.local)",
        "Accept": "application/json, text/plain, */*",
    }
    query_req = Request(full_url, data=body, headers=query_headers)
    logger.debug(
        "Gotify request prepared method=%s url=%s task_id=%s auth=%s",
        query_req.get_method(),
        query_req.full_url,
        getattr(task, "id", "-"),
        "query",
        extra={"request_id": "-"},
    )
    try:
        response = urlopen(query_req, timeout=10)
        response_body = _truncate_log_text(_read_response_body(response))
        logger.debug(
            "Gotify response method=%s url=%s status=%s body=%s",
            query_req.get_method(),
            query_req.full_url,
            getattr(response, "status", getattr(response, "code", "unknown")),
            response_body,
            extra={"request_id": "-"},
        )
        return
    except HTTPError as exc:
        error_body = _truncate_log_text(_read_response_body(exc))
        logger.debug(
            "Gotify response method=%s url=%s status=%s body=%s",
            query_req.get_method(),
            query_req.full_url,
            exc.code,
            error_body,
            extra={"request_id": "-"},
        )
        if exc.code != 403:
            raise

    header_headers = {
        "Content-Type": "application/json",
        "User-Agent": "TimeAssistant/1.0 (+https://timeassistant.local)",
        "Accept": "application/json, text/plain, */*",
        "X-Gotify-Key": token,
    }
    header_req = Request(message_url, data=body, headers=header_headers)
    logger.debug(
        "Gotify request retry method=%s url=%s task_id=%s auth=%s",
        header_req.get_method(),
        header_req.full_url,
        getattr(task, "id", "-"),
        "header",
        extra={"request_id": "-"},
    )
    try:
        header_response = urlopen(header_req, timeout=10)
        header_body = _truncate_log_text(_read_response_body(header_response))
        logger.debug(
            "Gotify response method=%s url=%s status=%s body=%s",
            header_req.get_method(),
            header_req.full_url,
            getattr(header_response, "status",
                    getattr(header_response, "code", "unknown")),
            header_body,
            extra={"request_id": "-"},
        )
    except HTTPError as header_exc:
        header_error_body = _truncate_log_text(_read_response_body(header_exc))
        logger.debug(
            "Gotify response method=%s url=%s status=%s body=%s",
            header_req.get_method(),
            header_req.full_url,
            header_exc.code,
            header_error_body,
            extra={"request_id": "-"},
        )
        raise


def _send_bark(task, config, message):
    base_url = (config.get("base_url") or "https://api.day.app").rstrip("/")
    device_key = config.get("device_key")
    username = config.get("username")
    password = config.get("password")
    if not device_key:
        raise ValueError("Bark config requires device_key")
    bark_params = _build_bark_params(task)
    query = urlencode(bark_params)
    full_url = base_url + "/" + device_key + "/?" + query
    _validate_outbound_url(full_url)
    headers = {
        "User-Agent": "TimeAssistant/1.0 (+https://timeassistant.local)",
        "Accept": "application/json, text/plain, */*",
    }
    if username and password:
        token = b64encode("{0}:{1}".format(username, password).encode("utf-8"))
        headers["Authorization"] = "Basic {0}".format(
            token.decode("ascii")
        )
    req = Request(full_url, headers=headers)
    logger.debug(
        "Bark request prepared method=%s url=%s task_id=%s",
        req.get_method(),
        req.full_url,
        getattr(task, "id", "-"),
        extra={"request_id": "-"},
    )
    try:
        response = urlopen(req, timeout=10)
        response_body = _truncate_log_text(_read_response_body(response))
        logger.debug(
            "Bark response method=%s url=%s status=%s body=%s",
            req.get_method(),
            req.full_url,
            getattr(response, "status", getattr(response, "code", "unknown")),
            response_body,
            extra={"request_id": "-"},
        )
    except HTTPError as exc:
        error_body = _truncate_log_text(_read_response_body(exc))
        logger.debug(
            "Bark response method=%s url=%s status=%s body=%s",
            req.get_method(),
            req.full_url,
            exc.code,
            error_body,
            extra={"request_id": "-"},
        )
        if exc.code != 403:
            raise
        # Some self-hosted Bark deployments reject GET requests from
        # non-browser clients but accept POST with the same payload.
        post_url = base_url + "/" + device_key + "/"
        body = urlencode({
            key: value for key, value in bark_params.items()
            if value is not None
        }).encode("utf-8")
        post_headers = dict(headers)
        post_headers["Content-Type"] = "application/x-www-form-urlencoded"
        post_req = Request(post_url, data=body, headers=post_headers)
        logger.debug(
            "Bark request retry method=%s url=%s task_id=%s",
            post_req.get_method(),
            post_req.full_url,
            getattr(task, "id", "-"),
            extra={"request_id": "-"},
        )
        try:
            post_response = urlopen(post_req, timeout=10)
            post_body = _truncate_log_text(_read_response_body(post_response))
            logger.debug(
                "Bark response method=%s url=%s status=%s body=%s",
                post_req.get_method(),
                post_req.full_url,
                getattr(post_response, "status",
                        getattr(post_response, "code", "unknown")),
                post_body,
                extra={"request_id": "-"},
            )
        except HTTPError as post_exc:
            post_error_body = _truncate_log_text(_read_response_body(post_exc))
            logger.debug(
                "Bark response method=%s url=%s status=%s body=%s",
                post_req.get_method(),
                post_req.full_url,
                post_exc.code,
                post_error_body,
                extra={"request_id": "-"},
            )
            raise


def send_notification(provider, task, config, notify_at):
    """Dispatch one task reminder to the selected provider adapter."""
    message = _build_task_message(task, notify_at)
    logger.info(
        "Sending notification provider=%s task_id=%s",
        provider,
        task.id,
        extra={"request_id": "-"},
    )
    if provider == "email":
        _send_email(task, config, message)
    elif provider == "feishu":
        _send_feishu(config, message, getattr(getattr(task, "user", None), "email", None))
    elif provider == "dingtalk":
        _send_dingtalk(config, message)
    elif provider == "qq":
        _send_qq(config, message)
    elif provider == "gotify":
        _send_gotify(task, config, message)
    elif provider == "bark":
        _send_bark(task, config, message)
    else:
        raise ValueError("Unsupported provider: {0}".format(provider))


def send_user_message(provider, config, title, message, user=None):
    """Dispatch a general-purpose message through a notify provider."""
    message_task = type("MessageTask", (), {"title": title})()
    if provider == "email":
        _send_email_message(config, title, message)
    elif provider == "feishu":
        _send_feishu(config, message, getattr(user, "email", None))
    elif provider == "dingtalk":
        _send_dingtalk(config, message)
    elif provider == "qq":
        _send_qq(config, message)
    elif provider == "gotify":
        _send_gotify(message_task, config, message)
    elif provider == "bark":
        _send_bark(message_task, config, message)
    else:
        raise ValueError("Unsupported provider: {0}".format(provider))


def get_task_notify_at(task):
    """Expose the reminder timestamp calculation from the Task model."""
    return task.get_notify_at()


def get_task_expiry_at(task):
    """Return the task's actual schedule boundary for overdue protection."""
    return task.due_date or task.start_at or task.reminder_at


def send_due_notifications_for_user(user, now=None):
    """Process all due reminders for a single user.

    This function is intentionally provider-agnostic: it loads enabled provider
    configs once, finds due tasks, then records sent/failed/skipped channels in
    a normalized result structure for API responses and scheduler logs.
    """
    now = now or utc_now()

    provider_configs = {
        item.provider: item
        for item in NotificationConfig.query.filter_by(user_id=user.id,
                                                       enabled=True).all()
    }

    due_tasks = (Task.query.filter_by(user_id=user.id,
                                      notify_enabled=True).filter(
                                          Task.status != "completed",
                                          Task.notified_at.is_(None)).all())

    processed = []
    sent_count = 0

    for task in due_tasks:
        notify_at = get_task_notify_at(task)
        if notify_at is None or notify_at > now:
            continue

        expiry_at = get_task_expiry_at(task)
        if expiry_at is not None and expiry_at < now:
            task.notified_at = now
            logger.info(
                "Skipping overdue notification task_id=%s notify_at=%s expiry_at=%s",
                task.id,
                serialize_datetime(notify_at),
                serialize_datetime(expiry_at),
                extra={"request_id": "-"},
            )
            continue

        task_result = {
            "task_id": task.id,
            "notify_at": serialize_datetime(notify_at),
            "sent_channels": [],
            "failed_channels": [],
            "skipped_channels": [],
        }

        for channel in task.notify_channels:
            config = provider_configs.get(channel)
            if config is None:
                logger.warning(
                    "Notification config missing "
                    "user_id=%s task_id=%s provider=%s",
                    user.id,
                    task.id,
                    channel,
                    extra={"request_id": "-"},
                )
                task_result["skipped_channels"].append(channel)
                continue

            try:
                send_notification(channel, task, config.config, notify_at)
                task_result["sent_channels"].append(channel)
                sent_count += 1
            except (HTTPError, URLError, ValueError,
                    smtplib.SMTPException) as exc:
                logger.exception(
                    "Notification send failed "
                    "user_id=%s task_id=%s provider=%s",
                    user.id,
                    task.id,
                    channel,
                    extra={"request_id": "-"},
                )
                task_result["failed_channels"].append({
                    "provider": channel,
                    "error": str(exc)
                })

        if task_result["sent_channels"]:
            task.notified_at = now
            logger.info(
                "Notification sent task_id=%s channels=%s",
                task.id,
                ",".join(task_result["sent_channels"]),
                extra={"request_id": "-"},
            )

        processed.append(task_result)

    db.session.commit()
    logger.info(
        "Processed due notifications user_id=%s sent_count=%s task_count=%s",
        user.id,
        sent_count,
        len(processed),
        extra={"request_id": "-"},
    )
    return {"processed": processed, "sent_count": sent_count}


def send_due_notifications_for_all_users(now=None):
    """Run due-notification processing for every user in the system."""
    now = now or utc_now()
    users = User.query.all()

    sent_count = 0
    processed = []
    for user in users:
        result = send_due_notifications_for_user(user, now=now)
        sent_count += result["sent_count"]
        processed.extend(result["processed"])

    return {"processed": processed, "sent_count": sent_count}


def push_message_for_user(user, title, message, providers=None):
    """Send a generic message to the user's enabled notify channels."""
    provider_configs = {
        item.provider: item
        for item in NotificationConfig.query.filter_by(
            user_id=user.id,
            enabled=True,
        ).all()
    }

    requested_providers = providers or sorted(provider_configs.keys())
    result = {
        "sent_count": 0,
        "sent_channels": [],
        "failed_channels": [],
    }

    for provider in requested_providers:
        config = provider_configs.get(provider)
        if config is None:
            continue
        try:
            send_user_message(provider, config.config, title, message, user=user)
            result["sent_channels"].append(provider)
            result["sent_count"] += 1
        except (HTTPError, URLError, ValueError, smtplib.SMTPException) as exc:
            result["failed_channels"].append(
                {"provider": provider, "error": str(exc)}
            )

    return result
