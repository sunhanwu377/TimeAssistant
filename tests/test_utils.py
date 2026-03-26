from datetime import datetime

from app.common.time import parse_timezone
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


def test_parse_natural_language_supports_spaced_minute_phrase():
    result = parse_natural_language_task("今天上午两点 15分提醒测试",
                                         now=datetime(2026, 3, 22, 10, 0, 0))

    assert result["title"] == "测试"
    assert result["scheduled_at"] == datetime(2026, 3, 22, 2, 15, 0)


def test_parse_natural_language_supports_fully_spaced_time_phrase():
    result = parse_natural_language_task("今天上午 2 点 15 分提醒测试",
                                         now=datetime(2026, 3, 22, 10, 0, 0))

    assert result["title"] == "测试"
    assert result["scheduled_at"] == datetime(2026, 3, 22, 2, 15, 0)


def test_parse_natural_language_extracts_inline_tags():
    result = parse_natural_language_task("今天下午三点完成代码开发 #Work #后端",
                                         now=datetime(2026, 3, 22, 10, 0, 0))

    assert result["title"] == "代码开发"
    assert result["tags"] == ["work", "后端"]


def test_parse_timezone_supports_offset_format():
    resolved = parse_timezone("+8")
    converted = datetime(2026, 3, 22, 12, 0, 0, tzinfo=resolved)

    assert converted.utcoffset().total_seconds() == 8 * 3600
