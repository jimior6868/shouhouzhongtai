"""个人信息处理（ADR-007、C-14）：入库前去掉或打码。"""
from __future__ import annotations

import re

_MOBILE = re.compile(r"(?<!\d)(1[3-9]\d)\d{4}(\d{4})(?!\d)")
# 座机或带区号的号码，例如 010-12345678、0571 8888 6666
_LANDLINE = re.compile(r"(?<!\d)(0\d{2,3})[-\s]?\d{3,4}[-\s]?(\d{4})(?!\d)")


def mask_phones(text: str | None) -> str | None:
    """把文本里的手机号、座机号打码，只留前三位和后四位。"""
    if text is None:
        return None
    text = _MOBILE.sub(r"\1****\2", text)
    return _LANDLINE.sub(r"\1-****\2", text)
