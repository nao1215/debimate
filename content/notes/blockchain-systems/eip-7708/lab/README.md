# EIP-7708 の実験

## chain: EIP-7708 の前後のログ（ローカルだけ）

Anvil（Foundry 1.10.0）を `--hardfork osaka` と `--hardfork amsterdam` で 1 つずつ起動し、同じ 9 つのケースを送って、
トランザクションレシートのログと trace（`debug_traceTransaction` の callTracer）を output/results_osaka.json・results_amsterdam.json に残します。
公開のネットワーク・実資産は使いません。アカウントは Anvil の開発用のものです。

    bash lab/chain/run.sh

amsterdam には EIP-7708 のほかに gas の規則を変える EIP も入っているので、gasUsed は 2 つのフォークで違います。
本文では gas の差を EIP-7708 の効果として扱っていません。

## sepolia: 公開のテストネットで数える

公開のノード（既定は https://ethereum-sepolia-rpc.publicnode.com 、`SEPOLIA_RPC` で変えられます）に読み取りの JSON-RPC だけを送ります。
呼び出しの間に 0.2 秒あけています。

    python3 lab/sepolia/activation.py            # Glamsterdam の有効化時刻を跨ぐブロックを探し、前後 3 ブロックを数える → output/activation.json
    FROM=12241840 BLOCKS=200 python3 lab/sepolia/share.py   # 200 ブロックの Transfer ログを分ける → output/share.json

output/entrypoint_tx.json は、本文で引いた ETH のログを含むトランザクションのレシートの抜粋です（2026-11-30 に取得）。
