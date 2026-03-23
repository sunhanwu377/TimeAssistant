from app.common.nlp_util import NLPUtil


def parse_natural_language_task(text, now=None):
    return NLPUtil.parse_task_text(text, now=now)
