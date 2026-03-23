from datetime import datetime


def parse_iso_datetime(value):
    if value is None:
        return None
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1]
    try:
        return datetime.fromisoformat(normalized)
    except AttributeError:
        formats = ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M")
        for fmt in formats:
            try:
                return datetime.strptime(normalized, fmt)
            except ValueError:
                continue
        raise ValueError("Invalid datetime format")
    except ValueError:
        raise ValueError("Invalid datetime format")
