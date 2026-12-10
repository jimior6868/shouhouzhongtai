"""提交前密钥扫描（ADR-008）：发现疑似密钥、令牌、手机号就失败。

用法：python scripts/secret_scan.py            扫描 git 已跟踪和待提交的文件
"""
from __future__ import annotations

import re
import subprocess
import sys

PATTERNS = {
    "钉钉 Webhook 令牌": re.compile(r"oapi\.dingtalk\.com/robot/send\?access_token=[0-9a-f]{20,}"),
    "钉钉加签密钥": re.compile(r"\bSEC[0-9a-f]{40,}\b"),
    "疑似 appsecret/token 赋值": re.compile(
        r"(?i)\b(app_?secret|access_?token|app_?key|secret_?key|password)\b\s*[:=]\s*['\"][^'\"\s]{12,}['\"]"),
    "私钥": re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "手机号": re.compile(r"(?<![\d*])1[3-9]\d{9}(?![\d*])"),
}
ALLOW_FILES = {"scripts/secret_scan.py"}
SKIP_SUFFIX = (".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".lock")


def files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                         capture_output=True, text=True, check=True).stdout
    return [f for f in out.splitlines() if f and f not in ALLOW_FILES and not f.endswith(SKIP_SUFFIX)]


def main() -> int:
    hits = []
    for f in files():
        try:
            text = open(f, encoding="utf-8").read()
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            continue
        for name, pat in PATTERNS.items():
            for m in pat.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                hits.append(f"{f}:{line}: {name}")
    if hits:
        print("发现疑似敏感信息，请删除后再提交：")
        print("\n".join(hits))
        return 1
    print("密钥扫描通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
