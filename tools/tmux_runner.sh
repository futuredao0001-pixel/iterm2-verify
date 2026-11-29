#!/bin/bash
# tmux_runner.sh —— 在 tmux 里 cat 诱饵，用于兼容性测试
# 用法：tmux_runner.sh plain|passthrough
MODE="${1:-plain}"

if ! command -v tmux >/dev/null 2>&1; then
    echo "NO_TMUX"
    exit 0
fi

# 每个测试用独立 socket，避免互相干扰
SOCK="compat_$$"

if [ "$MODE" = "passthrough" ]; then
    # 开启 allow-passthrough，让 tmux 把不认识的转义序列透传给终端
    tmux -L "$SOCK" -f /dev/null new-session -d -s t "cat /tmp/payload.md; sleep 4" 2>/dev/null
    tmux -L "$SOCK" set -g allow-passthrough on 2>/dev/null
    tmux -L "$SOCK" set -g escape-time 0 2>/dev/null
else
    tmux -L "$SOCK" -f /dev/null new-session -d -s t "cat /tmp/payload.md; sleep 4" 2>/dev/null
fi

# 附着上去把内容显示出来
# -d 是不附着；这里需要附着才能让输出到达终端
tmux -L "$SOCK" attach -t t 2>/dev/null
RC=$?

# 清理
tmux -L "$SOCK" kill-server 2>/dev/null
exit $RC
