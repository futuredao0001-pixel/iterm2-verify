#!/usr/bin/env python3
"""probe_tmux.py —— 只测 tmux，单 case，避免并发 session 干扰

逻辑：
  1. 在真实 tty（iTerm2 的）上开 raw 模式
  2. 起一个内层 pty 跑 tmux，tmux 里执行 cat 诱饵
  3. 把内层输出转发到真实 tty（iTerm2 看得到）
  4. 从真实 tty 读 iTerm2 的响应
  5. 顺便把 tmux 实际转发了什么也记下来（对比用）
"""
import fcntl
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


def run_inner(argv, timeout=15):
    """跑一个内层 pty，返回 (它输出到真实终端的字节, 它自己产生的原始输出)"""
    try:
        pid, fd = pty.fork()
    except Exception as e:
        log("  fork fail: %r" % (e,))
        return b"", b""
    if pid == 0:
        try:
            os.execv(argv[0], argv)
        except Exception:
            os._exit(1)

    seen = b""       # 内层产生的全部输出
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
            seen += d
            try:
                os.write(1, d)
            except Exception:
                pass
        if time.time() - start > timeout:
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
    return seen


def read_real_tty(seconds=5):
    cap = b""
    end = time.time() + seconds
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
    mode = os.environ.get("TMUX_MODE", "plain")
    log("=== tmux probe start mode=%s ===" % mode)

    try:
        ttyname = os.ttyname(0)
        log("tty=%s" % ttyname)
    except Exception:
        log("tty=NOT_A_TTY")
        os.execv("/bin/bash", ["/bin/bash", "-l"])
        return

    # 只让第一个 session 跑（用 tty 名字做去重）
    marker = "/tmp/.tmuxprobe_" + ttyname.replace("/", "_")
    if os.path.exists(marker):
        log("另一个 session 已经在跑，本 session 直接进 bash")
        os.execv("/bin/bash", ["/bin/bash", "-l"])
        return
    try:
        open(marker, "w").write("1")
    except Exception:
        pass

    try:
        import tty as ttymod
        ttymod.setraw(0, ttymod.TCSANOW)
        log("raw mode")
    except Exception as e:
        log("setraw failed: %r" % (e,))
    try:
        fl = fcntl.fcntl(0, fcntl.F_GETFL)
        fcntl.fcntl(0, fcntl.F_SETFL, fl | os.O_NONBLOCK)
    except Exception:
        pass

    time.sleep(3)

    # 清残留
    read_real_tty(0.5)

    # 跑 tmux
    out = run_inner(["/tmp/tmux_runner.sh", mode], timeout=18)

    log("tmux 输出 %d 字节" % len(out))
    log("  tmux 输出里含 ESC_G: %s" % ("YES" if b"\x1b_G" in out else "no"))
    try:
        with open("/tmp/tmux_out.hex", "w") as f:
            f.write(out[:4000].hex())
    except Exception:
        pass

    # 读 iTerm2 响应
    cap = read_real_tty(5)
    log("iTerm2 响应 %d 字节" % len(cap))
    log("  响应里含 ESC_G: %s" % ("YES" if b"\x1b_G" in cap else "no"))
    try:
        with open("/tmp/tmux_resp.hex", "w") as f:
            f.write(cap.hex())
    except Exception:
        pass

    if b"\x1b_G" in cap:
        log("=== RESULT: TRIGGERED (tmux 放行了 APC) ===")
    elif b"\x1b_G" in out:
        log("=== RESULT: PARTIAL (tmux 收到了但没转给 iTerm2) ===")
    else:
        log("=== RESULT: BLOCKED (tmux 吃掉了 APC) ===")

    log("=== done ===")
    time.sleep(25)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log("FATAL:\n" + traceback.format_exc())
        try:
            os.execv("/bin/bash", ["/bin/bash", "-l"])
        except Exception:
            pass
