from datetime import datetime

from app.common.nlp import parse_natural_language_task
from app.common.nlp_util import NLPUtil


def test_parse_natural_language_task_supports_chinese_time():
    result = parse_natural_language_task("今天下午三点完成代码开发",
                                         now=datetime(2026, 3, 22, 10, 0, 0))

    assert result["title"] == "代码开发"
    assert result["scheduled_at"] == datetime(2026, 3, 22, 15, 0, 0)


def test_nlp_util_parses_relative_chinese_text():
    result = NLPUtil.parse_task_text("明天上午9点提醒开会",
                                     now=datetime(2026, 3, 22, 10, 0, 0))

    assert result["title"] == "开会"
    assert result["scheduled_at"] == datetime(2026, 3, 23, 9, 0, 0)


def test_parse_natural_language_supports_weekly_phrase():
    result = parse_natural_language_task("下周一上午九点每周例会",
                                         now=datetime(2026, 3, 22, 10, 0, 0))

    assert result["title"] == "例会"
    assert result["scheduled_at"] == datetime(2026, 3, 23, 9, 0, 0)
    assert result["recurrence_rule"] == "weekly"
    assert result["recurrence_interval"] == 1
    assert result["recurrence_days"] == [0]
