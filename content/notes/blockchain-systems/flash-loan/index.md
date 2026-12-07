---
title: "Flash Loan - 同じトランザクションで返す前提で担保なしに借りる"
date: 2026-11-11
draft: false
series: ["技術ノート", "Blockchain Systems"]
tags: ["blockchain-systems", "ethereum", "defi", "lending"]
weight: 29
wrapTables: true
topics: ["DeFi"]
---

flash loan は、担保を預けずに暗号資産を借り、同じトランザクションの中で返済する貸し出しです。Ethereum では、利用者が署名して送る実行の依頼を[トランザクション（transaction）](../ethereum-transaction/)と呼びます。[Lending](../lending/) で扱ったレンディングプロトコル（ブロックチェーンの上で暗号資産を貸し借りする仕組み）の [Aave](https://aave.com/docs/aave-v3/overview) などが提供しています。通常の借入では、借りる額より価値の大きい担保を先に預けますが、flash loan ではその担保が必要ありません。

担保なしで貸せば、借り手が返さずに逃げてしまいそうです。flash loan では、返済が無ければ借りたこと自体が取り消されます。貸し手から見ると、貸した資産が（Aave なら手数料付きで）返ってくるか、最初から貸していなかったかのどちらかです。

{{< figure src="images/flash_loan_concept.webp" alt="点線の枠が 1 つのトランザクションで、中に ① 借りる（担保は預けない）、② 使う（交換・清算など）、③ 返す（借りた額、手数料があればそれも）が左から並ぶ。③ から下に 2 本の線が出て、右は返せた場合で成立し、貸した資産が戻る。左は赤い × を通って、返せない場合は貸し出しが失敗し ①② も取り消され、借りる前の状態に戻る（gas 代は払う）と書かれている" caption="1 つのトランザクションの中で借りて返す。返せなければ借りて使った処理が取り消される" align="center" >}}

<br>

本記事では、[Aave v3](https://github.com/aave-dao/aave-v3-origin) の実装を例に、以下の疑問に答えます。コードへのリンクは、Aave v3 を実装したリポジトリ（aave-v3-origin）の v3.6.0（2026 年 1 月公開）を指します。2026 年 11 月時点の最新は v3.7.0 ですが、本記事で扱う flash loan の処理は同じです。

- 返済が無い時、なぜ借りたこと自体を取り消せるのか。
- 借り手は、借りた資産をどこで使うのか。
- 何に使われ、なぜ攻撃の道具として知られるようになったのか。

後半では、2020 年 2 月に貸し出しサービスの bZx で起きた事故について、トランザクションの中で起きた順序に沿って説明します。DEX（Decentralized Exchange、チェーン上の取引所）で価格がどう決まるかは、[AMM](../amm/) を前提にします。

---

### トランザクションが丸ごと取り消される仕組み

1 つのトランザクションの中で、ある[コントラクト](../smart-contract/)が別のコントラクトを呼び、その先がさらに別のコントラクトを呼ぶ、という入れ子の処理を実行できます。トランザクションは 1 つずつ順に実行されるので、1 つのトランザクションの途中に他人のトランザクションが割り込むことはありません。

トランザクションの途中で処理が失敗し、その失敗が呼び出し元へ伝わってトランザクション全体が失敗すると、そのトランザクションが加えた[全ての状態変更が取り消されます](../evm/#失敗の扱い)。残高の移動も、途中で書き換えた値も、トランザクションを始める前の状態に戻ります。DB（データベース）のトランザクションを ROLLBACK した時に近い動きです。ただし、計算の量に応じた手数料（[gas 代](../gas-eip-1559/)）は、失敗しても払います。

flash loan は、この取り消しの性質を使います。貸し出しのコントラクトは、資産を送った後に返済を確認し、足りなければ自分で処理を失敗させます。すると、資産を送ったことも含めて、貸し出しの呼び出しで起きた変更が全て取り消されるので、貸し手は返済されない状態を見ることがありません。呼び出し元がこの失敗で止まれば、トランザクション全体も失敗します。

---

### Aave v3 での借り方と返し方

flash loan の借り手は、人が鍵で操作するアドレスではなく、自分で用意したコントラクトです。Aave のプールのような貸し出しのコントラクトが、資産を送った直後に借り手のコントラクトを呼び返し、その中で借りた資産を使わせるからです。利用者は、このコントラクトを呼ぶトランザクションを 1 つ送り、残りは全てそのトランザクションの中で進みます。Aave v3 で 1 種類の資産を借りる `flashLoanSimple` の流れは次の通りです。

```mermaid
%%{init: {"theme":"base","sequence":{"mirrorActors":false},"themeVariables":{"primaryColor":"#eaf1f5","primaryTextColor":"#28343b","primaryBorderColor":"#9cabb5","lineColor":"#596b76","textColor":"#28343b","actorBkg":"#eaf1f5","actorBorder":"#9cabb5","actorTextColor":"#28343b","actorLineColor":"#9cabb5","signalColor":"#596b76","signalTextColor":"#28343b","noteBkgColor":"#f7f1e5","noteBorderColor":"#c5b99b","noteTextColor":"#403c32"}}}%%
sequenceDiagram
    participant U as 利用者
    participant R as 借り手のコントラクト
    participant P as Aave のプール
    participant D as DEX など
    U->>R: トランザクションを送る
    R->>P: flashLoanSimple（資産と額）
    P->>R: 資産を送る
    P->>R: executeOperation を呼び返す
    R->>D: 借りた資産で売買する（裁定取引など）
    D->>R: 借りた種類の資産を受け取る
    Note over R: 額 + 手数料の引き出しを承認（approve）
    R-->>P: executeOperation が終わる
    P->>R: 承認された額 + 手数料を引き戻す
    Note over P,R: 資産は借り手からプールへ移る
    Note over P,R: 引き戻せなければ flashLoanSimple ごと失敗する
```

Aave v3 のプールは、[FlashLoanLogic.sol](https://github.com/aave-dao/aave-v3-origin/blob/v3.6.0/src/contracts/protocol/libraries/logic/FlashLoanLogic.sol#L179-L196) の処理で借り手のコントラクトに資産を送り、そのコントラクトの `executeOperation` を呼びます。借り手は、この関数の中で借りた資産を使います。呼び出しが終わると、プールは借りた額に手数料（premium）を加えた額を借り手から[引き戻し](https://github.com/aave-dao/aave-v3-origin/blob/v3.6.0/src/contracts/protocol/libraries/logic/FlashLoanLogic.sol#L239-L243)、足りなければ `flashLoanSimple` の呼び出しが失敗します。

引き戻しは、[ERC-20](../erc-20/) の利用承認（approve）を使った送金です。借り手のコントラクトは、プールが引き戻すまでに、額と手数料の合計をプールが引き出せるよう承認しておく必要があります。

なお、複数の資産を一度に借りる `flashLoan` には、返済の代わりに通常の借入へ切り替える指定もあります。この場合は通常の借入と同じく担保が必要なので、担保なしで済むのは同じトランザクションの中で返す時だけです。

---

### 何に使われるか

flash loan の使い道は、1 つのトランザクションの中で返済する資産を用意できる処理に限られます。

- 裁定取引: 2 つの DEX で同じトークンの価格が違う時、安い方で買って高い方で売ります。[AMM](../amm/#裁定取引で揃う価格) の節で扱った、価格を揃える取引です。手元の資金が少なくても、大きな額で差を取れます。
- 清算の資金: [Lending の清算](../lending/#誰が清算するのか)では、担保を預けて借りた人の借入を清算者が代わりに返済し、担保を割引価格で受け取ります。返済に使う資産を flash loan で借り、受け取った担保を DEX で売った代金で flash loan を返せば、清算者は資金を持たずに参加できます。

どちらも、それまでは大きな資金を持つ人だけができた処理です。flash loan によって、資金を持たない人もできるようになりました。一方で、大きな資金で価格を動かす攻撃も、資金を持たない攻撃者ができるようになりました。

---

### bZx の事故

2020 年 2 月 18 日、貸し出しと証拠金取引（借りた資金を足して、手元の資金より大きな額で売買する取引）を提供していた [bZx](https://github.com/bZxNetwork) で、flash loan で DEX の価格を動かし、その価格で担保を評価させる攻撃が起きました。bZx は、担保の価格を DEX から読んでいました。AMM の DEX では、価格はプールに残っているトークンの比で決まります。大きく買えば、その場で価格を吊り上げられます（[AMM](../amm/#プールの価格を価格の情報源に使う危険) で扱った危険です）。

#### 1 つのトランザクションで進めた手順

[Qin 氏らの分析](https://arxiv.org/abs/2003.03810)によると、攻撃者は [1 つのトランザクション](https://etherscan.io/tx/0x762881b07feb63c436dee38edd4ff1f7a74c33091e534af56c9f7d49b5ecac15)の中で次の順に処理しています。sUSD は、[Synthetix](https://synthetix.io/) が発行する米ドル連動のトークンです。

1. 攻撃者は bZx から flash loan で 7,500 ETH を借りた。bZx も、Aave と同じように flash loan を提供していた。
2. [Uniswap](https://uniswap.org/) と [Kyber](https://kyber.network/) で、540 ETH と 360 ETH を sUSD に替えた。両方の取引所で 1 ETH と交換できる sUSD は、本来の 268.30 から約 106〜108 に減った。sUSD が本来の約 2.5 倍の価値に見える状態である。
3. Synthetix からは、DEX を通さずに 3,517.86 ETH で sUSD を買った。この交換（Synthetix の Depot というコントラクト）は DEX ではなく Synthetix 側の価格で約定するので、DEX で価格を操作しても影響を受けない。手順 2 は価格を吊り上げるため、手順 3 は sUSD を本来の価格で多く集めるための買い物である。
4. 手に入れた約 110 万 sUSD を bZx に担保として預けた。bZx は DEX の吊り上がった価格で担保を評価し、6,799.27 ETH を貸した。
5. flash loan の 7,500 ETH を返済した。

{{< figure src="images/flash_loan_bzx.webp" alt="左のグラフは攻撃者の ETH の出入りで、flash loan で借りる +7,500、DEX で sUSD を買う −900、Synthetix で sUSD を買う −3,518、担保付き借入 +6,799、flash loan の返済 −7,500 と続き、2,381 が残る。右のグラフは ETH 換算の担保と借入で、担保の本来の価値は約 4,100 ETH、借りた ETH は 6,799 で、担保を上回る" caption="1 つのトランザクションで起きた ETH の出入りと、本来の価格で見た担保を上回る借入" align="center" >}}

上記の図で左のグラフは、手順 1〜5 で攻撃者が出し入れした ETH です。右は、約 110 万 sUSD を本来の価格（1 ETH = 268.30 sUSD）で ETH に換算した値と、借りた ETH を比べたものです。本来の価格で見た担保は約 4,100 ETH で、借りた 6,799 ETH を大きく下回ります。攻撃者は担保を取り戻さず、借りた ETH を持ち去れば得をします。

flash loan を返済した後、攻撃者の手元には 2,381.41 ETH が残りました。分析では、bZx の貸し手が被った損失を 2,699.97 ETH と見積もっています。攻撃者の取り分が損失より約 319 ETH 少ないのは、DEX で価格を吊り上げながら sUSD を買った分、本来の価値（約 4,100 ETH）より多くの ETH（合計 4,417.86 ETH）を払ったためです。

<br>

bZx は 2019 年にも、担保の価格を DEX から読む同じ型の弱点を研究者から報告されていました（[AMM のノート](../amm/#プールの価格を価格の情報源に使う危険)で紹介した、セキュリティ研究者 samczsun 氏の報告です）。

flash loan は、自己資金の無い攻撃者にも大きな資金での操作を可能にしましたが、原因ではありません。原因は、担保の評価に、1 つのトランザクションの中で動かせる DEX のその時点の価格を使ったことです。flash loan が無くても、資金を持つ攻撃者なら同じ手順を実行できます。

担保の評価に使う価格を動かしにくくする方法として、Uniswap v2 は時間で平均した価格を作れるようにしました（[AMM の TWAP](../amm/#twap-と操作のコスト)）。複数の取引所から価格を集めてチェーンに届ける方法は [Oracle](../oracle/) で扱っています。
