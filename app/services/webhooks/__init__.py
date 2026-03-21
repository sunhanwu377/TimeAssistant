from app.services.webhooks.memos import MemosWebhookHandler

SUPPORTED_WEBHOOK_PROVIDERS = ("memos", )

_HANDLERS = {
    "memos": MemosWebhookHandler(),
}


def get_webhook_handler(provider):
    return _HANDLERS.get(provider)
