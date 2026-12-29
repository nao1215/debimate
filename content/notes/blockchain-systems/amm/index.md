---
title: "AMM - 板の代わりにプールの残高の比で価格を決める取引所"
date: 2026-11-11
draft: false
series: ["技術ノート", "Blockchain Systems"]
tags: ["blockchain-systems", "ethereum", "defi", "amm", "uniswap"]
weight: 27
wrapTables: true
topics: ["DeFi"]
---

AMM（Automated Market Maker）は、2 種類の[トークン](../erc-20/)を預けたプール（pool）と計算式だけで、トークンの交換を成立させる取引所の仕組みです。売り注文と買い注文を突き合わせる板（order book）は持たず、利用者はプールの[コントラクト](../smart-contract/)（チェーンの上で動くプログラム）を相手に交換します。代表例の [Uniswap v2](https://app.uniswap.org/whitepaper.pdf) はプールの 2 つの残高の積 `x × y` を交換の前後で減らさない定数積（constant product）の式を使います。

例えば、3,000,000 USDC（残高 `x`）と 1,000 ETH（残高 `y`）を持つプールを考えます。[USDC](https://www.circle.com/usdc) は 1 USDC がおよそ 1 米ドルになるよう発行されているトークンで、ETH は Ethereum の通貨です。このプールでは、1 ETH が 3,000 USDC の比になっています。

Alice がこのプールに 3,000 USDC を入れても、受け取れるのは 1 ETH ではありません。手数料を除いて `x × y` を保つと約 0.999 ETH で、Alice の交換で ETH の残高が減り、1 ETH の価格が上がる分だけ少なくなります。

{{< figure src="images/amm_concept.webp" alt="横軸が USDC の残高 x、縦軸が ETH の残高 y の双曲線 x × y = k。交換の前の点（青）から、USDC を入れて ETH が出た後の点（黄土）へ曲線に沿って移る。原点から各点までの長方形の面積はどちらも k で、青い部分と黄土の部分の面積は等しい" caption="手数料を除くと、交換の前後でプールの残高は x × y = k の曲線の上を動く" align="center" >}}

上記の図で、2 つの長方形は面積（k）が同じです（交換の量は見やすく誇張しています）。灰色の部分は共通なので、青と黄土の部分の面積が等しくなります。USDC を入れて長方形が横に伸びると、面積を保つように ETH の残高が縦に縮みます。プールは価格の表を持たず、交換後の残高から入力にかかる手数料を引き、2 つの残高の積が k を下回っていないかを確かめるだけです。

実際の Uniswap v2 は、入力の 0.3% を手数料としてプールに残します。手数料を含めると Alice の受取量は 0.996 ETH になり、交換の後の点は曲線より少し外側に出ます。つまり k は交換の度にわずかに増えます。プールに残った手数料の行き先は後の節で扱います。

<br>

本記事では、Uniswap v2 のコントラクトとローカルの計算で、AMM が価格を決める仕組みと、その仕組みから生まれる損失・攻撃を説明します。扱う疑問は次の通りです。

- 取引所をチェーンの上に作る時、なぜ板を使わないのか。
- `x × y = k` から、受取量と価格はどう決まるのか。
- プールにトークンを預ける人は何を得て何を失うのか。
- プールの価格を他のコントラクトが価格の情報源に使うと、何が起きるのか。

トランザクションの並び順を使って利用者から価値を取る sandwich attack は [MEV](../mev/) で扱っています。本記事はその前提の計算を説明します。実験は Python の計算だけで行い、実際のネットワークや資産は使いません。

---

### 板をチェーンに置くコスト

売りと買いの注文を価格順に並べた板をそのままスマートコントラクトにすると、注文を出す・取り消す・価格を直す度にトランザクションを送り、[gas](../gas-eip-1559/) を払う必要があります。売りと買いの両方に注文を出し続ける側（マーケットメイカー）は、相場が動く度に注文を出し直すので、この負担が特に大きくなります。

2018 年の [Uniswap v1 の説明](https://hackmd.io/@477aQ9OrQTCbVR3fq1Qzxg/HJ9jLsfTz?type=view)には、板をチェーンの上に置く取引所と比べて交換の gas を大きく減らせたと書かれています。使った式は、Ethereum を考案した Vitalik Buterin 氏が、研究の議論に使われる掲示板 [ethresear.ch への投稿](https://ethresear.ch/t/improving-front-running-resistance-of-x-y-k-market-makers/1281)で x*y=k market maker として紹介したものです。注文を並べて管理する代わりに、残高を 2 つ持ち、交換の度に式で受取量を計算します。

---

### プールと x × y = k

Uniswap v2 のプールは 2 種類の [ERC-20](https://eips.ethereum.org/EIPS/eip-20)（Ethereum で使うトークンの標準規格）トークンを持つ [`UniswapV2Pair`](https://github.com/Uniswap/v2-core/blob/6a9e7c97860676e0992f22a49665760444c1cdf5/contracts/UniswapV2Pair.sol) というコントラクトです。ETH は ERC-20 ではないため、ERC-20 に包んだ [WETH](https://ethereum.org/en/wrapped-eth/) として扱います。本記事では簡単のため ETH と書きます。

利用者は、普通はプールを直接呼びません。Uniswap v2 のコントラクトは残高を持って交換を検証する core と、利用者の窓口になる periphery（周辺のコントラクト群）に分かれています。利用者は periphery の Router を呼び、Router が受取量を計算します。続けて Router は利用者のトークンをプールへ送り、プールの `swap` を呼びます。

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b"}}}%%
flowchart LR
    U["利用者"] -->|"入れる量と<br/>利用者が決めた受取量の下限"| R["Router（periphery）<br/>getAmountOut で<br/>受取量を計算し、<br/>下限以上かを確認"]
    R -->|"トークンを送り<br/>swap を呼ぶ"| P["UniswapV2Pair（core）<br/>残高を持ち、<br/>入力手数料を引いた残高の積が<br/>交換前の積以上かを確認"]
```

交換で入る量を `Δx`、出る量を `Δy` とすると、手数料を除けば `(x + Δx)(y − Δy) = x × y` を満たす `Δy` が受取量です。Uniswap v2 は入力の 0.3% を手数料としてプールに残すので、入力の 99.7% だけで計算します。Router が使う [`getAmountOut`](https://github.com/Uniswap/v2-periphery/blob/ed24991304291297c3b4a52818d02f46a17aa9a2/contracts/libraries/UniswapV2Library.sol#L43-L50) は、次の式です。

```text
Δy = (Δx × 997 × y) / (x × 1000 + Δx × 997)
```

一方で、プール自体は受取量を計算しません。[`swap`](https://github.com/Uniswap/v2-core/blob/6a9e7c97860676e0992f22a49665760444c1cdf5/contracts/UniswapV2Pair.sol#L159-L187) は、要求された量を先に送り出し、入ってきた量から手数料を引いた残高の積が元の `x × y` 以上かを確認します。価格について確認するのは、この 1 点です。確認に失敗するとトランザクション全体が取り消され、先に送り出したトークンも戻ります。DB（データベース）でトランザクションをロールバックするのと同じで、トランザクションの途中で実行した操作は全部が成功するか、全部が無かったことになるかのどちらかです。

```solidity
uint balance0Adjusted = balance0.mul(1000).sub(amount0In.mul(3));
uint balance1Adjusted = balance1.mul(1000).sub(amount1In.mul(3));
require(balance0Adjusted.mul(balance1Adjusted) >= uint(_reserve0).mul(_reserve1).mul(1000**2), 'UniswapV2: K');
```

コードの `0` と `1` は 2 種類のトークンを区別する番号で、`_reserve0` と `_reserve1` が本記事の `x` と `y` です。`balance` は交換後の残高、`_reserve` は交換前の残高を表します。手数料の 0.3%（1000 分の 3）を整数で引くため、残高を 1000 倍してから入力の 3 倍を引いています。左辺は 1000 倍した値どうしの積なので、右辺にも `1000**2` を掛けて比べます。

<br>

プールが示す価格は、残高の比 `x / y` です。[ホワイトペーパー](https://app.uniswap.org/whitepaper.pdf)の 2.2 節も、手数料を除いた限界価格（ごく少量だけ交換する時の 1 ETH あたりの価格）をこの比で定義しています。最初のプールなら 3,000,000 / 1,000 = 3,000 USDC/ETH で、ETH が買われて `y` が減るほど高くなります。

以下は実験に使うプールのコードです。全体は [lab/amm_sim.py](https://github.com/nao1215/debimate/blob/main/content/notes/blockchain-systems/amm/lab/amm_sim.py) で、本記事の 3 つのコードを順に並べると同じファイルになります。読みやすさのため浮動小数点数で計算しており、整数で切り捨てるコントラクトとは末尾の桁が異なります。

```python
"""Uniswap v2 style constant product pool (calculation only, no network access).

Python 3.10+ standard library only. Amounts are floats for readability; the
contract uses integers and rounds the output down.
Run: python3 amm_sim.py
"""
from math import sqrt

FEE = 0.003  # 0.3% of the input stays in the pool

class Pool:
    def __init__(self, usdc, eth):
        self.usdc = usdc  # reserve x
        self.eth = eth  # reserve y

    def price(self):
        """Spot price in USDC per ETH (x / y, fee excluded)."""
        return self.usdc / self.eth

    def k(self):
        return self.usdc * self.eth

    @staticmethod
    def amount_out(amount_in, reserve_in, reserve_out):
        """UniswapV2Library.getAmountOut: in*997*out / (rIn*1000 + in*997)."""
        in_with_fee = amount_in * (1 - FEE)
        return in_with_fee * reserve_out / (reserve_in + in_with_fee)

    def buy_eth(self, usdc_in):
        out = self.amount_out(usdc_in, self.usdc, self.eth)
        self.usdc += usdc_in
        self.eth -= out
        return out

    def sell_eth(self, eth_in):
        out = self.amount_out(eth_in, self.eth, self.usdc)
        self.eth += eth_in
        self.usdc -= out
        return out

# 1. Price impact: the larger the trade relative to the reserve, the worse the price.
print("== 1. price impact (pool 3,000,000 USDC / 1,000 ETH) ==")
for share in (0.001, 0.01, 0.05, 0.10, 0.30, 1.00):
    pool = Pool(3_000_000, 1_000)
    k_before = pool.k()
    usdc_in = pool.usdc * share
    eth_out = pool.buy_eth(usdc_in)
    avg = usdc_in / eth_out
    print(f"{usdc_in:>9,.0f} USDC -> {eth_out:8.3f} ETH  avg {avg:6,.0f} (+{(avg / 3000 - 1) * 100:6.2f}%)"
          f"  spot after {pool.price():6,.0f}  k +{(pool.k() / k_before - 1) * 100:.3f}%")
```

---

### 交換の大きさと価格インパクト

`x × y = k` の曲線では、残高に対して入れる量が大きいほど 1 ETH あたりの価格が上がります。前節のコードで、USDC 残高の 0.1% から 100% までを入れた結果は以下です（[出力の全体](https://github.com/nao1215/debimate/blob/main/content/notes/blockchain-systems/amm/lab/amm_sim_output.txt)）。

```text
== 1. price impact (pool 3,000,000 USDC / 1,000 ETH) ==
    3,000 USDC ->    0.996 ETH  avg  3,012 (+  0.40%)  spot after  3,006  k +0.000%
   30,000 USDC ->    9.872 ETH  avg  3,039 (+  1.30%)  spot after  3,060  k +0.003%
  150,000 USDC ->   47.483 ETH  avg  3,159 (+  5.30%)  spot after  3,307  k +0.014%
  300,000 USDC ->   90.661 ETH  avg  3,309 (+ 10.30%)  spot after  3,629  k +0.027%
  900,000 USDC ->  230.236 ETH  avg  3,909 (+ 30.30%)  spot after  5,066  k +0.069%
3,000,000 USDC ->  499.249 ETH  avg  6,009 (+100.30%)  spot after 11,982  k +0.150%
```

`avg` は買った人が払った手数料込みの 1 ETH あたりの平均の価格で、`spot after` は交換後に残高の比から求めた価格です。3,000 USDC の 100 倍の 300,000 USDC を入れても、受け取れるのは 99.6 ETH ではなく 90.661 ETH です。

USDC 残高に対する割合 `s` だけ入れると、平均の価格はおよそ `s` に手数料の 0.3% を足した分だけ上がり、残高の 10% なら +10.30% です。この上昇のうち、自分の交換で残高の比が変わる分を価格インパクト（price impact）と呼びます。

{{< figure src="images/amm_price_impact.webp" alt="横軸が入れる USDC の量（USDC 残高に対する %、0〜30%）、縦軸が交換前の価格からの上昇率。買った人の平均の価格（青の実線）はほぼ入れた割合と同じだけ上がり、残高の 10% で +10.3%。交換の後のプールの価格（黄土の破線）は入れる割合が小さい所で青線の約 2 倍の傾きになり、30% で約 +69%" caption="入れる量と、平均の価格・交換後の価格の上昇" align="center" >}}

入れる割合が小さい図の左端では、交換後の価格を示す破線の傾きは、平均の価格を示す実線のおよそ 2 倍です。次に同じ向きに買う人は、この上がった価格から買い始めます。自分より前に大きな買いが入ると受取量が減るため、利用者は受取量の下限（Uniswap v2 の Router では `amountOutMin`）を付けて交換します。この下限が狙われる例は [MEV の sandwich attack](../mev/#sandwich-attack-の計算) で説明しています。

出力の右端にある `k` は交換の度にわずかに増えています。手数料の 0.3% が `x` に残るからです。プールに残ったこの手数料が、プールに預けた人の収入になります。

---

### 流動性提供者の取り分

プールの残高は、誰かが預けたトークンです。その時点の残高の比で 2 種類のトークンを預ける人を流動性提供者（liquidity provider、LP）と呼びます。

LP が預けると、プールは持ち分を表す LP トークン（ERC-20）を発行します。[`mint`](https://github.com/Uniswap/v2-core/blob/6a9e7c97860676e0992f22a49665760444c1cdf5/contracts/UniswapV2Pair.sol#L110-L131) は、預けた量が残高の何割かに応じて発行量を決めます。引き出す時の [`burn`](https://github.com/Uniswap/v2-core/blob/6a9e7c97860676e0992f22a49665760444c1cdf5/contracts/UniswapV2Pair.sol#L134-L156) は、返した LP トークンが発行済みの総数に占める割合だけ、その時点の 2 つの残高を返します。

手数料は LP に配られるのではなく、プールの残高に足されます。LP トークンの数は変わらず、同額の USDC を入れると、1 枚あたりで引き出せる ETH は手数料なしの場合より多くなります。ホワイトペーパーによると、Uniswap v2 には 0.3% のうち 0.05% を LP 以外へ回す protocol fee の切り替えがあり、論文の時点（2020 年 3 月）では無効でした。

<br>

注意点は、引き出す時に返るのが「預けた量」ではなく「その時点の残高の割合」であることです。残高の比は外の市場価格に合わせて変わります。

---

### 裁定取引で揃う価格

AMM のプールは外の価格を知りません。例えば、外で ETH が 3,000 USDC から 3,030 USDC に上がっても、プールの価格は 3,000 のままです。

この差を埋めるのは、裁定取引（arbitrage）をする人です。プールで安く ETH を買って外で売れば、手数料を払っても利益が出ます。プールの価格が外の価格に近付くまで買われ、手数料を払うと利益が出ない差まで縮むと止まります。ホワイトペーパーの 2.2 節にも、この裁定によってプールの価格が市場の価格を追うと書かれています。

以下は外の価格に合わせて裁定取引をした後に、プールを 1 人で持つ LP の価値と、預けずに持ち続けた場合（HODL）の価値を比べるコードです。利益が最大になる交換量は、受取量の式を微分して求めています。

```python
# 2. Arbitrage moves the pool to the outside price. The LP (owner of the whole
#    pool here) is compared with HODL (keeping the deposited tokens as they are).
def arbitrage(pool, market):
    """Trade toward the market price if it pays after the fee. Returns profit in USDC."""
    g = 1 - FEE
    x, y = pool.usdc, pool.eth
    if market * g > pool.price():  # ETH is cheap in the pool: buy ETH
        a = (sqrt(g * x * y * market) - x) / g  # input that maximizes the profit
        return pool.buy_eth(a) * market - a
    if market < pool.price() * g:  # ETH is expensive in the pool: sell ETH
        b = (sqrt(g * x * y / market) - y) / g
        return pool.sell_eth(b) - b * market
    return 0.0

def run(label, path):
    pool = Pool(3_000_000, 1_000)
    hold_usdc, hold_eth = pool.usdc, pool.eth
    arb = sum(arbitrage(pool, p) for p in path)
    p = path[-1]
    lp = pool.usdc + pool.eth * p
    hodl = hold_usdc + hold_eth * p
    r = p / 3000
    il = 2 * sqrt(r) / (1 + r) - 1  # impermanent loss without fees
    print(f"{label:<15} price {p:5,.0f}  pool ETH {pool.eth:7.1f}"
          f"  LP vs HODL {(lp / hodl - 1) * 100:+6.2f}% (no fee {il * 100:+6.2f}%)"
          f"  arb {arb:6,.0f}")

print()
print("== 2. arbitrage, LP vs HODL ==")
up = [3000 * 1.01 ** i for i in range(1, 71)]  # 1% per step, about 2x
run("up to 2x", up)
run("2x and back", up + up[-2::-1] + [3000])
run("chop +-2% x100", [3060, 3000] * 100)
run("down to 1/2", [3000 * 0.99 ** i for i in range(1, 70)])
```

外の価格の動きは 4 通りです。1% ずつ 2 倍まで上がる、2 倍まで上がって元に戻る、3,000 と 3,060 の間を 100 往復する、半分まで下がる、の順です。出力の `LP vs HODL` は持ち続けた場合に対する LP の価値の差、括弧内の `no fee` は手数料を除いた式（次節で示します）で計算した差、`arb` は裁定取引をした人が得た利益の合計（USDC）です。

```text
== 2. arbitrage, LP vs HODL ==
up to 2x        price 6,020  pool ETH   707.3  LP vs HODL  -5.72% (no fee  -5.77%)  arb  6,188
2x and back     price 3,000  pool ETH   999.5  LP vs HODL  +0.10% (no fee  +0.00%)  arb 12,298
chop +-2% x100  price 3,000  pool ETH  1000.6  LP vs HODL  +0.21% (no fee  +0.00%)  arb 28,910
down to 1/2     price 1,500  pool ETH  1413.1  LP vs HODL  -5.68% (no fee  -5.72%)  arb  4,363
```

1 行目では、外の価格が 2 倍になった後、プールの ETH は 1,000 から 707.3 に減っています。裁定取引をする人が、値上がりした ETH を外より安くプールから買っていったからです。LP の価値は、最初に預けた 3,000,000 USDC と 1,000 ETH をそのまま持ち続けた場合より 5.72% 少なくなりました。

---

### 持ち続けた場合との差

前節の差（手数料を除くと 5.77%）は、impermanent loss と呼ばれます。[Uniswap v2 のドキュメント](https://developers.uniswap.org/docs/protocols/v2/concepts/understanding-returns)では、預けた時からの価格の比を `r` として、手数料を除いた差が `2√r / (1 + r) − 1` と示されています。

{{< figure src="images/amm_impermanent_loss.webp" alt="横軸が預けた時からの価格の比 r（対数軸、1/10〜10）、縦軸が持ち続けた場合との差（%）。r = 1 で 0、r = 2 と r = 1/2 でどちらも −5.7%、r = 10 と 1/10 で約 −42%。実験の 2 点（黄土）は式の曲線のすぐ上に乗る" caption="価格の比と、LP が持ち続けた場合より少なくなる割合" align="center" >}}

上記の図で手数料を除いた式を見ると、差は価格が上がっても下がっても生じ、2 倍と半分ではどちらも −5.7% です。図では実験の点と式が重なって見えますが、2 倍の行で実験の差（−5.72%）が式の差（−5.77%）より 0.05 ポイントだけ縮んでいるのは、主に手数料収入の分です。

<br>

名前の impermanent（一時的）は、価格が預けた時に戻れば差が消えることから来ています。前節の 2 行目では、2 倍から 3,000 に戻ると `no fee` の差は消え、手数料の分だけ +0.10% になりました。3 行目のように同じ範囲を往復する相場では、往復の度に手数料の分だけ LP の価値が増えます。

ただし、価格が離れたまま引き出せば、差は確定します。2 倍の行で金額にすると、持ち続けた場合の価値は 3,000,000 + 1,000 × 6,020 = 9,020,000 USDC で、その 5.72% の約 52 万 USDC が差です。LP の価値そのものは、預けた時の 600 万 USDC から約 850 万 USDC に増えています。損をしたのではなく、持ち続けた場合ほどは増えなかった、という差です。

{{< figure src="images/amm_lp_vs_hodl.webp" alt="横棒グラフが 3 本。預けた時は USDC 300 万と ETH 300 万相当で 600 万 USDC。価格が 2 倍になった後、LP が引き出せる量は USDC が約 425 万、ETH が 707.3 枚（約 426 万 USDC 相当）で合計 850 万 USDC。持ち続けた場合は USDC 300 万と ETH 1,000 枚（602 万 USDC 相当）で 902 万 USDC" caption="価格が 2 倍になった後の LP と持ち続けた場合の価値（実験の 1 行目）" align="center" >}}

上記の図のように、LP は持ち続けた場合より ETH が少なく、USDC が多くなっています。一方で、出力の右端にある `arb` は 6,188 USDC しかありません。

差の大半は、誰かの利益になったのではありません。プールは値上がりの途中で、その時々の価格で ETH を少しずつ手放し、USDC に替えていました。最後の価格（1 ETH = 6,020 USDC）で評価すると、途中で売った分だけ、預けた USDC と ETH をそのまま持ち続けた場合より少なくなります。裁定取引をした人は、外とのわずかな価格差の分だけを利益にしています。裁定取引で LP が失う分を取り出して計測する考え方（LVR、loss-versus-rebalancing）は、Milionis 氏らの[論文](https://arxiv.org/abs/2208.06046)が扱っています。

---

### プールの価格を価格の情報源に使う危険

プールの価格は裁定取引で市場の価格に揃うので、他のコントラクトがそのまま価格の情報源（[オラクル](../oracle/)）に使えると思うかもしれません。しかし、プールの価格は、交換した人が動かせる値です。

ホワイトペーパーの 2.2 節には、Uniswap v1 の価格はオラクルとして安全ではないとあり、次の手順が挙げられています。攻撃者はプールで大きく買って価格を吊り上げ、その価格で他のコントラクトにデリバティブ（先物など、価格を元に精算する契約）を決済させ、最後に売り戻して価格を元に戻します。攻撃者が自分のコントラクトから 3 つの操作を順に呼べば、1 つのトランザクションにまとまり、途中に他人のトランザクションは入りません。

以下の図は、同じ手順を貸し出しアプリ（担保を預かって暗号資産を貸すコントラクト）の担保の評価に当てはめた例です。攻撃者の持つトークン T は 2 つに分かれています。価格を吊り上げるためにプールで買う分と、前から持っていて担保に預ける分です。

```mermaid
%%{init: {"theme":"base","sequence":{"mirrorActors":false},"themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32"}}}%%
sequenceDiagram
    participant A as 攻撃者
    participant P as プール
    participant L as 貸し出しアプリ
    A->>P: トークン T を大量に買う（価格操作用）
    Note over P: T の価格が数倍に
    A->>L: 前から持っていた別の T を担保に預ける
    L->>P: 残高の比で T の価格を読む
    L->>A: 吊り上げた価格で評価して ETH を貸す
    A->>P: 最初に買った T を売り戻す
    Note over A,L: 1 つのトランザクションの中で完結する
```

最初に買った分を売り戻すと価格はほぼ元に戻り、担保の T は借りた ETH より安くなります。攻撃者は返済せずに担保を手放し（貸し出しアプリは担保を没収します）、借りた ETH を残します。

大きく買ってすぐ売り戻すと、価格インパクトで大損しそうに見えます。しかし、間に他人のトランザクションが入らない同じプールの往復なら、曲線を行って戻るだけで、失うのは往復で払う手数料の分（入れた額の 0.6% 以下）です。担保を高く評価させて多めに借りた分がこれを上回れば、攻撃者の利益になります。

価格を吊り上げる資金は、同じトランザクションの中で借りて返せます。これを [flash loan](../flash-loan/) と呼びます。Uniswap v2 の [`swap`](https://github.com/Uniswap/v2-core/blob/6a9e7c97860676e0992f22a49665760444c1cdf5/contracts/UniswapV2Pair.sol#L170-L172) も、トークンを先に送ってから、引数の `data` が空でなければ送り先 `to` のコントラクトにある `uniswapV2Call` を呼び、最後に `k` を確認します。そのため、受け取ったトークンを同じトランザクションで使ってから返せます。ホワイトペーパーはこれを flash swap と呼んでいます。価格を吊り上げる資金が無くても、上記の図にある手順を実行できます。

<br>

ホワイトペーパーで実例に挙げられているのは、セキュリティ研究者の samczsun 氏による [2019 年の報告](https://samczsun.com/taking-undercollateralized-loans-for-fun-and-for-profit/)です。暗号資産を貸し出す [bZx](https://github.com/bZxNetwork) は、担保の価格を交換サービスの [Kyber](https://kyber.network/) から読んでいました。Kyber には REP（予測市場 Augur のトークン）の交換の相手が複数あり、その 1 つが Uniswap のプールを使っていました。

報告では当時のチェーンの状態で試算され、プールにある REP の 9 割を買うと 1 REP が約 0.05 ETH から約 6.05 ETH に上がることが示されています。報告は修正の後に公開され、資金は失われていません。

---

### TWAP と操作のコスト

Uniswap v2 は、この問題に対して時間で重み付けした平均価格（TWAP、Time-Weighted Average Price）を作れるようにしました。

考え方は、プールが「価格 × その価格が続いた秒数」を足し続けた累積値を持ち、使う側が 2 つの時点で読んだ累積値の差を秒数で割れば、その間の平均価格になる、というものです。

[`_update`](https://github.com/Uniswap/v2-core/blob/6a9e7c97860676e0992f22a49665760444c1cdf5/contracts/UniswapV2Pair.sol#L73-L86) は、各ブロックで最初にプールが操作された時、前回の操作から経過した秒数と、その間の価格を掛けて `price0CumulativeLast` に足します。

```solidity
price0CumulativeLast += uint(UQ112x112.encode(_reserve1).uqdiv(_reserve0)) * timeElapsed;
```

`UQ112x112` は、小数を整数で表すための固定小数点の形式です。`_reserve1 / _reserve0` が、トークン 0 の 1 単位あたりのトークン 1 の量、つまり価格です。本記事の `x` が USDC、`y` が ETH なら、この向きは ETH/USDC で、図の USDC/ETH とは逆です。

足す価格は、そのブロックで交換する前の残高から計算します。そのため、1 つのトランザクションの中で吊り上げて売り戻した価格は、累積値に入りません。累積値に入れるには、ブロックの最後まで価格を吊り上げたままにする必要があります。そうすると、その間に裁定取引をする人に価格を戻される可能性が高くなります。

TWAP を使う側は、時刻 `t1` と `t2` で累積値を読み、差を経過秒数で割ります。区間を長くするほど操作のコストは上がり、代わりに価格は古くなります（ホワイトペーパー 2.2 節）。Uniswap が示す[オラクルの例](https://github.com/Uniswap/v2-periphery/blob/ed24991304291297c3b4a52818d02f46a17aa9a2/contracts/examples/ExampleOracleSimple.sol)は、24 時間の区間を使っています。

{{< figure src="images/amm_twap_cumulative.webp" alt="横軸が時間（秒、12 秒ごとのブロック）、縦軸が価格の階段状のグラフ。t1 から t2 の間は 2,900 から各時点の価格までが塗られ、その区間の TWAP（青の横線）は 3,023 で、階段の上下の平均の高さになる" caption="累積値の差は区間の（価格 × 秒）の合計で、経過秒数で割ると TWAP になる" align="center" >}}

上記の図は、説明用に作った価格の例です。ブロックごとの価格が 12 秒ずつ続くとみなし、`t1` から `t2` までの（価格 × 秒）を足して秒数で割ると、その区間の TWAP になります。

<br>

以下は、攻撃者が最後の `held` ブロックの終わりに価格を 4 倍へ吊り上げ、次のブロックの先頭で裁定取引に戻されるとして、累積値から TWAP を計算するコードです。1 ブロックは、2022 年 9 月に [PoS](../proof-of-stake/) へ移行した後に Ethereum が使っている[ブロック間隔](https://ethereum.org/en/developers/docs/blocks/)に合わせて 12 秒とします。

```python
# 3. TWAP: the pair adds (price x seconds) to a cumulative value at the start of
#    each block. The attacker pushes the price to 4x at the end of the last
#    `held` blocks; arbitrage restores it at the start of the next block.
BLOCK = 12  # seconds per slot

def manipulate(held, target=4.0, blocks=150):
    pool = Pool(3_000_000, 1_000)
    market = pool.price()
    acc, cost = [0.0], 0.0
    for n in range(blocks):
        arbitrage(pool, market)  # first trade of block n
        if n >= blocks - held:  # attacker's trade at the end of block n
            usdc_in = pool.usdc * (sqrt(target) - 1) / (1 - FEE)
            cost += usdc_in - pool.buy_eth(usdc_in) * market
        acc.append(acc[-1] + pool.price() * BLOCK)  # this price holds for one block

    def twap(seconds):
        return (acc[-1] - acc[-1 - seconds // BLOCK]) / seconds

    print(f"held {held:>3} blocks  spot {pool.price():6,.0f}  TWAP 24s {twap(24):6,.0f}"
          f"  TWAP 30min {twap(1800):6,.0f}  attacker cost {cost / 1e6:6.1f}M USDC")

print()
print("== 3. pushing the price to 4x: spot vs TWAP (block 12 s) ==")
for held in (0, 1, 10, 150):
    manipulate(held)
```

`attacker cost` は、攻撃者が払った USDC と、受け取った ETH を市場の価格で換算した額の差です。出力は以下です。

```text
== 3. pushing the price to 4x: spot vs TWAP (block 12 s) ==
held   0 blocks  spot  3,000  TWAP 24s  3,000  TWAP 30min  3,000  attacker cost    0.0M USDC
held   1 blocks  spot 12,018  TWAP 24s  7,509  TWAP 30min  3,060  attacker cost    1.5M USDC
held  10 blocks  spot 12,036  TWAP 24s 12,036  TWAP 30min  3,602  attacker cost   15.2M USDC
held 150 blocks  spot 12,036  TWAP 24s 12,036  TWAP 30min 12,036  attacker cost  254.3M USDC
```

{{< figure src="images/amm_twap.webp" alt="左は 30 分間のプールの価格で、最後の 12 秒だけ 12,018 に跳ね上がる。30 分の TWAP（左右の青線）は 3,060 でほぼ動かない。右は最後の 60 秒の拡大で、24 秒の TWAP（黄土）は通常の 1 ブロックと操作した 1 ブロックの平均の 7,509 になる" caption="1 ブロックだけ吊り上げた価格と、2 つの区間の TWAP" align="center" >}}

1 ブロックだけ吊り上げても、30 分の TWAP は 3,060 で 2% しか動きません。しかし、24 秒の TWAP は 7,509 まで動きます。

この実験の条件では、30 分の TWAP を約 4 倍にするには 150 ブロックの間吊り上げ続ける必要があり、コストは 2 億 5 千万 USDC を超えました。600 万 USDC 相当のプールに対して、その 40 倍以上です。[Uniswap v2 にあるオラクルの説明](https://developers.uniswap.org/docs/protocols/v2/concepts/oracles)にも、操作のコストはプールの残高と区間の長さにおおよそ比例すると書かれています。

---

### TWAP の区間が短かった事故

TWAP を使っていても、区間が短ければ操作できます。2022 年 4 月 2 日の [Inverse Finance](https://www.inverse.finance/) の事故では、貸し出しアプリが [SushiSwap](https://github.com/sushiswap/v2-core)（Uniswap v2 のコードを元にした取引所）の INV/WETH プールの TWAP から、担保の INV（Inverse Finance のトークン）の価格を読んでいました。[CertiK の分析](https://www.certik.com/blog/inverse-finance-02-april-2022)と [RedStone の分析](https://www.redstone.finance/blog/oracle-attacks-1-inverse-finance-15m-stolen/)によると、次の順序で起きました。

```mermaid
%%{init: {"theme":"base","sequence":{"mirrorActors":false},"themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32"}}}%%
sequenceDiagram
    participant A as 攻撃者
    participant P as INV/WETH プール
    participant B as 裁定取引をする人
    participant L as Inverse Finance<br/>（TWAP のオラクルで価格を読む）
    Note over A,P: ブロック N
    A->>P: 300 ETH で INV を買う
    Note over P: INV の価格が 50 倍以上に
    Note over A,L: ブロック N+1
    B->>P: INV を売り、価格を戻す
    Note over P: この最初の交換で、プールの累積値に<br/>ブロック N の吊り上げた価格 × 経過秒数が足される
    A->>L: INV を担保に預けて借りる
    L->>P: 累積値を読み、平均の価格を計算する
    Note over L: 吊り上げた価格が残った平均で担保を評価
```

各手順の数値は次の通りです。吊り上げた価格が戻った後もオラクルに残ったのは平均する区間が短かったからです。

1. INV/WETH プールの残高は約 432 INV と 46 ETH だった。攻撃者は 300 ETH で 374 INV を買い、残高は 57.7 INV と 346 ETH になった。INV の価格は 50 倍以上になった。このトランザクションは公開 [mempool](../mempool/) を通さず、当時（2022 年 9 月の PoS への移行より前）ブロックを作っていた[マイナー](../proof-of-work/)へ直接送られ、ブロック 14506358 に入った。RedStone の分析によると、裁定取引をするボットに見られず、同じブロックの中で価格を戻されないようにするためだった。
2. 次のブロックでプールの価格は裁定取引で戻されたが、オラクルが返す値には吊り上げた価格が残っていた。攻撃者は Inverse Finance へ大量のトランザクションを送り、このブロックの中で担保の預け入れと借り入れが確実に実行されるようにした。その次のブロックからは戻った価格が累積値に足され、平均が薄まっていくので、このブロックで実行する必要があった（この理由はコードから読んだ補足）。
3. 攻撃者は買った INV（別の経路で買った分と合わせて 1,746 INV）を担保に、1,588 ETH、94 WBTC、3,999,669 DOLA、39 YFI を借りた。

価格を読んでいたのは、Inverse Finance の [`InvFeed`](https://github.com/InverseFinance/anchor/blob/4d219093d3bd1f61f176d04412ebd83460d6803b/contracts/InvFeed.sol#L33-L35) が呼ぶ、Keep3r Network というプロジェクトの TWAP オラクル [`Keep3rV2Oracle.current`](https://github.com/keep3r-network/keep3r.network/blob/a79922ce0c67890345b97350c109f25ca9185d0d/contracts/Keep3rV2OracleFactory.sol#L90-L111) です。トークン 0 の価格を求める場合を抜粋すると、次のように平均を計算します。

```solidity
// price0Cumulative: ペアの累積値、timestamp: その最終更新の時刻、_observation: 最後の記録
uint timeElapsed = timestamp - _observation.timestamp;
amountOut = _computeAmountOut(_observation.price0Cumulative, price0Cumulative, timeElapsed, amountIn);
```

ここで使う累積値は 2 つあります。1 つはペアが持つ累積値（前節の `price0CumulativeLast`）で、ブロック N+1 の最初の交換が、ブロック N の終わりの吊り上げた価格 × 経過秒数を足しました。もう 1 つは、Keep3r のオラクルがペアの累積値をある時点でコピーした記録です。`current` は、この 2 つの差を経過秒数 `timeElapsed` で割り、最後の記録から、ペアの累積値が最後に更新された時点までを平均します。

記録は、外部の実行者（keeper）が更新の関数を呼んだ時に、前の記録から 30 分（`periodSize = 1800`）を超えて空いていれば足されます。そのため、平均の区間は記録の直後ほど短くなります。

{{< figure src="images/amm_keep3r_window.webp" alt="上下 2 本の時間軸。どちらも左端に累積値の記録があり、次の記録は 30 分より後。上は記録から 25 分後に 1 ブロックだけ価格を吊り上げた場合で、平均する区間（25 分）が長く吊り上げは薄まる。下は Inverse Finance の事故のように記録の直後に吊り上げた場合で、平均する 15 秒間を吊り上げた 1 ブロックが占め、吊り上げた価格がそのまま平均になる" caption="Keep3r のオラクルが平均する区間は、最後の記録からペアの最終更新まで（模式図。15 秒は CertiK の分析の値）" align="center" >}}

上記の図のように、同じ 1 ブロックの吊り上げでも、平均する区間がその 1 ブロックだけなら、吊り上げた価格がそのまま平均になります。CertiK の分析では、攻撃の時点で記録からの経過は 15 秒（`timeElapsed == 15`）でした。当時の Ethereum はマイナーがブロックを作っており、ブロックの間隔は 12 秒の一定ではありませんでした。`current` は区間の長さ `lastUpdatedAgo` も返しますが、`InvFeed` はこれを捨てていたので、区間が短いことに気付けませんでした。

CertiK は、この短い区間のために、吊り上げた価格がそのまま使われたと分析しています。[CoinDesk の報道](https://www.coindesk.com/tech/2022/04/02/defi-lender-inverse-finance-exploited-for-156-million/)によると、Inverse Finance は被害を 1,560 万ドルと発表しました。

攻撃者は入金と出金の対応を追いにくくするサービスの [Tornado Cash](https://github.com/tornadocash) から約 900 ETH を引き出して元手にしており、flash loan は使っていません。資金を借りずに 1 ブロックだけ価格を保てば足りるほど、プールが小さく、区間が短かった事故です。

---

### 利用時の注意

AMM で交換する側は、プールの残高に対して自分の交換量がどれだけ大きいかを見て、受取量の下限を付けます。LP は、価格が離れた時の impermanent loss を手数料の収入が上回るかを考えて預けます。

プールの価格を使うコントラクトは、プールの残高を返す `getReserves` の比をそのまま使わず、十分に長い区間の TWAP か、[オラクルのノート](../oracle/)で扱う価格フィードのように、チェーンの外にある複数の市場から集めた価格を使います。TWAP を使う時は、区間の長さとプールの残高から、操作に必要なコストが守る資産の額を上回るかを確認します。

本記事は Uniswap v2 の式を扱いました。[Uniswap v3](https://app.uniswap.org/whitepaper-v3.pdf) は、LP が価格の範囲を選んで預ける concentrated liquidity を加えています。範囲の中では、仮想的な残高で同じ定数積の式を使います。
