---
title: "Timelock Encryption - 将来の条件が成立するまで復号できなくする"
date: 2026-08-22
draft: false
series: ["技術ノート", "Security"]
tags: ["security", "cryptography"]
weight: 5
wrapTables: true
topics: ["Secret Management"]
---

Timelock Encryption は、Timed-release Cryptography（時限公開暗号）とも呼ばれ、将来の条件が成立するまで、あらかじめ作成した暗号文を復号できないようにする仕組みです。方式の前提が守られ、平文や鍵を手元に残さなければ、暗号化した本人も条件成立前には復号できません。

例えば[封印入札](/notes/blockchain-systems/commit-reveal/)（締切まで入札内容を非公開にする方式）では、締切前に主催者が内容を読むと、後から届く入札に影響します。後述の tlock では、各入札者が締切以後に始まる回を指定して入札を暗号化できます。その回の署名が公開されれば、暗号文を持つ人は誰でも復号できるので、入札者が開封の場にいる必要もありません。

Timelock Encryption は、利用者が復号鍵を最初から持ち、プログラムだけが待機する構成とは違います。暗号文を受け取った側は、条件が成立するまで、復号に必要な値や計算結果を得られません。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart TB
    subgraph N["普通の時刻チェック"]
        direction LR
        N1["今：復号鍵を持つ"] --> N2["プログラムが<br/>時刻まで待機"]
        N1 --> N3["分岐を外すと<br/>待たずに復号できる"]
    end
    subgraph T["Timelock"]
        direction LR
        T1["暗号文の公開後：解く側は<br/>復号に必要な値を<br/>まだ得られない"] --> T2["将来の条件が成立"] --> T3["初めて復号できる"]
    end
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

実現の仕方には、解く側に逐次計算を課して時間を稼ぐ Time-lock Puzzle と、決まった時刻ごとに[署名](/notes/blockchain-systems/digital-signature/)を公開する [drand](https://drand.love/) という外部のサービスを使う [tlock](https://github.com/drand/tlock) があります。2 つを整理すると、以下の通りです。

| 方式 | 解く側が復号まで得られないもの | 復号条件 |
| --- | --- | --- |
| Time-lock Puzzle | 逐次計算の結果 | 逐次計算を終える |
| drand / tlock | 将来の round（drand が値を公開する一定間隔の回）の署名 | round の署名を取得する |

<br>

本記事では、次の 4 つの疑問を取り上げます。

- 時計や sleep で待つ実装では、なぜ足りないのか。
- 逐次計算で時間を稼ぐ Time-lock Puzzle は、35 年の想定だった LCS35 でなぜ 20 年で解かれたのか。
- drand が round ごとに出す署名から、tlock はどう復号するのか。
- 予定より早く復号される障害と、復号できなくなる障害は、それぞれ何が原因で起きるのか。

---

### 時計や sleep による実装の限界

`if now >= unlockAt { decrypt() }` のように時刻で分岐する実装は、時計とプログラムを管理できる環境なら復号時刻を制御できます。しかし、利用者が復号鍵を持っていれば、ローカル時計を進める、条件分岐を削る、復号関数を直接呼ぶ、という変更で待ち時間を外せます。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant U as 利用者
    participant C as ローカル時計
    participant P as 利用者のプログラム
    U->>P: 復号を要求
    P->>C: 現在時刻を読む
    C-->>P: 解禁前
    P-->>U: 復号を拒否
    U->>C: 時計を進める
    U->>P: 再び復号を要求
    P->>C: 現在時刻を読む
    C-->>P: 解禁後
    P-->>U: 鍵で復号した内容を返す
```

sleep も、待機処理を消せば待たずに復号できます。鍵を時刻サーバー 1 台に預けると、運用者が予定より早く鍵を渡せる一方で、サーバーが停止すれば鍵を受け取れません。

---

### Time-lock Puzzle と逐次計算

Time-lock Puzzle では、作成者が連続した計算を要する問題を公開し、解く人がその解から共通鍵を取り出します。

[Rivest 氏、Shamir 氏、Wagner 氏の 1996 年の論文](https://publications.csail.mit.edu/lcs/pubs/pdf/MIT-LCS-TR-684.pdf)が示した方式では、異なる大きな素数 p と q の積 `n = pq` を作り、`a^(2^t) mod n` を鍵の保護に使います。t は実時間ではなく、必要な 2 乗の回数です。共通鍵 K に `b = a^(2^t) mod n` を足した `(K + b) mod n` を公開するので、b を求めた人だけが `(公開値 - b) mod n` で K を得られます。

作成者は p と q から `φ(n) = (p-1)(q-1)` を求められます。a と n が互いに素なら `a^φ(n) ≡ 1 (mod n)` が成り立つので、指数 `2^t` を `φ(n)` で割った余りに置き換えれば t 回の逐次計算を省けます。公開後に作成者も早く開けないよう、p、q、`φ(n)`、短縮した指数、共通鍵など、近道や復号に使える秘密状態を全て消す必要があります。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant A as 作成者
    participant P as 公開する puzzle
    participant S as 解く人
    A->>A: p と q から n と φ(n) を作る
    A->>A: φ(n) を使って b を短時間で計算
    A->>P: n・a・t・包んだ鍵 (K + b) mod n・暗号文
    A->>A: 近道や復号に使える<br/>秘密状態を全て消す
    S->>P: puzzle を取得
    loop t 回
        S->>S: 直前の値を 2 乗して mod n
    end
    S->>S: 求めた b で共通鍵 K を取り出して復号
```

解く人は n、a、t、包んだ鍵、暗号文を受け取りますが、p と q は知りません。逐次 2 乗を大幅に高速化する方法がないという仮定の下では、解く人は repeated squaring（繰り返し 2 乗）で t 回 2 乗します。この逐次性は、素因数分解困難性だけから証明されているわけではありません。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart LR
    X0["x0 = a"] --> X1["x1 = x0^2 mod n"] --> X2["x2 = x1^2 mod n"] --> X3["…"] --> XT["xt = a^(2^t) mod n = b"]
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

各段は直前の値を必要とするため、t 個の計算を別々の CPU に配る単純な並列化は使えません。とは言え、1 回の 2 乗を速くするハードウェアや、より速い実装の影響は受けます。

<br>

作成者の近道と、解く人の逐次 2 乗の差を Python で確認します。後述の LCS35 と同じ 2048 ビットの n を作り、t を 10 倍ずつ増やして、`φ(n)` を使う計算と t 回の 2 乗の時間を比べます。素数の生成には [SymPy](https://github.com/sympy/sympy) を使いました。

```python
import time
from sympy import randprime

# LCS35 と同じ 2048 ビットの n を作る
p = randprime(2**1023, 2**1024)
q = randprime(2**1023, 2**1024)
n, phi = p * q, (p - 1) * (q - 1)
a = 2

for t in (10**4, 10**5, 10**6):
    start = time.perf_counter()
    b_short = pow(a, pow(2, t, phi), n)  # 作成者の近道（φ(n) を使う）
    short = time.perf_counter() - start

    start = time.perf_counter()
    x = a
    for _ in range(t):  # 解く人の逐次 2 乗
        x = x * x % n
    seq = time.perf_counter() - start

    print(f"t={t:>9,}  近道 {short * 1000:5.1f} ms  逐次 {seq:6.2f} s  一致={x == b_short}")

rate = t / seq
lcs35_t = 79_685_186_856_218
print(f"逐次 2 乗の速度: {rate:,.0f} 回/秒")
print(f"LCS35 の t を同じ速度で解くと: {lcs35_t / rate / (365 * 24 * 3600):.1f} 年")
```

```console
$ uv run --with sympy python rsw_toy.py
t=   10,000  近道  28.7 ms  逐次   0.14 s  一致=True
t=  100,000  近道  28.6 ms  逐次   1.32 s  一致=True
t=1,000,000  近道  28.8 ms  逐次  11.91 s  一致=True
逐次 2 乗の速度: 83,955 回/秒
LCS35 の t を同じ速度で解くと: 30.1 年
```

近道は試した 3 つの t でいずれも 29 ms 前後で終わり、逐次 2 乗は t に比例して 0.14 秒、1.32 秒、11.91 秒と伸びました。どちらも同じ値になるので、p と q を残した作成者は解く人を待たずに開けられます。自分の PC は 16 コア 32 スレッドですが、このループが使うのは 1 コアだけです。

最後の 2 行は、この速度のまま LCS35 を解くと 30 年かかるという外挿です。同じ PC で再実行すると 40.4 年になり、他の処理による負荷で揺れます。

### コア数と 2 乗の所要時間

コアを増やすと 2 乗にかかる時間がどう変わるかを実測します。各ワーカーを別の物理コアに固定し、それぞれに別の初期値から 200,000 回の 2 乗の鎖を解かせて、各ワーカーが計測したループ時間の最小値を採りました。比較として、互いに依存しない 200,000 回の 2 乗をワーカーに等分し、親プロセスが全件の終了を待った時間も計測しています。他の処理が動いている PC なので、5 回のうち最速の値を採りました。

以下は、計測した 2 つの計算の抜粋です（全体は [lab/squaring_time.py](https://github.com/nao1215/debimate/blob/main/content/notes/security/timelock-encryption/lab/squaring_time.py)）。

```python
def chain(args):  # 鎖は分けられないので、ワーカーごとに別の puzzle を解く
    a, t, cpu = args
    os.sched_setaffinity(0, {cpu})
    x = a
    for _ in range(t):
        x = x * x % n
    return x

def independent(args):  # 依存の無い 2 乗を count 回
    seed, count, cpu = args
    os.sched_setaffinity(0, {cpu})
    x = pow(seed, 65537, n)
    for i in range(count):
        _ = (x + i) * (x + i) % n
```

以下が実行結果のグラフです。

{{< figure src="images/timelock_squaring_measured.svg" alt="左は 2 乗の回数を横軸、1 コアでの時間を縦軸にした実測で、点に当てはめた直線は毎秒約 12 万回に相当する。右はワーカー数を横軸にした実測で、鎖を解く最短ループ時間は 16 コアでも約 1.4 秒で、独立した 2 乗を全件終えるまでの時間は 1.81 秒から 0.19 秒まで縮む" caption="2 乗の回数・ワーカー数と時間（1 台の PC での実測）" align="center" >}}

<br>

<details>
<summary>squaring_time.py の出力（<code>lab/squaring_time_output.txt</code>）</summary>

```console
$ uv run --with sympy python lab/squaring_time.py
part 1: one chain, one core
  t= 50,000    0.41 s   122,454 squarings/s  match=True
  t=100,000    0.82 s   121,808 squarings/s  match=True
  t=200,000    1.93 s   103,460 squarings/s  match=True
  t=400,000    3.58 s   111,728 squarings/s  match=True
  t=800,000    6.45 s   123,990 squarings/s  match=True
part 2: t=200,000, wall time until one result
  workers= 1  chain: first done  1.57 s (all  1.58 s, match=True)  independent squarings:  1.81 s
  workers= 2  chain: first done  1.38 s (all  1.40 s, match=True)  independent squarings:  0.89 s
  workers= 4  chain: first done  1.39 s (all  1.47 s, match=True)  independent squarings:  0.45 s
  workers= 8  chain: first done  1.38 s (all  1.44 s, match=True)  independent squarings:  0.22 s
  workers=16  chain: first done  1.46 s (all  1.93 s, match=True)  independent squarings:  0.19 s
```

</details>

<br>

時間は t に比例し、鎖を解く最短ループ時間はコアを 16 個使っても 1.4 秒前後のままでした。増えたコアは別の puzzle を同時に解くのに使えるだけです。前述の Python より速いのは、プロセスを物理コアに固定したためと考えられます。固定しないプログラムを同じ PC で動かした時は、毎秒約 7 万回でした。

[LCS35](https://people.csail.mit.edu/rivest/pubs/Riv99b.lcs35-puzzle-description.txt) は、Rivest 氏が 1999 年に MIT の LCS（Laboratory for Computer Science）の 35 周年に合わせて作った puzzle です。1999 年に毎秒 3,000 回の 2 乗から始め、毎年最速の計算機に買い替えて 35 年かかるように、t を約 80 兆回に決めていました。

実際には、2019 年 4 月に Bernard Fabrot 氏が家庭用 PC の CPU（Intel Core i7-6700）と多倍長演算ライブラリの [GMP](https://gmplib.org/) で解きました。想定より 15 年早い解読です。計算期間は [3 年 3 か月](https://people.csail.mit.edu/rivest/pubs/Riv19f.pdf)で、t をこの期間で割ると毎秒 78 万回ほどになり、最初に計測した Python より 1 桁速い計算です。

続いて、FPGA（回路を書き換えられる半導体）を使った Cryptophage のチームも 2 か月で解いています。2 乗の回数を減らす近道は見つかっておらず、Rivest 氏は [1 回の 2 乗に必要な資源が予想よりはるかに減った](https://www.csail.mit.edu/news/programmers-solve-mits-20-year-old-cryptographic-puzzle)と述べています。

<br>

一般化すると、puzzle が指定できるのは 2 乗の回数 t だけで、公開から何秒後に解けるかは、解く人の計算速度（図の faster hardware）と、計算を始めた時刻（later start）で決まります。

{{< figure src="images/timelock_puzzle_unlock_time.svg" alt="横軸が公開からの経過時間、縦軸が終えた 2 乗の回数を表す概念図。想定した速度で公開直後に始めた線は T の位置で必要な回数 t に届き、速いハードウェアの線はそれより手前で、開始が遅れた線はそれより遅い時刻に t に届く。軸には絶対的な目盛りがない" caption="計算の速さと開始時刻で、解ける時刻がずれる（概念図）" align="center" >}}

上記の図は傾向だけを示す概念図で、傾きの比も含めて数値には意味がありません。つまり Time-lock Puzzle は絶対時刻を保証せず、できるのは、公開直後から計算を始める想定で「およそ何時間後」を狙うことまでです。

---

### drand の round と threshold 署名

drand は、一定間隔の round ごとに公開検証できる乱数を生成する randomness beacon（乱数ビーコン）です。genesis time は round 1 の基準時刻、period は round の間隔です。`floor((time - genesis) / period) + 1` は、その時刻を含む round の番号を返します。

drand の停止や遅延があれば、その round の署名がまだ公開されていない場合があります。期限前に開けないことを優先するなら、対象時刻以後に始まる最初の round を選びます。

セットアップでは DKG（Distributed Key Generation、分散鍵生成。ノード間のやり取りで鍵を分けて持つ手順）を実行し、各ノードが秘密鍵 Share を得ます。全体の秘密鍵を 1 人で作って配る dealer はおらず、どのノードも全体の秘密鍵を単独では知りません。

round の時刻になると各ノードが部分 BLS（Boneh-Lynn-Shacham）署名を出し、署名の合成に必要な数（threshold）の部分署名が集まると、1 つの署名を合成します。BLS 署名は、同じ鍵とメッセージからは常に同じ値になる署名です。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant A as ノード A
    participant B as ノード B
    participant C as ノード C
    participant G as 署名復元処理
    participant P as 公開 API
    Note over A,C: round r の開始時刻<br/>部分署名を出すノードのうち threshold 個を示す
    A->>G: round r の部分署名
    B->>G: round r の部分署名
    C->>G: round r の部分署名
    G->>G: threshold 個の部分署名を補間して<br/>BLS 署名を合成
    G->>P: 完成した署名と乱数を公開<br/>tlock は署名を復号に使う
```

[threshold 未満の秘密鍵 Share](https://docs.drand.love/docs/cryptography/) からは、将来の署名を予測できません。この構成は [Shamir's Secret Sharing](../shamir-secret-sharing/) と同じ多項式補間を使いますが、全体の秘密鍵を復元せずに部分署名を合成します。

round と時刻の対応は決定的なので、暗号化時に将来の round を指定できます。ただし、解禁を決めるのは単独ノードの時計ではなく、threshold 個の有効な部分署名から合成した署名を入手できるかどうかです。

---

### tlock と IBE

[tlock](https://eprint.iacr.org/2023/189) は group public key と将来の round 番号で暗号化し、その round の BLS 署名で復号します。この対応には IBE（Identity-Based Encryption、識別子ベース暗号）を使います。IBE は文字列などの identity を公開鍵とし、master secret key から identity に対応する秘密鍵を生成する方式です。

tlock では、drand の group public key が IBE の master public key に、将来の round 番号から決定的に求まる署名対象メッセージが identity に、BLS 署名が identity 用の秘密鍵に対応します。

tlock が使う [Boneh-Franklin 方式](https://crypto.stanford.edu/~dabo/papers/bfibe.pdf)の IBE では、identity 用の秘密鍵が master secret key で identity に BLS 署名した値と同じ形になるので、公開された round の署名がそのまま秘密鍵として働きます。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
flowchart TB
    subgraph I["IBE の役割"]
        I1["master public key"]
        I2["identity"]
        I3["identity 用の秘密鍵"]
    end
    subgraph D["tlock と drand"]
        D1["group public key"]
        D2["round 番号から決まる署名対象メッセージ"]
        D3["round の BLS 署名"]
    end
    I1 --- D1
    I2 --- D2
    I3 --- D3
    classDef default fill:#eaf1f5,stroke:#9cabb5,color:#28343b;
```

対象の round 番号を決めれば、group public key を使って署名の公開前に暗号化できます。tlock は本文をランダムな共通鍵で暗号化し、その小さな鍵を round の identity に対する IBE で包みます。この構成を hybrid encryption と呼び、[tlock の実装](https://github.com/drand/tlock)では本文の暗号化に [age](https://age-encryption.org/) を使います。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32","activationBkgColor":"#edf3ef","activationBorderColor":"#9aafa1"}}}%%
sequenceDiagram
    participant E as 暗号化する人
    participant D as drand
    participant R as 復号する人
    E->>E: 締切以後に始まる最初の round r を選ぶ
    E->>E: group public key と r で<br/>共通鍵を包む
    E->>E: 共通鍵で本文を暗号化
    E-->>R: 包んだ共通鍵と本文の暗号文
    Note over E,D: 暗号化した人は<br/>以降オンラインでなくて良い
    Note over D,R: round r の署名が公開されるまで待つ
    D-->>R: round r の BLS 署名
    R->>R: 署名で共通鍵を取り出し<br/>本文を復号
```

署名は公開値なので、解禁後は暗号文を持つ誰でも復号できます。受信者を限定する場合は、公開鍵暗号を別に重ねます。

tlock には unchained な drand ネットワークが必要です。unchained mode では、各ノードが署名するメッセージが round 番号だけで決まります。chained mode は直前 round の署名も次のメッセージに含めるため、直前の署名が未公開の round では、identity を暗号化時に確定できません。

---

### 前提が崩れる条件

Time-lock Puzzle と tlock では、予定より早く復号される障害と、復号できなくなる障害が異なります。

| 前提・故障 | Time-lock Puzzle | drand / tlock |
| --- | --- | --- |
| 計算能力の進歩 | 実時間が短くなる | round の進行条件には影響しない |
| 時刻の精度 | 計算能力と開始時刻で変わる | threshold 以上のノードが持つ時計と period の粒度に依存する |
| threshold 以上のノードが侵害される | threshold を使わない | 攻撃者が将来の署名を早く作り、予定より早く復号できる |
| ネットワーク停止 | オフラインで計算できる | 新しい署名が出ず、復号が遅れる |
| 暗号仮定が破られる | 素因数分解、または逐次性に関する仮定が破られると近道を得られる | いずれかの暗号方式が破られると秘匿性を失う |
| 量子計算機 | RSA 型の仮定が崩れる | BLS と IBE が依拠するペアリング暗号の仮定が崩れる |

threshold 未満のノードを侵害しても[将来の round に対する署名](https://docs.drand.love/docs/security-model/) は導出できませんが、threshold 以上を侵害すると導出できます。後者の場合、攻撃者は乱数を好きな値に変えられなくても、tlock の暗号文を予定より早く開けます。

drand のネットワークが停止しても早期復号は起きず、復旧して対象 round の署名を出せば復号できます。公開済みの署名は保持または取得できる限り使えますが、drand が対象の署名を作らないまま、残った秘密鍵 Share が threshold 個に満たなくなれば、その round の暗号文は復号できません。

いずれも耐量子方式ではないので、遠い将来の時刻を指定しても、その時刻まで秘匿が保たれるとは限りません。

---

### 利点

- Time-lock Puzzle は第三者やネットワークを使わず、計算量で待ち時間を作れる
- drand / tlock は将来の round を指定し、暗号化した本人が不在でも公開値から復号できる
- drand / tlock は単独の時刻サーバーではなく、threshold のノード集合に依存する

---

### 欠点

- Time-lock Puzzle の実時間は、解く計算機の能力と計算開始時刻で変わる
- Time-lock Puzzle は待っている間も逐次計算を続ける必要がある
- tlock は drand の継続稼働と、threshold 以上の運用者が結託しない仮定に依存する
- 解禁後の BLS 署名は公開されるため、暗号文を持つ相手を区別できない

---

### 適さないケース

- 絶対時刻を細かい粒度で保証したい用途に Time-lock Puzzle を使う場合
- drand が停止しても必ず取り出せなければならない長期保管
- 現在の暗号学的仮定が数十年後も成り立つことを前提とする保管
