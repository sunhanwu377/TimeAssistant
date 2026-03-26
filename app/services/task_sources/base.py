class BaseTaskSourceAdapter(object):
    provider = ""

    def get_capabilities(self):
        return []

    def validate_config(self, auth_config, sync_config, existing_source=None):
        return None

    def pull_changes(self, task_source):
        raise NotImplementedError

    def create_remote_task(self, task_source, task):
        raise NotImplementedError

    def update_remote_task(self, task_source, task, link):
        raise NotImplementedError

    def complete_remote_task(self, task_source, task, link):
        raise NotImplementedError

    def reopen_remote_task(self, task_source, task, link):
        raise NotImplementedError

    def delete_remote_task(self, task_source, task, link):
        raise NotImplementedError
