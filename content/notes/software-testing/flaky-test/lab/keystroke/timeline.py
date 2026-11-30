#!/usr/bin/env python3
"""hello を書いて 300ms 後に Enter を書いた 1 回の、REPL の出力の時刻を記録する（動く図の元）。

出力の中の \\x1b[14t は、端末に画面の大きさを画素で尋ねる問い合わせ。疑似端末は答えないので、
REPL は答えを待って入力を読み続け、その間に届いたバイトを捨てる。
使い方: python3 timeline.py ./repl-v0.0.13 ./repl-v0.0.14
"""
import json
import os
import pty
import select
import sys
import time

GAP = 0.3


def run(binary):
    events = []
    pid, fd = pty.fork()
    if pid == 0:
        os.execv(binary, [binary])

    def pump(seconds, t0):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            r, _, _ = select.select([fd], [], [], max(0, end - time.monotonic()))
            if not r:
                return
            try:
                c = os.read(fd, 4096)
            except OSError:
                return
            events.append({"t_ms": round((time.monotonic() - t0) * 1000, 1), "out": c.decode(errors="replace")})

    start = time.monotonic()
    pump(0.5, start)  # 最初のプロンプト
    t0 = time.monotonic()
    events.clear()
    os.write(fd, b"hello")
    events.append({"t_ms": 0.0, "in": "hello"})
    pump(GAP, t0)
    events.append({"t_ms": round((time.monotonic() - t0) * 1000, 1), "in": "\r"})
    os.write(fd, b"\r")
    pump(1.2, t0)
    os.kill(pid, 9)
    os.waitpid(pid, 0)
    return events


print(json.dumps({os.path.basename(b): run(b) for b in sys.argv[1:]}, ensure_ascii=False, indent=1))
