"""Graceful Shutdown のノートの図（WebP）を作る。

rolling_figure()・exit_figure()・rolling_animation() は lab/results/*.csv と *_events.txt
（lab/rolling の 3 回目）を読む。動く WebP は実測の時刻を 0.25 倍速で再生し、drain で Shutdown を呼ぶ前の 4.6〜7.3 秒は削る。
stream_figure() は lab/stream_output.txt の値と、lab/stream/main.go の設定（200 ms ごとに送る、
0.5 秒に普通のリクエスト、1 秒後に Shutdown、上限 5 秒）から描く。
order_figure()・k8s_figure() は Go の server.go と Kubernetes の Pod の終了の説明をもとにした概念図。
budget_figure() は Kubernetes の既定の猶予 30 秒に、止まる手順を割り当てた例の模式図。

実行: python3 content/notes/distributed-systems/graceful-shutdown/figures.py
"""

import csv
import re
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image  # noqa: E402

HERE = Path(__file__).resolve().parent
LAB = HERE / "lab"
INK, SUB = "#1f1f1f", "#666666"
BLUE, BLUE_PALE = "#7aa6c2", "#cfe0ea"
RED, OCHRE, GREEN = "#e15759", "#d4a24c", "#6a9f7a"


def _style():
    plt.rcParams.update({"font.family": "Noto Sans CJK JP", "font.size": 10,
                         "figure.facecolor": "#ffffff", "axes.facecolor": "#ffffff"})


def _save(fig, name):
    fig.tight_layout()
    with tempfile.TemporaryDirectory() as tmp:
        png = Path(tmp) / "fig.png"
        fig.savefig(png, dpi=200, facecolor="#ffffff")
        Image.open(png).convert("RGB").save(HERE / "images" / name, "WEBP", quality=90, method=6)
    plt.close(fig)


def _events(mode):
    ev = {}
    for line in (LAB / "results" / f"{mode}_events.txt").read_text().splitlines():
        k, v = line.rsplit("=", 1)
        ev[k] = float(v.rstrip("s"))
    return ev


def rolling_figure():
    """止め方ごとに、A に振られたリクエストを送った時刻に並べ、成功・接続拒否・切断を色で分ける。"""
    modes = [("none", "none\nシグナルを扱わない"),
             ("exit-early", "exit-early\nShutdown を呼ぶが main が先に終わる"),
             ("shutdown", "shutdown\nShutdown の完了を待つ"),
             ("drain", "drain\nヘルスチェックにだけ 503 を返し\n外されてから Shutdown")]
    _style()
    fig, ax = plt.subplots(figsize=(8.4, 3.9))
    ev0 = _events("none")
    sig, removed = ev0["SIGTERM to A"], ev0["lb removed A"]
    ax.axvspan(sig, removed, color="#f6e3e3", zorder=0)
    ax.text(removed + 0.08, 3.45, "SIGTERM の後も LB は A に送り続ける", ha="left", va="bottom",
            fontsize=8.5, color=RED)
    ax.axvline(sig, color=INK, lw=1.2, ls="--")
    ax.text(sig - 0.06, -0.95, "SIGTERM", ha="right", fontsize=8.5)
    ax.axvline(removed, color=SUB, lw=1.2, ls=":")
    ax.text(removed + 0.06, -0.95, "LB が A を外す", ha="left", fontsize=8.5, color=SUB)
    for i, (mode, label) in enumerate(modes):
        y = 3 - i
        rows = list(csv.DictReader(open(LAB / "results" / f"{mode}.csv")))
        a = [r for r in rows if r["backend"] == "A"]
        ok = [int(r["sent_ms"]) / 1000 for r in a if r["status"] == "200"]
        refused = [int(r["sent_ms"]) / 1000 for r in a if r["error"] == "refused"]
        reset = [int(r["sent_ms"]) / 1000 for r in a if r["status"] != "200" and r["error"] != "refused"]
        ax.scatter(ok, [y] * len(ok), marker="|", s=90, color=BLUE_PALE, linewidths=1.2,
                   label="成功" if i == 0 else None)
        ax.scatter(refused, [y + 0.18] * len(refused), marker="|", s=90, color=RED, linewidths=1.4,
                   label="接続を拒否された（502）" if i == 0 else None)
        ax.scatter(reset, [y - 0.18] * len(reset), marker="x", s=22, color=OCHRE, linewidths=1.4,
                   label="処理中に切られた（502）" if i == 0 else None)
        ex = _events(mode)["A exited"]
        ax.plot([ex], [y], marker="v", color=INK, ms=6, label="A のプロセスが終わる" if i == 0 else None)
        fails = len(refused) + len(reset)
        ax.text(9.25, y, f"失敗 {fails} 件", va="center", fontsize=9, color=RED if fails else GREEN)
    ax.set_yticks([3, 2, 1, 0], [m[1] for m in modes])
    ax.set_xlim(0, 9.0)
    ax.set_ylim(-1.2, 3.8)
    ax.set_xlabel("負荷をかけ始めてからの秒数（A に振られた利用者のリクエスト だけを送信時刻に置く）")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, 1.13), ncol=4, frameon=False, fontsize=8, handletextpad=0.3,
              columnspacing=1.0)
    _save(fig, "rolling_results.webp")


def _rows(mode):
    return list(csv.DictReader(open(LAB / "results" / f"{mode}.csv")))


def exit_figure():
    """exit-early と shutdown で、SIGTERM の時に A が処理していたリクエストがどう終わったか（3 回目の実測）。"""
    _style()
    fig, axes = plt.subplots(2, 1, figsize=(8.2, 4.4), sharex=True)
    for ax, mode, title in [(axes[0], "exit-early", "exit-early（Shutdown を呼ぶが main が先に終わる）"),
                            (axes[1], "shutdown", "shutdown（Shutdown が返るまで main が待つ）")]:
        ev = _events(mode)
        sig, ex = ev["SIGTERM to A"], ev["A exited"]
        rows = [r for r in _rows(mode) if r["backend"] == "A" and r["error"] != "refused"]
        # SIGTERM の時に処理中だったリクエスト（10 ms の送信間隔より近い直後に届いた 1 件を含む）
        live = [r for r in rows if int(r["sent_ms"]) / 1000 < sig + 0.01 and (int(r["sent_ms"]) + int(r["latency_ms"])) / 1000 > sig]
        live.sort(key=lambda r: int(r["sent_ms"]))
        for i, r in enumerate(live):
            a = int(r["sent_ms"]) / 1000
            b = a + int(r["latency_ms"]) / 1000
            ok = r["status"] == "200"
            ax.plot([a, b], [i, i], color=BLUE if ok else RED, lw=3, solid_capstyle="butt")
            if not ok:
                ax.plot([b], [i], marker="x", color=RED, ms=6, mew=1.8)
        ax.axvline(sig, color=INK, lw=1.2, ls="--")
        ax.axvline(ex, color=RED if mode == "exit-early" else GREEN, lw=1.6)
        n = len(live)
        if mode == "exit-early":
            ax.text(ex + 0.012, n + 0.6, "SIGTERM と同時に ListenAndServe が返り、\nmain が終わってプロセスが消える",
                    fontsize=8.5, color=RED, va="top")
            ax.text(2.86, n * 0.35, f"処理中の {n} 件が\nレスポンスを返す前に切られる", fontsize=8.5, color=RED)
        else:
            ax.text(ex - 0.012, n + 0.6, "Shutdown が返り、main が終わる", fontsize=8.5, color=GREEN, ha="right", va="top")
            ax.text(2.86, n * 0.35, f"処理中の {n} 件は\n最後まで処理される", fontsize=8.5, color=BLUE)
        ax.text(sig - 0.012, -1.6, "SIGTERM", ha="right", fontsize=8.5)
        ax.set_title(title, loc="left", fontsize=9.5)
        ax.set_yticks([])
        ax.set_ylim(-2.2, n + 1.2)
        ax.spines[["top", "right", "left"]].set_visible(False)
    axes[1].set_xlim(2.15, 3.2)
    axes[1].set_xlabel("負荷をかけ始めてからの秒数（横棒は A が処理していた 1 件のリクエスト。送った時刻からレスポンスか切断まで）")
    _save(fig, "exit_early.webp")


def _box(ax, x, y, w, h, text, fc, ec=SUB, ls="-", fs=8.5, color=INK):
    from matplotlib.patches import FancyBboxPatch
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=1.1, ls=ls))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=color)


def _arrow(ax, x0, y0, x1, y1, color=SUB, ls="-", lw=1.3):
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, ls=ls, shrinkA=0, shrinkB=0))


def order_figure():
    """Shutdown の前後で、待ち受け・アイドルな接続・処理中の接続がどうなるか（3 つの時点）。"""
    _style()
    fig, axes = plt.subplots(1, 3, figsize=(8.8, 3.3))
    stages = ["1. Shutdown の前", "2. Shutdown を呼んだ直後", "3. 処理中のリクエストが終わった後"]
    fs = 7.8
    for k, ax in enumerate(axes):
        ax.set_xlim(0, 11)
        ax.set_ylim(0, 10)
        ax.axis("off")
        ax.set_title(stages[k], fontsize=9.5, loc="left")
        _box(ax, 5.0, 0.6, 5.9, 8.4, "", "#f7f9fb")
        ax.text(7.95, 8.45, "サーバー", ha="center", fontsize=fs, color=SUB)
        lis_ok = k == 0
        _box(ax, 5.3, 6.4, 2.4, 1.3, "待ち受け", "#e3eee6" if lis_ok else "#f6e3e3",
             ec=GREEN if lis_ok else RED, fs=fs)
        ax.text(0.1, 7.05, "新しい接続", fontsize=fs, va="center")
        _arrow(ax, 3.0, 7.05, 5.25, 7.05, color=GREEN if lis_ok else RED)
        ax.text(3.9, 7.5, "受け付ける" if lis_ok else "OS が拒否", fontsize=7.2, ha="center",
                color=GREEN if lis_ok else RED)
        idle_open = k == 0
        ax.text(0.1, 4.6, "アイドルな\n接続", fontsize=fs, va="center")
        ax.plot([3.4, 5.0], [4.6, 4.6], color=BLUE if idle_open else "#bbbbbb", lw=2.2,
                ls="-" if idle_open else (0, (3, 2)))
        ax.text(7.95, 4.6, "次のリクエストを待つ" if idle_open else "閉じる", fontsize=fs, ha="center", va="center",
                color=INK if idle_open else SUB)
        if not idle_open:
            ax.plot([4.2], [4.6], marker="x", color=SUB, ms=7, mew=1.8)
        ax.text(0.1, 2.2, "処理中の\n接続", fontsize=fs, va="center")
        if k < 2:
            ax.plot([3.4, 5.0], [2.2, 2.2], color=OCHRE, lw=2.6)
            ax.text(7.95, 2.2, "リクエストを処理中" if k == 0 else "最後まで処理し、\nレスポンスに\nConnection: close",
                    fontsize=fs, ha="center", va="center")
        else:
            ax.plot([3.4, 5.0], [2.2, 2.2], color="#bbbbbb", lw=2.2, ls=(0, (3, 2)))
            ax.plot([4.2], [2.2], marker="x", color=SUB, ms=7, mew=1.8)
            ax.text(7.95, 2.2, "レスポンスを返して\nアイドルになり、\n閉じる", fontsize=fs, ha="center", va="center", color=SUB)
    axes[2].text(7.95, -0.3, "全て閉じたので Shutdown が返る", fontsize=8.2, ha="center", color=GREEN)
    _save(fig, "shutdown_order.webp")


def k8s_figure():
    """Pod の削除が決まった後の 2 つの経路と、自分でヘルスチェックをするロードバランサー。"""
    _style()
    fig, ax = plt.subplots(figsize=(7.6, 3.4))
    ax.set_xlim(0, 30.5)
    ax.set_ylim(0, 12)
    ax.axis("off")
    _box(ax, 0.2, 4.6, 4.2, 2.4, "Pod の削除が\n決まる", "#f2f2f2")
    # 上の経路: 止める処理
    ax.text(5.6, 11.2, "止める処理（kubelet）", fontsize=9, color=INK)
    _box(ax, 5.6, 8.4, 5.4, 2.2, "preStop を実行\n（sleep など）", "#cfe0ea")
    _box(ax, 12.6, 8.4, 4.4, 2.2, "SIGTERM を送る", "#cfe0ea")
    _box(ax, 18.6, 8.2, 6.6, 2.6, "アプリが待ち受けを\n閉じ、新しい接続を\n拒否する", "#f6e3e3", ec=RED)
    _arrow(ax, 4.4, 6.6, 5.6, 9.5)
    _arrow(ax, 11.0, 9.5, 12.6, 9.5)
    _arrow(ax, 17.0, 9.5, 18.6, 9.5)
    # 下の経路: 振り分け先の更新
    ax.text(5.6, 3.4, "振り分け先の更新（コントロールプレーン）", fontsize=9, color=INK)
    _box(ax, 5.6, 0.6, 5.4, 2.2, "EndpointSlice で\nPod を終了中にする", "#e3eee6")
    _box(ax, 12.6, 0.4, 8.6, 2.8, "kube-proxy と Ingress の\nコントローラーが、それぞれの\n間隔で振り分けを変える", "#e3eee6")
    _arrow(ax, 4.4, 5.0, 5.6, 1.7)
    _arrow(ax, 11.0, 1.7, 12.6, 1.7)
    ax.text(4.9, 5.8, "同時に始まり、どちらが先に\n終わるかは決まっていない", fontsize=8.5, color=RED, va="center")
    # リクエストの流れ
    _arrow(ax, 19.6, 2.8, 20.6, 8.4, color=SUB)
    ax.text(20.4, 5.4, "リクエスト", fontsize=8, color=SUB, ha="left")
    ax.text(12.8, 6.2, "除外前に待ち受けを閉じると\n新しい接続は拒否される", fontsize=8.5, color=RED, va="center", ha="left")
    # 自分でヘルスチェックをするロードバランサー
    _box(ax, 22.6, 0.6, 7.6, 3.0, "クラウドのロードバランサー\n（EndpointSlice を見ず、\n自分で /healthz を呼ぶ場合）", "#ffffff",
         ec=SUB, ls="--", fs=8)
    _arrow(ax, 26.4, 3.6, 24.0, 8.4, color=SUB, ls="--")
    ax.text(27.0, 5.0, "リクエストと /healthz", fontsize=8, color=SUB)
    _save(fig, "k8s_paths.webp")


def stream_figure():
    """終わらないストリームと普通のリクエストを処理中に Shutdown を呼んだ時、3 つの形で何がいつ終わるか。"""
    out = (LAB / "stream_output.txt").read_text()

    def parse(mode):
        line = re.search(rf"^{re.escape(mode)}\s+(.*)$", out, re.M).group(1)
        took = re.match(r"(\d+(?:\.\d+)?)(ms|s)", line)
        took = float(took.group(1)) / (1000 if took.group(2) == "ms" else 1)
        st = re.search(r"(cut|closed) at ([\d.]+)s", line)
        wk = re.search(r'(\d{3}) "(\w+)" at ([\d.]+)s', line)
        last = re.search(r'last="data: (\d+)"', line)
        return took, st.group(1), float(st.group(2)), int(wk.group(1)), float(wk.group(3)), last

    _style()
    fig, axes = plt.subplots(3, 1, figsize=(8.6, 5.0), sharex=True)
    call, work_at = 1.0, 0.5
    modes = [("plain", "何もしない"), ("cancel", "BaseContext を取り消す"), ("stream-only", "ストリームにだけ伝える")]
    for ax, (mode, name) in zip(axes, modes):
        took, how, st_end, code, wk_end, last = parse(mode)
        y_sh, y_st, y_wk = 2, 1, 0
        ax.set_title(name, loc="left", fontsize=9.5)
        ax.barh(y_sh, took, left=call, height=0.36, color=OCHRE)
        ax.text(call + took + 0.08, y_sh, f"Shutdown が返る（{took * 1000:.0f} ms）" if took < 1
                else f"上限の {took:.0f} 秒で期限切れ", va="center", fontsize=8.2)
        n = int(last.group(1)) + 1 if last else int(call * 5)
        ticks = [(i + 1) / 5 for i in range(n)]
        ax.scatter(ticks, [y_st] * n, marker="|", s=55, color=BLUE, linewidths=1.1)
        if how == "cut":
            ax.plot([st_end], [y_st], marker="x", color=RED, ms=7, mew=2)
            ax.text(st_end + 0.08, y_st, "その後の srv.Close() で切断（unexpected EOF）", va="center", fontsize=8.2, color=RED)
        else:
            ax.plot([st_end], [y_st], marker="o", color=GREEN, ms=6)
            ax.text(st_end + 0.08, y_st, "event: bye を送って正常に閉じる", va="center", fontsize=8.2, color=GREEN)
        ok = code == 200
        ax.barh(y_wk, wk_end - work_at, left=work_at, height=0.36, color=BLUE_PALE if ok else "#f6e3e3",
                edgecolor=BLUE if ok else RED)
        ax.text(wk_end + 0.08, y_wk, "最後まで処理して 200" if ok else "context が取り消され途中で 500",
                va="center", fontsize=8.2, color=INK if ok else RED)
        ax.axvline(call, color=INK, lw=1.1, ls="--")
        ax.set_yticks([y_sh, y_st, y_wk], ["Shutdown", "ストリーム", "普通のリクエスト"], fontsize=8.2)
        ax.set_ylim(-0.6, 2.6)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
    axes[0].text(call + 0.05, 2.75, "Shutdown を呼ぶ", fontsize=8.5)
    axes[-1].set_xlim(0, 9.4)
    axes[-1].set_xlabel("ストリームを開いてからの秒数（縦の線はストリームで届いた 1 件のデータ。普通のリクエストは 0.5 秒に送り 1 秒かかる）")
    _save(fig, "stream_shutdown.webp")


def budget_figure():
    """Kubernetes の既定の猶予 30 秒に、止まる手順を割り当てた例と、preStop が終わらない場合。"""
    _style()
    fig, ax = plt.subplots(figsize=(8.4, 2.9))
    y1, y2 = 1.0, 0.0
    parts = [(0, 5, "preStop で\n待つ", BLUE_PALE),
             (5, 20, "SIGTERM の後、処理中のリクエストを待つ\n（Shutdown の上限 15 秒）", "#e3eee6"),
             (20, 23, "DB など\nを閉じる", "#f8eed8")]
    for a, b, label, color in parts:
        ax.barh(y1, b - a, left=a, height=0.5, color=color, edgecolor=SUB)
        ax.text((a + b) / 2, y1, label, ha="center", va="center", fontsize=8.2)
    ax.barh(y1, 7, left=23, height=0.5, color="#ffffff", edgecolor="#bbbbbb", ls="--")
    ax.text(26.5, y1, "使わずに\n残る余裕", ha="center", va="center", fontsize=8.2, color=SUB)
    ax.plot([23], [y1 + 0.33], marker="v", color=GREEN, ms=7)
    ax.text(23, y1 + 0.42, "終了の見込み", ha="center", va="bottom", fontsize=8.2, color=GREEN)
    ax.plot([5], [y1 + 0.33], marker="v", color=INK, ms=6)
    ax.text(5, y1 + 0.42, "SIGTERM", ha="center", va="bottom", fontsize=8.2)
    # preStop が終わらない例
    ax.barh(y2, 30, left=0, height=0.5, color="#f6e3e3", edgecolor=RED)
    ax.text(15, y2, "preStop が終わらない", ha="center", va="center", fontsize=8.2, color=RED)
    ax.barh(y2, 2, left=30, height=0.5, color="#fbeeee", edgecolor=RED, ls="--")
    ax.text(30.4, y2 - 0.42, "1 回だけ 2 秒延ばす", ha="left", va="top", fontsize=8, color=RED)
    ax.plot([32], [y2], marker="x", color=RED, ms=8, mew=2)
    ax.text(32.5, y2, "SIGKILL", va="center", fontsize=8.2, color=RED)
    ax.axvline(30, color=RED, lw=1.3)
    ax.text(30.2, y1 + 0.42, "30 秒: まだ動いていれば SIGKILL", ha="left", va="bottom", fontsize=8.2, color=RED)
    ax.set_yticks([y1, y2], ["割り当ての例", "preStop が\n終わらない例"], fontsize=8.5)
    ax.set_xlim(0, 40)
    ax.set_ylim(-0.95, 1.75)
    ax.set_xlabel("Pod の削除が決まってからの秒数")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.tick_params(axis="y", length=0)
    _save(fig, "budget.webp")


def rolling_animation():
    """shutdown と drain で、SIGTERM からロードバランサーが A を外すまでに何が起きるか（3 回目の実測を 0.5 倍速）。"""
    from PIL import ImageDraw, ImageFont
    S = 2
    W, H = 960, 470
    jp = lambda size: ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", size * S, index=0)
    f_big, f_mid, f_small = jp(17), jp(15), jp(13.5)
    hexc = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    ink, sub, red, green, blue, ochre = map(hexc, (INK, SUB, RED, GREEN, BLUE, OCHRE))
    pale_red, pale_green, pale_blue, grey = hexc("#f6e3e3"), hexc("#e3eee6"), hexc("#eaf1f5"), hexc("#bbbbbb")
    t0, t1, step, travel = 2.2, 7.8, 0.1, 0.3
    # drain で Shutdown を呼ぶ前の 4.6〜7.3 秒は削る（早送りはしない）
    times = [round(2.2 + 0.1 * i, 2) for i in range(25)] + [round(7.3 + 0.1 * i, 2) for i in range(6)]
    lanes = []
    for mode, name in [("shutdown", "shutdown（SIGTERM ですぐ Shutdown）"),
                       ("drain", "drain（ヘルスチェックにだけ 503 を返し、外されてから Shutdown）")]:
        rows = [(int(r["sent_ms"]) / 1000, int(r["latency_ms"]) / 1000, r["backend"], r["status"], r["error"])
                for r in _rows(mode)]
        lanes.append((mode, name, rows, _events(mode)))
    sig, removed = lanes[0][3]["SIGTERM to A"], lanes[0][3]["lb removed A"]
    checks = [3.02, 4.02]
    frames, durs = [], []

    def R(d, box, **kw):
        d.rounded_rectangle([v * S for v in box], radius=6 * S, **kw)

    def T(d, xy, s, font, fill=ink, anchor="la"):
        d.text((xy[0] * S, xy[1] * S), s, font=font, fill=fill, anchor=anchor)

    for t in times:
        im = Image.new("RGB", (W * S, H * S), "white")
        d = ImageDraw.Draw(im)
        T(d, (20, 14), f"経過 {t:.2f} 秒", f_big)
        T(d, (150, 17), "（実測した時刻を 0.25 倍速で再生）", f_small, sub)
        # 時間の帯
        bx0, bx1, by = 450, 880, 26
        X = lambda v: bx0 + (bx1 - bx0) * (v - t0) / (t1 - t0)
        d.line([(bx0 * S, by * S), (bx1 * S, by * S)], fill=grey, width=4 * S)
        d.line([(bx0 * S, by * S), (X(t) * S, by * S)], fill=ink, width=4 * S)
        for v, lab, col in [(sig, "SIGTERM", ink), (removed, "LB が A を外す", sub), (7.52, "drain の Shutdown", green)]:
            d.line([(X(v) * S, (by - 7) * S), (X(v) * S, (by + 7) * S)], fill=col, width=2 * S)
            T(d, (X(v), by + 10), lab, f_small, col, anchor="ma")
        for li, (mode, name, rows, ev) in enumerate(lanes):
            top = 70 + li * 200
            T(d, (20, top), name, f_mid)
            lbx, ax0, ay, byy = (40, top + 50, 200, top + 160), 560, top + 62, top + 140
            exited = t >= ev["A exited"]
            closed = (mode == "shutdown" and t >= sig) or (mode == "drain" and t >= 7.52)
            out = t >= removed
            # ロードバランサー
            R(d, lbx, fill=pale_blue, outline=sub, width=S)
            T(d, (120, top + 72), "ロードバランサー", f_mid, anchor="ma")
            T(d, (120, top + 108), "A を外した" if out else "A と B に交互に振る", f_small, red if out else ink, anchor="ma")
            # A と B
            a_fill = grey if exited else (pale_red if closed else pale_green)
            R(d, (ax0, ay - 22, ax0 + 340, ay + 22), fill=a_fill, outline=sub, width=S)
            inflight = sum(1 for s_, l_, b_, st, e in rows if b_ == "A" and s_ <= t < s_ + l_ and st == "200")
            if exited:
                a_text = "A: プロセスが終わった"
            elif closed:
                a_text = f"A: 待ち受けを閉じた（処理中 {inflight} 件）"
            elif mode == "drain" and t >= sig:
                a_text = f"A: ヘルスチェックに 503（処理中 {inflight} 件）"
            else:
                a_text = f"A: 処理中 {inflight} 件"
            T(d, (ax0 + 12, ay), a_text, f_small, anchor="lm")
            R(d, (ax0, byy - 22, ax0 + 340, byy + 22), fill=pale_green, outline=sub, width=S)
            inb = sum(1 for s_, l_, b_, st, e in rows if b_ == "B" and s_ <= t < s_ + l_)
            T(d, (ax0 + 12, byy), f"B: 処理中 {inb} 件", f_small, anchor="lm")
            # ヘルスチェックの表示
            for c in checks:
                if c <= t < c + 0.45 and t >= sig:
                    msg = "ヘルスチェック: 接続を拒否" if mode == "shutdown" else "ヘルスチェック: 503"
                    T(d, (380, ay - 30), msg + ("（1 回目、時刻は推定）" if c == checks[0] else "（2 回目、外す）"), f_small, red, anchor="ma")
            # リクエストの点
            x0, x1 = lbx[2], ax0
            for s_, l_, b_, st, e in rows:
                if not (s_ <= t < s_ + travel):
                    continue
                y = ay if b_ == "A" else byy
                frac = (t - s_) / travel
                if e == "refused":
                    xx = x0 + (x1 - x0) * min(frac * 1.6, 1.0)
                    d.line([((xx - 5) * S, (y - 5) * S), ((xx + 5) * S, (y + 5) * S)], fill=red, width=3 * S)
                    d.line([((xx - 5) * S, (y + 5) * S), ((xx + 5) * S, (y - 5) * S)], fill=red, width=3 * S)
                else:
                    xx = x0 + (x1 - x0) * frac
                    d.ellipse([(xx - 4) * S, (y - 4) * S, (xx + 4) * S, (y + 4) * S], fill=blue)
            fails = sum(1 for s_, l_, b_, st, e in rows if st != "200" and s_ <= t)
            T(d, (920, top + 2), f"失敗 {fails} 件", f_mid, red if fails else green, anchor="ra")
        # 凡例
        T(d, (20, H - 22), "● 送ったリクエスト　× 接続を拒否されたリクエスト（502）", f_small, sub)
        if t >= 7.3:
            T(d, (940, H - 22), "drain で Shutdown を呼ぶ前の 4.6〜7.3 秒は省略", f_small, ochre, anchor="ra")
        frames.append(im.resize((W, H), Image.LANCZOS))
        durs.append(400)
    durs[-1] = 3000
    frames[0].save(HERE / "images" / "rolling_animation.webp", "WEBP", save_all=True, append_images=frames[1:],
                   duration=durs, loop=0, quality=70, method=6, minimize_size=True)


if __name__ == "__main__":
    (HERE / "images").mkdir(exist_ok=True)
    rolling_figure()
    exit_figure()
    order_figure()
    k8s_figure()
    rolling_animation()
    stream_figure()
    budget_figure()
