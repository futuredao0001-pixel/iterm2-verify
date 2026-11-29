#!/usr/bin/env python3
"""probe_compat2.py —— 兼容性探针 v2（加入 tmux）

测试矩阵：
  bash   直接
  zsh    直接
  tmux   在 tmux 会话里 cat
  tmux -L 在 tmux 里 + passthrough 允许
  screen 如果装了

判断标准：iTerm2 是否把 APC 响应写回真实 PTY。
"""
import fcntl
import os
import pty
import select
import time
import traceback

LOG = "/tmp/lsh.log"


def log(m):
    try:
        with open(LOG, "a") as f:
            f.write(str(m) + "\n")
    except Exception:
        pass


# (名字, argv, 是否需要事后清场)
CASES = [
    ("bash",   ["/bin/bash", "-l"]),
    ("zsh",    ["/bin/zsh", "-l"]),
    ("tmux",   ["/tmp/tmux_runner.sh", "plain"]),
    ("tmux_pt", ["/tmp/tmux_runner.sh", "passthrough"]),
]


def run_case(argv):
    """在一个内层 pty 里跑，输出转发到真实 tty，返回 iTerm2 的响应"""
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
        if time.time() - start > 12:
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

    # 读 iTerm2 响应
    cap = b""
    end = time.time() + 4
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
    log("=== compat2 probe start ===")
    try:
        import tty as ttymod
        ttymod.setraw(0, ttymod.TCSANOW)
        log("raw mode")
    except Exception:
        log("setraw failed")
    try:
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
        # 先清残留
        end = time.time() + 0.5
        while time.time() < end:
            try:
                r, _, _ = select.select([0], [], [], 0.2)
                if r:
                    os.read(0, 65536)
            except Exception:
                break
        b = run_case(argv)
        hit = b"\x1b_G" in b
        results.append((name, len(b), hit))
        log("  %s -> %d bytes, ESC_G=%s" % (name, len(b), "YES" if hit else "no"))

    log("=== COMPAT SUMMARY ===")
    for n, l, h in results:
        log("  %-10s %6d bytes  %s" % (n, l, "TRIGGERED" if h else "not-triggered"))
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
