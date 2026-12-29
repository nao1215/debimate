---
title: "EIP-7708 - ETH の送金もトークンと同じ Transfer ログに載る"
date: 2026-11-30
draft: false
series: ["技術ノート", "Blockchain Systems"]
tags: ["blockchain", "ethereum", "eip-7708", "indexer", "log", "glamsterdam"]
weight: 33
wrapTables: true
topics: ["Chain Data"]
---

Ethereum では、送金やコントラクトの呼び出しといった操作（トランザクション）を約 12 秒ごとにブロックにまとめます。ETH は Ethereum そのものの通貨です。USDC のようなトークンはチェーン上で動くプログラム（コントラクト）が残高の表を持つ仕組みです。

トークンのコントラクトは残高を動かすたびに `Transfer` というイベントを出します。イベントはトランザクションの実行結果に記録として残り、この記録をログと呼びます。[ウォレット](../wallet/)や取引所は、ログをアドレスで検索して入出金の履歴を作っています。この検索用の表を作るプログラムが[インデクサー](../indexer/)です。

従来、ETH の送金には `Transfer` ログが付きませんでした。コントラクトの中から ETH を送った場合は、ブロックに並ぶトランザクションの一覧にも出ません。見るには実行をたどった記録（trace）をノードに作らせます。

<br>

Ethereum の改善提案（EIP）の 1 つ [EIP-7708](https://eips.ethereum.org/EIPS/eip-7708) は、ETH が動いた時にもトークンと同じ形の `Transfer` ログを出す変更です。要旨は次の 1 文だけです。

> All ETH transfers emit a log.

ETH の送金は全てログを出す、という意味です。EIP-7708 は、全てのノードが同時に規則を切り替える次の更新（[ハードフォーク](../ethereum-hard-forks/)）の Glamsterdam に含まれ、テストネットの Sepolia では 2026 年 10 月 6 日に有効になりました。ローカルのチェーンでコントラクトを経由して ETH を送ると、実行結果をまとめたトランザクションレシート（以下、レシート）に、前は無かった 2 件のログが出ます。

{{< figure src="images/calls.webp" alt="左右に EIP-7708 の前（osaka）と後（amsterdam）。どちらも alice から Wallet へ 1 ETH（トランザクションの value）、Wallet から bob へ 1 ETH（Wallet の中の CALL）が動く。前のトランザクションレシートのログは Executed（Wallet が出したイベント）の 1 件だけ。alice → Wallet はトランザクションの value で読めるが、Wallet → bob を見るには trace が要る。後のログは 0 番 Transfer alice → Wallet 1 ETH、1 番 Transfer Wallet → bob 1 ETH、2 番 Executed の 3 件で、Transfer の 2 件は SYSTEM_ADDRESS（0xff…fe）が出したもの" caption="同じ送金で、EIP-7708 の前後に出るログ" align="center" >}}

図の osaka と amsterdam は、EIP-7708 が入る前後のバージョン名です。増えた 2 件は、alice から Wallet へ、Wallet から bob へという ETH の 2 回の動きに 1 件ずつ付いています。

ただし、残高を動かす ETH の全てがログに載るわけではありません。手数料、失敗した呼び出し、自分宛ての送金にはログが出ません。例えば、Sepolia の 200 ブロックをカウントすると、送る ETH の額（value）が 0 でないトランザクション 2,263 件のうち 61 件では、その value に対応する ETH のログがありませんでした。

<br>

本記事では、インデクサー・ウォレット・取引所で ETH の入出金を扱う人が最初に知りたい問いに、次の順で答えます。

- どの ETH の動きにログが付き、どれに付かないのか
- ETH のログとトークンの Transfer はどう見分けるのか
- 今まで trace でしか見えなかった送金はどれくらいあるのか
- ログだけで残高は合うのか
- 既存のコードは何を直す必要があり、いつから必要なのか

---

### ログが付く ETH の動き

Ethereum のアカウントには、秘密鍵を持つ人が署名して操作する EOA（Externally Owned Account）と、コードを持つコントラクトの 2 種類があります。トランザクションを送れるのは EOA だけで、トランザクションには送る ETH の額を書く value という欄があります。コントラクトはトランザクションで呼ばれた時にコードを実行し、その中で別のアカウントを呼べます。

ETH がアカウントの間で動き、送金ログの対象になるのは、次の 4 つの場面です。EIP-7708 はどの場面でも、0 でない額が別のアカウントに移った時にログを 1 件出します。

| 場面 | 例 | ログが出る時点 |
|---|---|---|
| トランザクションの value | EOA から EOA へ送る | 実行で出る他のログより前 |
| CALL の value | コントラクトのウォレットが送る | ETH が動いた時 |
| CREATE・CREATE2 | 作るコントラクトに ETH を持たせる | ETH が動いた時 |
| SELFDESTRUCT | 残高を指定した受取人に移す | ETH が動いた時 |

CALL はコントラクトが別のアカウントを呼ぶ命令で、呼ぶ時に ETH を付けられます。CREATE と CREATE2 はコントラクトを作る命令、SELFDESTRUCT は自分の残高を受取人に移す命令です。命令ごとの違いは [EVM のノート](../evm/#呼び出しのコンテキスト)で扱いました。

#### ログが付かない動き

上の 4 つでも、額が 0 の時と、送り先が自分の時はログが出ません。どちらも送金自体では残高が変わらないからです。途中で失敗した呼び出しは ETH の移動も取り消されるので、ログも残りません。

上の 4 つに入らない ETH の動きもあります。手数料と、ステーキングの引き出し（withdrawal）です。EIP-7708 の Rationale（設計の理由）によると、手数料はブロックのヘッダーとレシートから、引き出しはブロックの中身から計算できるので、ログにはしません。手数料を毎回ログにするとログの量が大きく増えること、引き出しはトランザクションに付かないのでログを出す場所が無いことも理由に挙がっています。この 2 つは後の「[ログに載らない ETH](#ログに載らない-eth)」の節で扱います。

---

### ログの形

ETH のログは [ERC-20](../erc-20/) のトークンが出す `Transfer` と同じ形です。下は Sepolia のブロック 12,241,840 にあった ETH のログです。

```json
{
  "address": "0xfffffffffffffffffffffffffffffffffffffffe",
  "topics": [
    "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef",
    "0x0000000000000000000000000000000071727de22e5e9d8baf0edac6f37da032",
    "0x00000000000000000000000090080ae4f0d34671f9d160fa33b469f134bbb3b1"
  ],
  "data": "0x000000000000000000000000000000000000000000000000000022d7dab12d40",
  "logIndex": "0x19"
}
```

ログは出したアカウントのアドレス `address`、検索に使える 32 バイトの値を並べた `topics`、それ以外の値を入れる `data` でできています。`topics[0]` はイベントの名前と引数の型 `Transfer(address,address,uint256)` を Keccak-256 でハッシュした値で、ERC-20 の Transfer と同じです。topics の残りには、イベントの引数のうち `indexed` を付けて検索できるようにしたものが入ります。

`topics[1]` が送り主、`topics[2]` が受取人のアドレスで、`data` が wei（ETH の最小単位、1 ETH は 10<sup>18</sup> wei）でカウントした額です。ログの各部分は [EVM のノート](../evm/#イベントとログ)で詳しく扱いました。

トークンと違うのは `address` だけです。`0xff…fe` は [EIP-4788](https://eips.ethereum.org/EIPS/eip-4788) で決まった SYSTEM_ADDRESS で、ブロックを処理する時にノード自身がコントラクトを呼ぶ際の呼び出し元として使われてきました。`address` には、コントラクトのログならそのコントラクトのアドレスが入り、ETH のログならノードが SYSTEM_ADDRESS を記録します。SYSTEM_ADDRESS はコードを持たないので、コントラクトがこのアドレスのログを出すことはできません。そのため、`address` が SYSTEM_ADDRESS の Transfer は ETH のログだと判断できます。

---

### ローカルのチェーンで比べる

EIP-7708 の前後で何が変わるか、ローカルのチェーンで比べました。使ったのは、ローカルで動かす Ethereum のノード [Anvil](https://www.getfoundry.sh/anvil/overview)（[Foundry](https://www.getfoundry.sh/) 1.10.0）です。`--hardfork` では、EIP-7708 が入る前で、実行の規則が 2026 年 11 月時点のメインネットと同じ osaka と、入った後の amsterdam を選べます。amsterdam は Glamsterdam のうちトランザクションを実行する規則を変える側の名前です。外部のネットワークにはつながず、アカウントは Anvil が作るテスト用のものです。

コントラクトで作るウォレットの代わりに、受け取った ETH を別のアドレスに送るだけの Wallet を置きました。

```solidity
contract Wallet {
    event Executed(address to, uint256 value, bool ok);

    function execute(address to, uint256 value) external payable {
        (bool ok, ) = to.call{value: value}("");
        emit Executed(to, value, ok);
    }
}
```

alice（送り主の EOA）が 1 ETH を付けて `execute(bob, 1 ETH)` を呼ぶと、ETH は alice から Wallet へ、Wallet から bob へと 2 回動きます。同じ手順を 2 つのフォークで走らせ、レシートのログと trace を比べました。trace からは、ノードの `debug_traceTransaction` が返す呼び出しの木のうち、ETH を付けた呼び出しだけを取り出しました。

```python
r = send(alice, wallet, calldata("execute(address,uint256)", bob, ETH), ETH)
logs = decode_logs(r)                              # レシートのログ。SYSTEM_ADDRESS の Transfer を ETH として読む
calls = value_calls(r["transactionHash"])          # trace のうち ETH を付けた呼び出し
```

`send` は Anvil にトランザクションを送ってレシートを待つ補助の関数、`decode_logs` と `value_calls` は上の注釈のとおりログと trace を読みやすい形にする関数です。全体は [lab/chain/experiment.py](https://github.com/nao1215/debimate/blob/main/content/notes/blockchain-systems/eip-7708/lab/chain/experiment.py) にあります。最初の図がこのケースの結果です。osaka では Wallet のイベントだけで、amsterdam では ETH の 2 件のログが先に並びました。

#### 9 つのケースにおける結果

Wallet のほかに、受け取ると必ず失敗する宛先、DELEGATECALL を使うプロキシ、ETH を付けてコントラクトを作るコントラクト（Factory）、SELFDESTRUCT で残高を送るコントラクト（Bomb）を置きました。トランザクションごと失敗するケースでは、宛先への送金が失敗したら処理全体を止める別の関数 `executeOrRevert` を呼びました。表の 2 列目は amsterdam で出た ETH のログで、osaka ではどのケースでも ETH のログは 0 件でした。trace は 2 つのフォークで同じです。

| ケース | amsterdam で出た ETH のログ | trace に残った送金の試行 |
|---|---|---|
| alice → bob に 1 ETH | alice → bob | alice → bob |
| alice → bob に 0 ETH | なし | なし |
| alice → alice に 1 ETH | なし | alice → alice |
| Wallet 経由で bob へ | alice → Wallet、Wallet → bob | 同じ 2 件 |
| Wallet から失敗する宛先へ | alice → Wallet | alice → Wallet、Wallet → 宛先（失敗） |
| トランザクションごと失敗 | なし | alice → Wallet、Wallet → 宛先（どちらも取り消し） |
| プロキシ経由で bob へ | alice → Proxy、Proxy → bob | 同じ 2 件 |
| Factory が ETH 付きで作る | alice → Factory、Factory → Child | 同じ 2 件 |
| SELFDESTRUCT で bob へ | Bomb → bob | Bomb → bob |

ログが出たのは、trace のうち成功して残高が動いた所と同じでした。失敗する宛先に送ったケースでは、Wallet は失敗を記録して処理を続け、トランザクション全体は成功しています。それでも、失敗した Wallet → 宛先の ETH にはログが出ません。

プロキシは受け取った呼び出しを DELEGATECALL で Wallet のコードに渡します。DELEGATECALL は、呼ばれた側のコードを呼んだ側のコンテキストで実行する命令です。実行したのは Wallet のコードでも、ETH を払ったのはプロキシの残高なので、ログの送り主は Proxy でした。[Safe](../safe-multisig/) などのウォレットも、利用者ごとのプロキシが共通のコードに DELEGATECALL する形なので、ログの送り主は利用者ごとに置いたプロキシのアドレスになります。

#### ログの番号がずれる

レシートに入るログには、ブロックの中でカウントした通し番号（`logIndex`）が付きます。value に当たる ETH のログは実行で出る他のログより前に入ります。Wallet のケースでは、Wallet が出した `Executed` が osaka では 0 番、amsterdam では 2 番でした。Wallet のコードは bob に送った後に `Executed` を出すので、その送金のログも先に並びます。

トランザクションで最初に出るログをコントラクトのイベントと決め打ちしたコードは、ETH を付けたトランザクションでは別のログを読みます。

---

### Sepolia で見えるようになった送金

Sepolia ではブロック 11,856,337（2026-10-06 13:53:36 UTC）から ETH のログが出ています。直前のブロック 11,856,336 には SYSTEM_ADDRESS のログが 0 件、このブロックには 18 件ありました。

2026 年 11 月 30 日に、公開のノードから直近の 200 ブロックを取得し、topic が Transfer のログをカウントしました。

{{< figure src="images/sepolia.webp" alt="Sepolia のブロック 12,241,840〜12,242,039 の 200 ブロック。上の棒は topics[0] が Transfer を表すログ 14,943 件で、トークンのコントラクト 11,018、ETH（トランザクションの value）2,202、ETH（実行の途中の CALL など）1,723。下の棒は value が 0 でないトランザクション 2,263 件で、value に対応するログが出た 2,202、そのログが出なかったのは失敗した 46 と自分宛ての 15" caption="Sepolia の 200 ブロックでカウントした Transfer のログと、value 付きのトランザクション" align="center" >}}

Transfer のログ 14,943 件のうち、3,925 件（約 26%）が ETH のログでした。そのうち 1,723 件はトランザクションの value ではなく、実行の途中で CALL などが ETH を動かした分です。EIP-7708 の前は、この 1,723 件を見るには trace が必要でした。

実行の途中で ETH を送ったコントラクトのうち、名前が分かる主なものは次のとおりでした。

| 送ったコントラクト | ETH のログ（件） |
|---|---|
| テスト用の ETH を配るコントラクト（faucet） | 642 |
| [ERC-4337](../erc-4337/) の EntryPoint（v0.7 と v0.6） | 124 と 48 |
| L2 への入金を預け先に移す[ブリッジ](../cross-chain-bridge/)（OptimismPortal2） | 51 |

EntryPoint は ERC-4337 で作ったアカウントの操作をまとめて実行するコントラクトです。操作をまとめて送る役（bundler）が手数料を先に払い、EntryPoint が[その分を ETH で返します](../erc-4337/#手数料を払う主体)。

L2 は Ethereum の上に作る別のチェーンで、OptimismPortal2 は利用者が L2 へ入金した ETH を預け先のコントラクト（ETHLockbox）に移していました。EntryPoint が bundler へ返す ETH も、ブリッジが預け先に移す ETH も、トランザクションの value には現れません。EIP-7708 の Motivation では、初期の取引所がコントラクトのウォレットからの入金を扱えなかった、または大きく遅れて扱った例を挙げています。コントラクトのウォレットからの入金も実行の途中で送られる ETH です。

<br>

Sepolia をカウントした図で、下の棒は value が 0 でないトランザクション 2,263 件です。ログが出なかった 61 件は、失敗した 46 件と、自分宛ての 15 件でした。失敗したトランザクションでも、送り主は手数料を払います。しかし ETH の移動は取り消されるので、value のログは出ません。

カウント方法は [lab/sepolia/share.py](https://github.com/nao1215/debimate/blob/main/content/notes/blockchain-systems/eip-7708/lab/sepolia/share.py) にあります。

---

### ログに載らない ETH

ETH のログで入金から送金を差し引いても、アカウントの残高が実際に増減した額と合わないことがあります。下の図は残高を動かすもののうち、ログに載るものと載らないものです。

{{< figure src="images/balance.webp" alt="中央にアカウント。左から入る矢印は、トランザクションで受け取る（ログに載る）、コントラクトの CALL で受け取る（ログに載る）、ステーキングの引き出し（ログに載らない）、手数料の受取人として priority fee を受け取る（ログに載らない）。右へ出る矢印の金額は Wallet を呼んだ alice の例。value で送る（ログに載る、1 ETH）、手数料の基本料金（焼却される、ログに載らない、0.00001313 ETH）、手数料の priority fee（受取人へ、ログに載らない、0.00003645 ETH）" caption="残高を動かすものと、ETH のログに載るもの" align="center" >}}

手数料は、トランザクションが使った gas（計算量の単位）に単価を掛けた額です。単価のうち基本料金（base fee）の分は焼却されて誰の残高にもならず、上乗せの priority fee の分はブロックに書かれた手数料の受取人（fee recipient）に入ります。仕組みは [EIP-1559 のノート](../gas-eip-1559/#base-fee-の焼却と-priority-fee)で扱いました。

ローカルで試した Wallet のケースでは、alice の残高は 1.00004958 ETH 減りましたが、ETH のログにある alice の送金は 1 ETH だけでした。差の 0.00004958 ETH が手数料で、基本料金の 0.00001313 ETH と priority fee の 0.00003645 ETH に分かれます。

ステーキングの引き出しはバリデータ（ブロックの提案や投票をする参加者）の報酬や預けた ETH を指定したアドレスに戻す仕組みです。トランザクションではなく、ブロックにある `withdrawals` の欄から残高に足されます。

<br>

開始時の残高から現在の残高を求めるなら、ETH のログに加えて、次の 3 つを計算に入れる必要があります。

| 計算に入れるもの | 取り出す所 |
|---|---|
| 送ったトランザクションの手数料 | レシートの `gasUsed` × `effectiveGasPrice`（[blob](../blob/) 付きなら `blobGasUsed` × `blobGasPrice` も） |
| そのアカウントへの引き出し | ブロックの `withdrawals` |
| 手数料の受取人なら、受け取った priority fee | ブロックの `miner` と、各トランザクションの priority fee |

EIP-7708 が有効になる前のブロックにも、ETH のログはありません。過去の送金履歴では、取り消された送金を除き、トランザクション自体の送金は value から、実行途中の送金は trace から取る必要があります。

---

### 既存のコードで起きること

ETH のログはトークンの Transfer と topic が同じです。topic だけで Transfer を集めているコードには、EIP-7708 が有効になったブロックから、ETH のログが混ざります。Sepolia の 200 ブロックでは、topic が Transfer であるログの約 26% がこれでした。

#### トークンとして扱う

Transfer を出したアドレスをトークンとみなし、名前を `symbol()` で、表示の時に小数点を何桁ずらすかを `decimals()` で取得するコードがあります。SYSTEM_ADDRESS はコードを持たないので、Sepolia で `decimals()` を呼ぶと、エラーではなく空の値（`0x`）が返りました。空の値を 0 として読めば、小数点をずらさないので、1 ETH を wei のまま 10<sup>18</sup> と表示します。

#### topic の数で種類を分ける

1 つずつ番号で区別するトークン（NFT）の規格 [ERC-721](../erc-721/) も、同じ topic の Transfer を出します。ERC-721 は NFT の番号を `indexed` の引数にするので topic が 4 つになり、ERC-20 は 3 つです。

この数で ERC-20 と NFT を分けるコードは、topic が 3 つの ETH のログを ERC-20 に分けます。「ログの形」の節で引いたログを含む Sepolia のトランザクションには、NFT の Transfer（topic が 4 つ）と ETH のログ（3 つ）が 1 件ずつ入っていました。

#### ETH を 2 回カウントする

トランザクションの value や trace から ETH の履歴を作っているインデクサーが、ログも取り込むと、同じ送金を 2 回カウントします。ブロックの範囲ごとに、どちらか一方から作る必要があります。

<br>

ETH のログをトークンの Transfer と取り違える問題は、`address` で分ければ避けられます。下は Transfer のログを分ける関数です。

```python
SYSTEM_ADDRESS = "0xfffffffffffffffffffffffffffffffffffffffe"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"

def classify(log):
    if not log["topics"] or log["topics"][0] != TRANSFER:
        return None
    if log["address"].lower() == SYSTEM_ADDRESS:
        return "ETH"
    return "ERC-721" if len(log["topics"]) == 4 else "ERC-20"
```

あるアドレスに入った ETH だけが必要なら、ノードにログを検索させる `eth_getLogs` で、`address` に SYSTEM_ADDRESS、`topics` に `[TRANSFER, null, 宛先を 32 バイトに広げた値]` を指定します。`null` は、その位置の値を問わないという指定です。トランザクションの value による入金も、コントラクトからの入金も、この 1 つのクエリで返ります。

---

### 切り替えの前に確かめること

EIP-7708 が有効になるのは、Glamsterdam が有効になったブロックからです。2026 年 11 月 30 日時点で有効なのは Sepolia だけです。もう 1 つのテストネット Hoodi とメインネットでは、最新のブロックにまだ ETH のログがありません。

Hoodi は [10 月 26 日に有効になる予定](https://blog.ethereum.org/en/2026/10/16/glamsterdam-hoodi-announcement)でしたが、[延期の告知](https://blog.ethereum.org/en/2026/10/22/glamsterdam-hoodi-delay)で新しい日付は未定になり、メインネットの日付も決まっていません。EIP-7708 自体も最終確認の段階（Last Call）のままです。

<br>

ETH の入出金を扱うシステムを作る人は、ネットワークごとに有効になったブロックの番号を持ち、その前は value と trace、その後はログ、と履歴の作り方を分けます。Transfer のログは `address` で ETH とトークンに分け、topic や topic の数だけで分けているコードを探して直します。残高の照合では、支払手数料を引き、受取分の priority fee とステーキングの引き出しを足します。

利用者の取引履歴をログから作るウォレットでは、1 wei のような少額で ETH を送った記録も、ログとして履歴に入るようになります。他人が少額を送って履歴に偽アドレスを混ぜる[アドレスポイズニング](../address-poisoning/)では、少額でトークンを送った記録を隠す処理が使われてきました。ETH のログにも同じ処理が必要です。
