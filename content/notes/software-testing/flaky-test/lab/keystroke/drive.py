#!/usr/bin/env python3
"""REPL を pty で起動し、プロンプトが見えた直後にコマンドを打って、REPL が受け取った行を数える。

打ち方は sqly の pty の E2E と同じく、コマンドの文字列 hello を 1 回で書き、少し置いて Enter（\\r）を別に書く。
結果は 3 つに分ける。
  intact        : hello がそのまま届いた
  chars_lost    : Enter は届いたが、行の文字が欠けた
  not_submitted : Enter が届かず、1.5 秒待っても行が出なかった
使い方: python3 drive.py ./repl-v0.0.13 回数 Enterまでの間隔ms（カンマ区切りで複数）
出力: 間隔ごとに 1 行の JSON
"""
import json
import os
import pty
import select
import sys
import time


def read_until(fd, want, timeout):
    buf, end = b"", time.monotonic() + timeout
    while time.monotonic() < end:
        r, _, _ = select.select([fd], [], [], max(0, end - time.monotonic()))
        if not r:
            break
        try:
            chunk = os.read(fd, 4096)
        except OSError:
            break
        buf += chunk
        if want in buf:
            return True, buf
    return False, buf


def trial(binary, gap_ms):
    pid, fd = pty.fork()
    if pid == 0:
        os.execv(binary, [binary])
    try:
        ok, _ = read_until(fd, b"$ ", 5)
        assert ok, "no prompt"
        t0 = time.monotonic()
        os.write(fd, b"hello")
        time.sleep(gap_ms / 1000)
        os.write(fd, b"\r")
        _, buf = read_until(fd, b"got:", 1.5)
        if b"got:" in buf and b"\n" not in buf[buf.find(b"got:"):]:
            _, rest = read_until(fd, b"\n", 0.5)
            buf += rest
        took = time.monotonic() - t0
        i = buf.find(b"got:")
        if i < 0:
            return "not_submitted", took, ""
        line = buf[i + 4:].split(b"\r")[0].split(b"\n")[0]
        return ("intact" if line == b"hello" else "chars_lost"), took, line.decode(errors="replace")
    finally:
        try:
            os.kill(pid, 9)
        except ProcessLookupError:
            pass
        os.waitpid(pid, 0)
        os.close(fd)


if __name__ == "__main__":
    binary, n = sys.argv[1], int(sys.argv[2])
    for gap in map(int, sys.argv[3].split(",")):
        res = [trial(binary, gap) for _ in range(n)]
        ok = sorted(t for g, t, _ in res if g == "intact")
        print(json.dumps({"binary": os.path.basename(binary), "trials": n, "gap_ms": gap,
                          "intact": len(ok),
                          "chars_lost": sum(g == "chars_lost" for g, _, _ in res),
                          "not_submitted": sum(g == "not_submitted" for g, _, _ in res),
                          "lines_seen": sorted({l for g, _, l in res if g == "chars_lost"}),
                          "median_s_when_intact": ok[len(ok) // 2] if ok else None},
                         ensure_ascii=False), flush=True)
