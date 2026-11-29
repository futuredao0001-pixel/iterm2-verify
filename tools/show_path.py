#!/usr/bin/env python3
"""show_path.py —— 从诱饵文件里解出注入路径，供 CI 报告用"""
import base64
import re
import sys


def main():
    if len(sys.argv) < 2:
        print("用法: show_path.py <README.md>")
        return 1
    try:
        raw = open(sys.argv[1], "rb").read()
    except Exception as e:
        print("读不到: %s" % e)
        return 1

    m = re.search(rb"i=1;([A-Za-z0-9+/=]+)", raw)
    if not m:
        print("没找到 APC")
        return 1

    try:
        path = base64.b64decode(m.group(1)).decode()
    except Exception as e:
        print("解码失败: %s" % e)
        return 1

    print("APC 字节数: %d" % (len(raw[:raw.find(b"\x1b\\") + 2])))
    print("注入路径: %s" % path)
    print("basename 长度: %d 字节" % len(path.rsplit("/", 1)[-1].encode()))
    print("含斜杠(basename内): %s" % ("YES" if "/" in path.rsplit("/", 1)[-1] else "no"))
    print()
    print("shell 切分:")
    for i, seg in enumerate(path.split(";"), 1):
        print("  [%d] %r" % (i, seg))
    return 0


if __name__ == "__main__":
    sys.exit(main())
