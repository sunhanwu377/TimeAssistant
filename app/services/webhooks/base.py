class BaseWebhookHandler(object):
    provider = ""
    supported_events = ()

    def validate_payload(self, payload):
        if not isinstance(payload, dict):
            raise ValueError("Webhook payload must be a JSON object")

        event = payload.get("event")
        data = payload.get("data")
        if not event:
            raise ValueError("Webhook payload missing event")
        if event not in self.supported_events:
            raise ValueError("Unsupported event: {0}".format(event))
        if not isinstance(data, dict):
            raise ValueError("Webhook payload missing data")

        return event, data

    def handle(self, task_source, payload):
        event, data = self.validate_payload(payload)
        return self.handle_event(task_source, event, data, payload)

    def handle_event(self, task_source, event, data, payload):
        raise NotImplementedError
