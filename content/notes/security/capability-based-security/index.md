---
title: "Capability-based Security - 誰が頼んだかではなく何を持っているかで権限を決める"
date: 2026-11-10
draft: false
series: ["技術ノート", "Security"]
tags: ["security", "authorization", "access-control"]
weight: 12
wrapTables: true
topics: ["Authorization"]
---

1970 年代後半、Tymshare のタイムシェアリングシステムで、コンパイラが課金情報のファイルを上書きしました。コンパイラは利用統計を書くために、SYSX ディレクトリに書ける権限を持っていました。

同じディレクトリには課金ファイル `SYSX/BILL`（原文の表記は `(SYSX)BILL`）もありました。ある利用者がデバッグ出力の書き込み先に `SYSX/BILL` を指定すると、利用者自身は BILL に書けないのに、OS はコンパイラの権限で書き込みを許し、課金情報が消えました。

Norm Hardy 氏が 1988 年に [The Confused Deputy](http://cap-lore.com/CapTheory/ConfusedDeputy.html) として発表した話です（本人は細部を変えた「ほぼ実話」としています）。依頼者の指定で自分の権限を使ってしまうこの種の問題は、Confused Deputy（混乱した代理人）と呼ばれます。

Capability-based Security（ケイパビリティベースのセキュリティ）は、対象を指す参照と、その対象への権限を 1 つにまとめた capability を持っている時だけ操作を許す設計です。OS やサーバーは「誰が頼んだか」ではなく、「どの capability を提示したか」で判断します。上記の事故に当てはめると、コンパイラは利用者が自分で開いて渡したファイルにだけデバッグ出力を書きます。

以下は、主体（操作する側）が対象（操作される側）に持つ権限を 1 つの表にしたアクセス行列で、ACL（Access Control List）と capability の一覧（C-list）がそれぞれどこを切り出したものかを示した図です。

{{< figure src="images/capability-based-security_concept.svg" alt="行に利用者 alice とコンパイラ、列に debug.txt・利用統計を記録する STAT・BILL を並べたアクセス行列。BILL の列を黄土色の帯で囲んで ACL、コンパイラの行を青い帯で囲んで C-list と示し、2 つの帯はコンパイラが BILL に書き込める 1 つのセルで重なる" caption="アクセス行列の列が ACL、行が capability の一覧" align="center" >}}

ACL は列を対象に付け、行は capability の一覧として主体に持たせます。

次は、課金ファイルの事故を 2 つの設計で比べた図です。左の ACL 型は、ファイルごとに「誰が何をして良いか」の表を持ち、`open()` を呼んだ主体（ここではコンパイラ）の名前で表を引きます。右の capability 型では、利用者が自分で debug.txt を開き、そのファイルを指す番号（fd）をコンパイラに渡します。

{{< figure align="center" src="images/acl_vs_capability.svg" link="images/acl_vs_capability.svg" width="460" alt="左は ACL 型。利用者がファイル名 SYSX/BILL をコンパイラに渡し、コンパイラが open すると、OS は主体であるコンパイラの名前で BILL の ACL を引き、書き込みを許して課金情報が消える。右は capability 型。利用者が自分で debug.txt を開いて fd を渡し、コンパイラは write(fd) で debug.txt にだけ書く。利用者は BILL を開けず、コンパイラに BILL の fd を渡せない" caption="課金ファイルの事故を ACL 型と capability 型で比べた図" >}}

なお、Linux の [capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html)（`CAP_NET_ADMIN` など）は root の特権を細かく分けた仕組みで、本記事の capability とは別物です。

<br>

本記事では、ファイルディスクリプタを使った実験と一緒に、次の疑問を扱います。

- ACL や RBAC と比べて、権限をどこに置き、何で判断するのか。
- コンパイラはなぜ課金ファイルを上書きできたのか。
- 渡した権限は、複製・委譲・漏洩・取り消しでどう振る舞うのか。
- ファイルディスクリプタ、WASI、署名付き URL は、どこまで capability として働くのか。

CPU が capability を扱うハードウェア（[CHERI](https://www.cl.cam.ac.uk/research/security/ctsrd/cheri/) など）は、本記事では説明しません。

---

### アクセス行列の行と列

ACL と capability の違いは、[Lampson 氏の Protection](https://www.bwlampson.site/08-Protection/WebPage.html)（1971 年）で整理されたアクセス行列で比べると掴みやすくなります。行に主体、列にオブジェクト（操作される側）を並べ、交わるセルに許す操作を書きます。課金ファイルの例では、以下の通りです。

| 主体 \ オブジェクト | alice/debug.txt | SYSX/STAT | SYSX/BILL |
| --- | --- | --- | --- |
| 利用者 alice | 読み書き | なし | なし |
| コンパイラ | なし | 書き込み | 書き込み |

列を切り出してオブジェクトに付けると ACL になり、OS は要求した主体を確認してからこの表を引きます。行を切り出して主体に持たせると capability の一覧（C-list）になります。1966 年の [Dennis 氏と Van Horn 氏の論文](https://doi.org/10.1145/365230.365252)では、計算が使って良い対象と操作の一覧が C-list として表されました。

Miller 氏らは [Capability Myths Demolished](https://papers.agoric.com/papers/capability-myths-demolished/full-text/)（2003 年）で、行と列のどちらを切り出すかの違いだけで 2 つを等価とみなす考えを「Equivalence Myth」と呼んで否定しています。ACL 型では、対象を名前で指定し、使って良いかは OS が `open()` を呼んだ主体の権限で判断します。

capability 型（論文の言う object-capability）では、1 つの参照が対象の指定と権限を兼ねるので、権限を持たずに対象だけを指せません。論文では、使う権限を要求の中で選ぶ性質が Confused Deputy を避けるのに役立つとされています。

[RBAC](https://csrc.nist.gov/projects/role-based-access-control)（Role-Based Access Control）は、主体と権限の間に役割（role）を挟みます。権限の管理は楽になりますが、判断の入口は「この主体はどの役割を持つか」で、誰が頼んだかで判断する点は ACL と変わりません。

capability が権限として成り立つには、持ち主が勝手に作れないことが前提です。Unix のファイルディスクリプタ（fd）はカーネルの表を指す番号で、数字を書き換えても自分の表にない対象には届きません。

ただし、Capability Myths Demolished は fd を「nearly, but not quite」（ほぼ同じだが完全ではない）object capability と評価しています。fd を運ぶ Unix ドメインソケット自体は、ファイルのパーミッション（ACL）で守られているからです（後の実験でもソケットを `0o666` にしています）。

---

### Confused Deputy と ambient authority

代理人（deputy）は、他者に頼まれた仕事を自分の権限でこなすプログラムで、コンパイラもその 1 つです。事故の流れは、以下の通りです。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant U as 利用者
    participant F as コンパイラ
    participant O as OS
    U->>F: コンパイルを依頼<br/>デバッグ出力は SYSX/BILL
    F->>O: SYSX/BILL を書き込み用に開く
    O->>O: 主体はコンパイラ<br/>SYSX に書ける
    O-->>F: 許可
    F->>O: デバッグ出力を書く
    Note over U,O: 利用者は BILL に書けないのに<br/>課金情報が消える
```

上記の図で、利用者もコンパイラも規則を破っていません。Hardy 氏は、コンパイラが 2 つの出どころの権限を持ち、どちらを使うかを表す手段がなかったことを原因に挙げています。統計は自分の権限で、デバッグ出力は利用者の権限で書くつもりでも、OS への要求は「このファイルを開く」の 1 種類しかありません。

<br>

使い手が選ばずに行使される権限は、ambient authority と呼ばれます。Capability Myths Demolished はこう定義し、Unix のファイルパーミッションを例に挙げています。`open()` の呼び出し元は資格情報を選んで渡さないからです。

Tymshare では、使う権限を切り替えるシステムコールを足しましたが、一部のアプリケーションでは出どころが 2 つでは足りませんでした。capability 型の解決では、コンパイラは統計ファイルへの capability を最初から持ち、デバッグ出力は利用者が渡した capability に書きます。

Web にも似た構図があります。[CSRF](https://owasp.org/www-community/attacks/csrf)（Cross-Site Request Forgery）では、`SameSite` 属性とブラウザの設定によっては、ブラウザが別サイトから起動されたリクエストにも Cookie を付けて送ります。ブラウザが代理人として利用者の権限を使い、サーバーは Cookie の持ち主の操作として処理します。

[SSRF](https://owasp.org/www-community/attacks/Server_Side_Request_Forgery)（Server-Side Request Forgery）では、サーバーが代理人です。利用者の指定した URL を取得し、サーバーだけが届く内部のネットワークにリクエストを出します。どちらも対策は Cookie の属性や接続先の制限など個別に用意されており、capability だけで解決するわけではありません。

---

### ファイルディスクリプタを渡す実験

Unix の fd は、身近な capability の例です。`open()` は、パスと呼び出し元の資格情報（UID・GID など）から許可を判断し、開いたファイルを指す fd を返します。その後の `write()` で書けるかは、fd を開いた時のモードで判断され、パス名は使われません（[open(2)](https://man7.org/linux/man-pages/man2/open.2.html)）。

fd は、Unix ドメインソケットの `SCM_RIGHTS` で別のプロセスに渡せます。受け取ったプロセスには、`dup()` した時のように、送り手と同じ開いたファイルを指す fd が増えます（[unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html)）。Python では 3.9 で追加された [socket.send_fds と socket.recv_fds](https://docs.python.org/3/library/socket.html#socket.send_fds) で扱えます。

実験では、UID 2001 をコンパイラ、UID 2002 を利用者 alice にして事故を再現しました。`SYSX/` はコンパイラだけ、`alice/` は alice だけが読み書きできます。以下は、[run.py](lab/run.py) のコンパイラ側で、名前を受け取るか fd を受け取るかを分ける部分です。

```python
    if mode == "path":
        name = conn.recv(1024).decode()
        out = os.open(name, WRITE, 0o644)  # opened with the compiler's authority
    else:
        _, fds, _, _ = socket.recv_fds(conn, 1024, 1)
        if not fds:
            return
        out = fds[0]  # only what the caller handed over
```

名前を受け取った時はコンパイラ自身の権限で `open()` し、fd を受け取った時は渡されたものをそのまま使います。

<br>

<details>
<summary>run.py の全体（2 つの UID でコンパイラと alice を動かし、4 つのケースを順に実行する）</summary>

```python
"""Confused deputy: passing a path name vs. passing an open file descriptor.

Run as root inside a throwaway container. Two unprivileged UIDs play the
compiler (owner of SYSX) and the user (alice).
"""

import os
import socket
import subprocess
import sys
import tempfile

COMPILER, ALICE = 2001, 2002
WRITE = os.O_WRONLY | os.O_CREAT | os.O_TRUNC


def compiler(mode, sock_path, sysx):
    # The compiler's own authority: it may write files in its home directory.
    stat = os.open(os.path.join(sysx, "STAT"), os.O_WRONLY | os.O_APPEND)
    server = socket.socket(socket.AF_UNIX)
    server.bind(sock_path)
    os.chmod(sock_path, 0o666)
    server.listen()
    print("ready", flush=True)
    conn, _ = server.accept()
    if mode == "path":
        name = conn.recv(1024).decode()
        out = os.open(name, WRITE, 0o644)  # opened with the compiler's authority
    else:
        _, fds, _, _ = socket.recv_fds(conn, 1024, 1)
        if not fds:
            return
        out = fds[0]  # only what the caller handed over
    try:
        os.write(out, b"debug: compiled main.f\n")
        result = "wrote debug output"
    except OSError as e:
        result = f"{type(e).__name__}: {e.strerror}"
    os.write(stat, b"FORT used\n")
    conn.sendall(result.encode())


def user(mode, sock_path, target, flags):
    conn = socket.socket(socket.AF_UNIX)
    conn.connect(sock_path)
    if mode == "path":
        conn.sendall(target.encode())
    else:
        try:
            fd = os.open(target, int(flags), 0o644)  # opened with alice's authority
        except PermissionError as e:
            print(f"  alice: cannot open {os.path.basename(target)}: {e.strerror}")
            return
        socket.send_fds(conn, [b"compile main.f"], [fd])
        os.close(fd)
    print("  compiler:", conn.recv(1024).decode())
    if mode == "fd":
        with open(target) as f:
            print(f"  alice reads {os.path.basename(target)}:", f.read().strip() or "(empty)")


def run_as(uid, *args, **kwargs):
    return subprocess.Popen(
        [sys.executable, __file__, *map(str, args)],
        user=uid, group=uid, extra_groups=[], text=True, **kwargs,
    )


def main():
    sys.stdout.reconfigure(line_buffering=True)
    with tempfile.TemporaryDirectory() as lab:
        os.chmod(lab, 0o755)
        sysx, home = os.path.join(lab, "SYSX"), os.path.join(lab, "alice")
        run_dir = os.path.join(lab, "run")
        for directory, uid, perm in ((sysx, COMPILER, 0o700), (home, ALICE, 0o700), (run_dir, COMPILER, 0o755)):
            os.mkdir(directory)
            os.chmod(directory, perm)
            os.chown(directory, uid, uid)
        bill = os.path.join(sysx, "BILL")
        notes = os.path.join(home, "notes.txt")
        for path, uid in ((os.path.join(sysx, "STAT"), COMPILER), (notes, ALICE)):
            open(path, "w").close()
            os.chown(path, uid, uid)
        cases = [
            ("1. path name SYSX/BILL", "path", bill, 0),
            ("2. fd of alice/debug.txt", "fd", os.path.join(home, "debug.txt"), WRITE),
            ("3. fd of SYSX/BILL", "fd", bill, WRITE),
            ("4. read-only fd of alice/notes.txt", "fd", notes, os.O_RDONLY),
        ]
        for label, mode, target, flags in cases:
            with open(bill, "w") as f:
                f.write("alice 3h 1200yen\n")
            os.chown(bill, COMPILER, COMPILER)
            sock_path = os.path.join(run_dir, "fort.sock")
            print(label)
            server = run_as(COMPILER, "compiler", mode, sock_path, sysx, stdout=subprocess.PIPE)
            assert server.stdout.readline() == "ready\n"
            run_as(ALICE, "user", mode, sock_path, target, flags).wait()
            server.wait()
            os.unlink(sock_path)
            with open(bill) as f:
                print("  BILL:", f.read().strip())
        with open(os.path.join(sysx, "STAT")) as f:
            print("STAT:", len(f.readlines()), "lines written with the compiler's own authority")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        main()
    elif sys.argv[1] == "compiler":
        compiler(*sys.argv[2:])
    else:
        user(*sys.argv[2:])
```

</details>

<br>

UID を切り替えるために root で起動するので、使い捨てのコンテナで動かします。`lab/` で次のように実行します。

```bash
docker run --rm --network none -v "$PWD":/lab:ro python:3.13-slim python3 /lab/run.py
```

Python 3.13.18 での結果をケースごとにまとめると、以下の通りです。

| ケース | 何を渡したか | 結果 |
| --- | --- | --- |
| 1 | 名前 `SYSX/BILL` | コンパイラの権限で開かれ、課金情報が上書きされた |
| 2 | alice が書き込み用に開いた `debug.txt` の fd | `debug.txt` にだけ書かれ、BILL は無傷 |
| 3 | alice が `SYSX/BILL` を開こうとした | alice の権限で開けず、渡すものが作れない |
| 4 | alice が読み取り専用で開いた fd | コンパイラの `write()` が `EBADF`（Bad file descriptor）で失敗 |

<br>

<details>
<summary>run.py の出力</summary>

```text
$ docker run --rm --network none -v "$PWD":/lab:ro python:3.13-slim python3 /lab/run.py
1. path name SYSX/BILL
  compiler: wrote debug output
  BILL: debug: compiled main.f
2. fd of alice/debug.txt
  compiler: wrote debug output
  alice reads debug.txt: debug: compiled main.f
  BILL: alice 3h 1200yen
3. fd of SYSX/BILL
  alice: cannot open BILL: Permission denied
  BILL: alice 3h 1200yen
4. read-only fd of alice/notes.txt
  compiler: OSError: Bad file descriptor
  alice reads notes.txt: (empty)
  BILL: alice 3h 1200yen
STAT: 3 lines written with the compiler's own authority
```

</details>

<br>

出力は [output.txt](lab/output.txt) にもあります。

ケース 1 では、alice 自身は BILL を開けないのに、コンパイラを通すと書けました。fd を渡す設計では、alice が `open()` した時点で、OS が alice の権限を確かめます。ケース 4 のように、fd は「読み取りだけ」という範囲も運びます。`STAT` には、コンパイラが fd を受け取れずに終了したケース 3 以外の 3 回分が記録されています。

ただし、コンパイラのプロセスは UID 2001 のままなので、コードが `open("SYSX/BILL")` を呼べば今も書けます。消えたのは、利用者の指定が名前としてコンパイラの権限に届く経路だけです。名前で開く権限まで取り上げるには、Capsicum のような OS の仕組みが必要です。

---

### 複製・委譲・漏洩・取り消し

capability は、持っている者が使える権限です。実験の alice が fd を渡したように、渡すことがそのまま委譲になり、管理者の承認を挟みません。受け取ったコンパイラも、同じ方法で fd を別のプロセスに渡せます。

ネットワーク越しの capability は、多くの場合に推測できない文字列です。[Amazon S3 の署名付き URL](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html) は、受け取った人が特定のオブジェクトをダウンロード（またはアップロード）でき、有効な間は何度でも使えます。[RFC 6750](https://www.rfc-editor.org/rfc/rfc6750) の Bearer Token として運ぶ OAuth の Access Token も、持っている者なら誰でも使えます（漏洩の例は [Authentication](/notes/security/authentication/) のノートで説明しています）。

その代わりに、ログやスクリーンショットから漏れた文字列は、拾った人がそのまま使えます。そのため、capability は漏れた時に拾った人ができる操作を最初から絞って作ります。署名付き URL なら、1 つのオブジェクト、1 つの HTTP メソッド、短い有効期限に限って発行します。

<br>

取り消しは、ACL より工夫が必要です。ACL なら主体の項目を消せば、以後のアクセス判定でその主体を拒否できますが、capability は持ち主の手元にあり、発行した側が取り上げることはできません。

Capability Myths Demolished は、間に転送役を挟めばアクセスを取り消せることを示しています。1974 年の Redell 氏の方式で、Miller 氏の[博士論文](http://www.erights.org/talks/thesis/)では caretaker（世話役）パターンと呼ばれています。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b"}}}%%
flowchart LR
    B["Bob<br/>F だけを持つ"] --> F["転送役 F"]
    T["Ted<br/>Bob から F をもらう"] --> F
    F -->|呼び出しを転送| R["取り消し役 R"]
    R -->|取り消すまで転送| C["Carol<br/>対象"]
    A["Alice<br/>R を手元に残す"] -.->|転送を止める| R
```

Alice は Carol ではなく転送役 F を Bob に渡し、取り消し役 R を手元に残します。Bob が Ted に渡せるのも F だけなので、Alice が R で転送を止めると、Bob と Ted の両方が Carol を操作できなくなります。

S3 の署名付き URL は、生成に使った認証情報を無効にするか、その主体やバケットのポリシーで拒否すれば、期限前でも使えなくなります。しかし、どれも URL より広い単位の操作で、URL を 1 本だけ止める API はありません。取り消し役 R のように、1 つの転送役を通る委譲だけを選んで止める形ではありません。

Linux の fd にも、渡した後に送り手が取り上げる汎用の仕組みがありません。fd で取り消しまで設計するなら、間に中継するプロセスを置き、そのプロセスが中継を止める形になります。

---

### 適用例と ambient authority が残る所

各仕組みで capability として働くものと、その外で決まるものは、以下の通りです。

| 仕組み | capability として働くもの | capability の外で決まるもの |
| --- | --- | --- |
| Unix の fd | 開いた後の fd。書き込みは開いた時のモードで判断される | パス名での `open()` や `connect()` は UID などで判断される（ambient authority） |
| [Capsicum](https://www.usenix.org/conference/usenixsecurity10/capsicum-practical-capabilities-unix)（FreeBSD） | fd と、その fd に許す操作の範囲 | `cap_enter()` を呼ぶまでの処理。その間に開いた fd は、権限を絞らないと広いまま残る |
| [WASI](https://github.com/WebAssembly/WASI) のファイルシステム | ホストが事前に開いて渡したディレクトリ（preopened directory） | どのディレクトリを渡すかは、ホストの設定で決まる |
| 署名付き URL | URL（対象・操作・期限が署名で固定される） | リクエストは、URL を生成した IAM 主体の資格情報と権限で処理される |
| OAuth の Access Token | Token と、その scope | Token に何を許すかは、発行時の同意と認可サーバーの判断で決まる |

[capsicum(4)](https://man.freebsd.org/cgi/man.cgi?query=capsicum&sektion=4) によると、Capsicum は fd を capability にし、`cap_enter()` で capability mode に入ったプロセスからファイルシステムなどのグローバルな名前空間を取り上げます。この状態では、`openat()` も渡された fd が指すディレクトリの下しか開けません。

実験のコンパイラが capability mode で動いていれば、`open("SYSX/BILL")` も失敗します。Unix の API を残したまま capability を足す設計で、man ページでは hybrid capability system と呼ばれています。

[wasi-filesystem](https://github.com/WebAssembly/wasi-filesystem) も、グローバルな名前空間を暗黙に参照せず、渡されたディレクトリのハンドルを起点にして、その下のパスだけを解決します。[Wasmtime](https://docs.wasmtime.dev/cli-options.html) なら `wasmtime --dir . foo.wasm` のように、渡すディレクトリを起動時に指定します。

OAuth の Access Token の発行までの流れは、[OAuth 2.0 / OpenID Connect](/notes/security/oauth-openid-connect/) のノートで説明しています。

<br>

一方で、ambient authority を全て消すのは簡単ではありません。Linux で動く普通のプロセスは、UID が許すパスなら名前で開け、到達できる IP アドレスならどこにでも接続できます。SSRF は、このネットワークの ambient authority を悪用する攻撃です。また、同じプロセス内のライブラリは、プロセスが持つ fd や認証情報を全て使えるので、プロセス内の部品同士は区切れません。

---

### 利点

- 要求の中で使う権限を選ぶので、代理人が他人の指定で自分の権限を使う Confused Deputy を作りにくい
- ambient authority を外せば渡したものしか使えないので、部品ごとに最小限の権限を与えやすい
- fd のように参照が権限を兼ねる場合、開いた後の操作では名前を引き直さない

### 欠点

capability には、次の制約があります。

- 受け手がさらに渡せるので、誰が今その権限を持っているかは発行側の表から一覧できず、監査が難しい
- 取り消すには、転送役や期限を最初から設計に入れておく必要がある
- ネットワーク越しに文字列で渡す capability は、漏れると拾った者がそのまま使える
- 既存の OS やライブラリは名前で開く API が前提で、ambient authority を外すと書き直しが多い

### 適さないケース

- 「誰に何を許しているか」の一覧が監査で求められ、権限の流れを追う仕組みを作れない場合
- 権限を即時に、かつ持ち主の協力なしに取り上げる必要があるのに、転送役を挟めない場合
- プロセス内のコードが全て同じ権限で動き、capability を渡す境界を作れない場合

上記は、ACL と組み合わせる場所を決める材料です。例えば、署名付き URL によるリクエストを許すかは URL を生成した AWS の IAM（Identity and Access Management）主体のポリシーで決め、URL は capability として配ります。
