#!/usr/bin/env python3
"""show_hex.py —— 把十六进制转成可读形式，供 CI 报告用

用法：
  python3 show_hex.py /tmp/readline_echo.hex
"""
import sys


def main():
    if len(sys.argv) < 2:
        print("用法: show_hex.py <file.hex>")
        return 1
    try:
        with open(sys.argv[1]) as f:
            h = f.read().strip()
        b = bytes.fromhex(h)
    except Exception as e:
        print("读不到: %s" % e)
        return 1

    print("原始 %d 字节" % len(b))
    print("首 16 字节: %s" % b[:16].hex())
    print("含 ESC_G: %s" % ("YES" if b"\x1b_G" in b else "no"))
    print()
    print("可读化:")
    s = "".join(chr(c) if 32 <= c < 127 else ("." if c < 32 else "?")
                for c in b[:2000])
    print(s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
