# 超解像の学習に使った画像

機械学習のノート「超解像の学習」（projects/ml/notes/ml/super-resolution）で、小さな CNN の学習に使った 48 枚の画像の一覧です。
Wikimedia Commons の秀逸な画像（Category:Featured pictures on Wikimedia Commons）から、CC0・CC BY・CC BY-SA の JPEG を新しい順に取り、幅 1280 画素の縮小版を使いました（2026-12-07 に取得）。

画像は学習にだけ使い、このリポジトリには入れていません（raw/ は git の対象外）。
ファイル名・作者・ライセンス・元のページは manifest.tsv にあります。
取り直すには projects/ml/scripts/notes/super-resolution_gen.py の fetch を実行します（Commons の並びが変わるので、同じ 48 枚になるとは限りません）。
