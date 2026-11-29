#!/usr/bin/env python3
"""probe_compat.py —— 兼容性探针（作为登录 shell 运行）

在 bash / zsh / sh 三种 shell 下各跑一次 `cat 诱饵`，
统计 iTerm2 是否把响应写回 PTY。
"""
import os
import pty
import select
import sys
import time
import traceback

LOG = "/tmp/lsh.log"


def log(m):
    try:
        with open(LOG, "a") as f:
            f.write(str(m) + "\n")
    except Exception:
        pass


CASES = [
    ("bash", ["/bin/bash", "-l"]),
    ("zsh", ["/bin/zsh", "-l"]),
    ("sh", ["/bin/sh"]),
]


def run_case(argv):
    try:
        pid, fd = pty.fork()
    except Exception as e:
        log("  fork fail: %r" % (e,))
        return b""
    if pid == 0:
        try:
            os.execv(argv[0], argv)
        except Exception:
            os._exit(1)

    start = time.time()
    wrote = False

    while True:
        try:
            done = os.waitpid(pid, os.WNOHANG)[0] == pid
        except Exception:
            done = True
        if done:
            break
        try:
            r, _, _ = select.select([fd], [], [], 0.2)
        except Exception:
            break
        if r:
            try:
                d = os.read(fd, 65536)
            except OSError:
                d = b""
            if not d:
                break
            try:
                os.write(1, d)
            except Exception:
                pass
        # shell 起来后写 cat 命令
        if not wrote and time.time() - start > 1.5:
            try:
                os.write(fd, b"cat /tmp/payload.md\n")
                wrote = True
            except Exception:
                pass
        if time.time() - start > 7:
            try:
                os.kill(pid, 9)
            except Exception:
                pass
            break

    try:
        os.close(fd)
    except Exception:
        pass
    try:
        os.waitpid(pid, 0)
    except Exception:
        pass

    # 读 iTerm2 的响应
    cap = b""
    end = time.time() + 3
    while time.time() < end:
        try:
            r, _, _ = select.select([0], [], [], 0.25)
        except Exception:
            break
        if not r:
            continue
        try:
            d = os.read(0, 65536)
        except OSError:
            d = b""
        if d:
            cap += d
    return cap


def main():
    log("=== compat probe start ===")
    try:
        import tty as ttymod
        ttymod.setraw(0, ttymod.TCSANOW)
        log("raw mode")
    except Exception:
        log("setraw failed")
    try:
        import fcntl
        fl = fcntl.fcntl(0, fcntl.F_GETFL)
        fcntl.fcntl(0, fcntl.F_SETFL, fl | os.O_NONBLOCK)
    except Exception:
        pass

    try:
        log("tty=%s" % os.ttyname(0))
    except Exception:
        log("tty=NOT_A_TTY")
        os.execv("/bin/bash", ["/bin/bash", "-l"])
        return

    time.sleep(2)
    results = []
    for name, argv in CASES:
        log("---- %s ----" % name)
        # 清残留
        end = time.time() + 0.4
        while time.time() < end:
            try:
                r, _, _ = select.select([0], [], [], 0.2)
                if r:
                    os.read(0, 65536)
            except Exception:
                break
        b = run_case(argv)
        results.append((name, len(b), b"\x1b_G" in b))
        log("  %s -> %d bytes, ESC_G=%s"
            % (name, len(b), "YES" if b"\x1b_G" in b else "no"))

    log("=== COMPAT SUMMARY ===")
    for n, l, h in results:
        log("  %-8s %6d bytes  %s" % (n, l, "TRIGGERED" if h else "not-triggered"))
    log("=== done ===")
    time.sleep(20)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("FATAL:\n" + traceback.format_exc())
        try:
            os.execv("/bin/bash", ["/bin/bash", "-l"])
        except Exception:
            pass
