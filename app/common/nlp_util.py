import re
from datetime import datetime, timedelta

import dateparser

from app.common.time import local_now_naive

CHINESE_DIGITS = {
    "零": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
}

CHINESE_WEEKDAY = {
    "一": 0,
    "二": 1,
    "三": 2,
    "四": 3,
    "五": 4,
    "六": 5,
    "日": 6,
    "天": 6,
    "七": 6,
}

RELATIVE_TIME_ALIASES = (
    ("今天晚上", 0, "晚上"),
    ("今天早上", 0, "上午"),
    ("今晚", 0, "晚上"),
    ("今早", 0, "上午"),
    ("今晨", 0, "上午"),
    ("明天晚上", 1, "晚上"),
    ("明天早上", 1, "上午"),
    ("明晚", 1, "晚上"),
    ("明早", 1, "上午"),
    ("后天晚上", 2, "晚上"),
    ("后天早上", 2, "上午"),
)

class NLPUtil(object):
    """Utility class for parsing simple Chinese task scheduling phrases.

    The parser focuses on the language patterns used by this project.
    It extracts a time fragment, normalizes it into a concrete datetime
    string, then lets `dateparser` finish the final parsing.
    """
    @staticmethod
    def _parse_chinese_number(token):
        """Convert simple Chinese numerals such as `三` to int."""
        normalized = token.strip()
        if normalized.isdigit():
            return int(normalized)
        if normalized == "十":
            return 10
        if "十" in normalized:
            parts = normalized.split("十", 1)
            tens = 1 if parts[0] == "" else CHINESE_DIGITS.get(parts[0])
            ones = 0 if parts[1] == "" else CHINESE_DIGITS.get(parts[1])
            if tens is None or ones is None:
                raise ValueError("Unsupported Chinese number")
            return tens * 10 + ones
        total = 0
        for char in normalized:
            if char not in CHINESE_DIGITS:
                raise ValueError("Unsupported Chinese number")
            total = total * 10 + CHINESE_DIGITS[char]
        return total

    @staticmethod
    def _extract_inline_tags(text):
        tags = []
        seen = set()
        for raw_tag in re.findall(r"#([^\s#]+)", text or ""):
            cleaned = raw_tag.strip().lower()
            if cleaned and cleaned not in seen:
                tags.append(cleaned)
                seen.add(cleaned)
        return tags

    @staticmethod
    def _clean_task_title(text, time_text):
        """Remove the time fragment and common helper verbs from task text."""
        title = text.replace(time_text, "", 1).strip()
        title = re.sub(r"#([^\s#]+)", "", title)
        title = re.sub(
            r"(\d+(?:\.\d+)?\s*(小时|分钟|分)|[零一二两三四五六七八九十百]+\s*(小时|分钟|分)|半\s*小时)",
            "",
            title,
        )
        title = re.sub(r"\s+", "", title)
        title = re.sub(r"^(在|于|完成|提醒|去|要)", "", title)
        title = re.sub(r"(完成|提醒|去|要)$", "", title)
        title = re.sub(r"^每周", "", title)
        title = title.strip("，,。.!！?？ ")
        return title

    @classmethod
    def _extract_duration_minutes(cls, text):
        normalized = str(text or "")
        pattern = re.search(
            r"(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>小时|分钟|分)"
            r"|(?P<half>半)\s*(?P<half_unit>小时)",
            normalized,
        )
        if pattern is None:
            chinese_pattern = re.search(
                r"(?P<value>[零一二两三四五六七八九十百]+)\s*(?P<unit>小时|分钟|分)",
                normalized,
            )
            if chinese_pattern is None:
                return None
            value = cls._parse_chinese_number(chinese_pattern.group("value"))
            unit = chinese_pattern.group("unit")
        elif pattern.group("half"):
            value = 0.5
            unit = pattern.group("half_unit")
        else:
            value = float(pattern.group("value"))
            unit = pattern.group("unit")

        if unit == "小时":
            return int(round(value * 60))
        return int(round(value))

    @staticmethod
    def _extract_time_text(text):
        """Find the time phrase inside the original sentence."""
        patterns = (
            r"(今天晚上|今天早上|今晚|今早|今晨|明天晚上|明天早上|明晚|明早|后天晚上|后天早上|今天|明天|后天|本周|下周)?(周|星期)?[一二三四五六日天]?(上午|中午|下午|晚上)?"
            r"\s*[零一二两三四五六七八九十\d]+\s*点"
            r"\s*([零一二两三四五六七八九十\d]+\s*分?)?\s*(半)?",
            r"(今天晚上|今天早上|今晚|今早|今晨|明天晚上|明天早上|明晚|明早|后天晚上|后天早上|今天|明天|后天|本周|下周)?(周|星期)?[一二三四五六日天]?(上午|中午|下午|晚上)?\d{1,2}:\d{2}",
        )

        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(0)
        return None

    @classmethod
    def _normalize_time_text(cls, time_text, now):
        """Normalize relative Chinese time text into a local timestamp."""
        normalized = time_text
        target_date = now.date()

        week_match = None
        if ("周" in normalized) or ("星期" in normalized) or ("下周" in normalized) or (
                "本周" in normalized):
            week_match = re.search(
                r"(下周|本周)?(?:周|星期)([一二三四五六日天])", normalized)

        if week_match:
            prefix = week_match.group(1)
            weekday_char = week_match.group(2)
            weekday = CHINESE_WEEKDAY.get(weekday_char)
            if weekday is None:
                raise ValueError("Unsupported weekday in text")
            days_ahead = (weekday - now.weekday() + 7) % 7
            if prefix == "下周":
                if days_ahead == 0:
                    days_ahead = 7
            elif prefix == "本周":
                pass
            else:
                # 没有前缀的“周一”视为最近的该星期，若今天已过则到下一周。
                pass
            target_date = now.date() + timedelta(days=days_ahead)
            normalized = normalized.replace(week_match.group(0), "", 1)
        else:
            alias_period = None
            for keyword, offset, inferred_period in RELATIVE_TIME_ALIASES:
                if keyword in normalized:
                    target_date = now.date() + timedelta(days=offset)
                    normalized = normalized.replace(keyword, "", 1)
                    alias_period = inferred_period
                    break
            for keyword, offset in (("今天", 0), ("明天", 1), ("后天", 2)):
                if keyword in normalized:
                    target_date = now.date() + timedelta(days=offset)
                    normalized = normalized.replace(keyword, "", 1)
                    break

        period = None
        for keyword in ("上午", "中午", "下午", "晚上"):
            if keyword in normalized:
                period = keyword
                normalized = normalized.replace(keyword, "", 1)
                break
        if period is None:
            period = alias_period

        time_match = re.search(
            r"(?P<hour>[零一二两三四五六七八九十\d]+)"
            r"\s*(?:点|:)\s*"
            r"(?:(?P<minute>[零一二两三四五六七八九十\d]{1,2})\s*分?)?\s*"
            r"(?P<half>半)?",
            normalized,
        )
        if time_match is None:
            colon_match = re.search(r"(?P<hour>\d{1,2}):(?P<minute>\d{2})",
                                    normalized)
            if colon_match is None:
                raise ValueError("Unable to parse time from text")
            hour = int(colon_match.group("hour"))
            minute = int(colon_match.group("minute"))
        else:
            hour = cls._parse_chinese_number(time_match.group("hour"))
            minute = 30 if time_match.group("half") else 0
            if time_match.group("minute"):
                minute = cls._parse_chinese_number(time_match.group("minute"))

        if period == "下午" and hour < 12:
            hour += 12
        elif period == "晚上" and hour < 12:
            hour += 12
        elif period == "中午" and hour < 11:
            hour += 12
        elif period == "上午" and hour == 12:
            hour = 0

        if hour > 23 or minute > 59:
            raise ValueError("Parsed time is out of range")

        return "{0} {1:02d}:{2:02d}".format(target_date.isoformat(), hour,
                                            minute)

    @classmethod
    def parse_task_text(cls, text, now=None):
        """Parse a sentence like `今天下午三点完成代码开发` into task metadata."""
        if not text or not text.strip():
            raise ValueError("text is required")

        normalized = text.strip()
        time_text = cls._extract_time_text(normalized)
        if not time_text:
            raise ValueError("Unable to parse time from text")

        now = now or local_now_naive()
        normalized_time_text = cls._normalize_time_text(time_text, now)

        settings = {
            "RELATIVE_BASE": now,
            "PREFER_DATES_FROM": "future",
            "RETURN_AS_TIMEZONE_AWARE": False,
        }
        scheduled_at = dateparser.parse(
            normalized_time_text, settings=settings
        )
        if scheduled_at is None:
            raise ValueError("Unable to parse time from text")

        title = cls._clean_task_title(normalized, time_text)
        if not title:
            raise ValueError("Unable to extract task title from text")

        result = {
            "title": title,
            "scheduled_at": scheduled_at.replace(second=0, microsecond=0),
            "source_text": normalized,
            "time_text": time_text,
        }
        tags = cls._extract_inline_tags(normalized)
        if tags:
            result["tags"] = tags

        estimated_duration_minutes = cls._extract_duration_minutes(normalized)
        if estimated_duration_minutes:
            result["estimated_duration_minutes"] = estimated_duration_minutes

        if "每周" in normalized:
            result["recurrence_rule"] = "weekly"
            result["recurrence_interval"] = 1
            weekday_match = re.search(r"每周(?:周|星期)?([一二三四五六日天])",
                                      normalized)
            if weekday_match:
                weekday_char = weekday_match.group(1)
                weekday = CHINESE_WEEKDAY.get(weekday_char)
                if weekday is not None:
                    result["recurrence_days"] = [weekday]
            if "recurrence_days" not in result:
                result["recurrence_days"] = [scheduled_at.weekday()]

        return result
