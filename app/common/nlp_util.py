import re
from datetime import datetime, timedelta

import dateparser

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
    def _clean_task_title(text, time_text):
        """Remove the time fragment and common helper verbs from task text."""
        title = text.replace(time_text, "", 1).strip()
        title = re.sub(r"\s+", "", title)
        title = re.sub(r"^(在|于|完成|提醒|去|要)", "", title)
        title = re.sub(r"(完成|提醒|去|要)$", "", title)
        title = title.strip("，,。.!！?？ ")
        return title

    @staticmethod
    def _extract_time_text(text):
        """Find the time phrase inside the original sentence."""
        patterns = (
            r"(今天|明天|后天)?(上午|中午|下午|晚上)?"
            r"[零一二两三四五六七八九十\d]+点"
            r"([零一二两三四五六七八九十\d]+分?)?(半)?",
            r"(今天|明天|后天)?(上午|中午|下午|晚上)?\d{1,2}:\d{2}",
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

        time_match = re.search(
            r"(?P<hour>[零一二两三四五六七八九十\d]+)"
            r"(?:点|:)"
            r"(?:(?P<minute>[零一二两三四五六七八九十\d]{1,2})分?)?"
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

        now = now or datetime.now()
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

        return {
            "title": title,
            "scheduled_at": scheduled_at.replace(second=0, microsecond=0),
            "source_text": normalized,
            "time_text": time_text,
        }
