# アドレスポイズニングの実験（ローカルだけ）

公開のネットワーク・実資産は使いません。偽アドレスの秘密鍵は表示も保存もしません。

## vanity: 偽アドレスを作る時間

本物のアドレスと先頭 p 桁・末尾 s 桁が一致するアドレスを、秘密鍵を順に試して探します（Go、secp256k1 は decred の実装）。

    bash lab/vanity/run.sh        # 1 件を狙う。4〜8 桁、output/runs.jsonl と bench.json
    bash lab/vanity/run_many.sh   # 100 万件のどれかを狙う。8・10・12 桁、output/runs_many.jsonl

計測した PC は AMD Ryzen AI Max+ 395（16 コア 32 スレッド）、Go 1.26.4。計測中は他の重い処理を止めました（output/machine.txt）。
output/lookalike.json は、lab/chain で使った偽アドレス（Anvil の開発用アカウント 1 番と先頭 4 桁・末尾 4 桁が一致）です。

## chain: 履歴に記録を混ぜる手口

Anvil（Foundry 1.7.1）と solc 0.8.28 で、0 トークンの transferFrom、少額の送金、偽トークン、0 ETH、1 wei を送り、
Transfer のログから集めた履歴と、トランザクションから集めた履歴を output/results.json に残します。

    LOOKALIKE=0x70990f9d0f895ee0877b086dfe2086e0be8b79c8 bash lab/chain/run.sh

偽アドレスからの送金は anvil_impersonateAccount で出します（秘密鍵は使いません）。
