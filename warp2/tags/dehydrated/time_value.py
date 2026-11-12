# WARP2/warp2/tags/dehydrated/time_value.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/dehydrated/time_value.py
#  Used by   : warp2/tags/dehydrated/entry_form.py.
#  Uses      : (stdlib) re, datetime.
#  Description:
#    A time as a time value. The lane writes every time the same way
#    (2026-11-10T04:53:11.121221+00:00). Such a time is kept as its count of
#    microseconds; anything not written exactly that way is not a time value
#    here and stays a signature, so what is read back is always what was given.
#  User intention (Andrew, 2026-11-10 18:30): "The graph itself should be all
#    dehydrated. All of it. Every piece, every part, into both tags and web
#    tags." (2026-09-24): web tags "form new web forms only when needed and
#    the rest are existing web tags with alterations noted." (18:52): "We
#    don't need to throw any of that out." BUILD_LOG 1502.
# ============================================================================
"""A time held as a value, read back as it was written."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

_WRITTEN = re.compile(r"^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)\.(\d{6})\+00:00$")
_START = datetime(2000, 1, 1, tzinfo=timezone.utc)


class TimeValue:
    """Intention: between a time as the lane writes it and its microseconds."""

    @staticmethod
    def of(written: str):
        """Intention: the microseconds of a time written the lane's way, or None when it would not read back the same."""
        found = _WRITTEN.match(written) if isinstance(written, str) else None  # fault: ok not a time written the lane's way: it stays a signature
        if found is None:
            return None
        year, month, day, hour, minute, second, micro = (int(part) for part in found.groups())
        try:
            since = datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc) - _START
        except ValueError:  # fault: ok not a real date: it stays a signature
            return None
        value = (since.days * 86400 + since.seconds) * 1000000 + micro
        return value if TimeValue.written(value) == written else None

    # Intention (BUILD_LOG 1565): the second last written, kept - the lane's entries come in runs inside one second,
    # and writing the same second out again was a seventh of the time a small segment took to read (measured).
    _second: tuple = (None, "")

    @staticmethod
    def written(value: int) -> str:
        """Intention: the microseconds written the lane's way."""
        seconds, micro = divmod(int(value), 1000000)
        held, text = TimeValue._second
        if held != seconds:
            text = (_START + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%S")
            TimeValue._second = (seconds, text)
        return text + ".%06d+00:00" % micro
