---
title: "Diffusion Model - ノイズを予測して引く処理を繰り返して絵を作る"
date: 2026-11-11
draft: false
series: ["技術ノート", "Generative AI"]
tags: ["generative-ai", "image-generation", "diffusion"]
weight: 5
wrapTables: true
topics: ["Image Generation"]
---

拡散モデル（diffusion model）は、画像に少しずつノイズを足していく過程の逆向きをたどるように学習したモデルです。生成の時は、ノイズだけの状態から少しずつノイズを取り除いて画像を作ります。

[DDPM の論文](https://arxiv.org/abs/2006.11239)（Denoising Diffusion Probabilistic Models、2020 年）がこの方法で高い品質の画像を示し、[SDXL](https://arxiv.org/abs/2307.01952)（Stable Diffusion XL）もこの仕組みで動いています。

ノイズを取り除く 1 回の計算をステップと呼び、k ステップ目は k 回の計算を終えた後を指します。以下は、[ComfyUI](https://github.com/Comfy-Org/ComfyUI)（ノードをつないで画像生成の処理を組む OSS）で 28 ステップの生成を途中で止めた時の状態（上段、図の `x_k`）と、予測した完成図（下段、図の `x0_hat`）を画像に戻して並べたものです。下段は、k 回目の計算でモデルが出した予測から計算しています。この予測の入力は、k − 1 回の計算を終えた状態です。

図の「潜在表現」と、画像に戻す VAE は次の節で説明します。0 ステップ目は、まだモデルを呼んでいないので予測がありません。実験の条件（チェックポイントやプロンプト）は、後の「ステップ数を変える」にまとめました。

{{< figure src="images/diffusion_trajectory.webp" alt="上段は 0、2、4、7、10、14、20、28 ステップ目の潜在表現を画像に戻したもの。14 ステップ目まで画面の大半が色の粒のノイズで、20 ステップ目で雲と崖が粒の中に見え、28 ステップ目で灯台と夕焼けの海の絵になる。下段はモデルの予測から計算した完成図で、2 ステップ目で既に夕焼けの空と水平線がぼやけて現れ、7 ステップ目で崖と灯台、10 ステップ目以降は完成図とほぼ同じ配置になる" caption="途中の状態にモデル入力と同じ倍率を掛けて画像に戻したもの（上段）と、各ステップの更新に使った予測から計算した画像（下段）" align="center" >}}

上段は 14 ステップ目でも粒が大半で、20 ステップ目でようやく雲と崖が粒の中に見えます。一方で、下段は 2 ステップ目で既に夕焼けの空と水平線の配置が出ています。モデルが毎回出しているのは「今の状態に含まれるノイズはこれだ」という予測で、そこから完成図の全体も計算できます（式は後の節で示します）。ステップが進むほど、その予測がはっきりしていきます。

<br>

本記事では、画像生成を使っていても中身を知らないエンジニアに向けて、SDXL と ComfyUI を例に拡散モデルの基本を説明します。ComfyUI のソースとローカルで生成した画像から、次の疑問を順に確認します。

- ノイズを足すと、潜在表現の中身はどう変わるのか。
- モデルは何を予測し、その予測からどう次の状態を作るのか。
- ノイズの大きさの列とステップ数は、何を決めているのか。
- VAE とプロンプトは、どこで効くのか。

学習の手順の細部、UNet の内部構造、[ControlNet](../controlnet/) のような追加の条件は説明しません。img2img の denoise、LoRA、プロンプトの重み付けは、それぞれ [img2img Denoise](/notes/generative-ai/img2img-denoise/)、[LoRA](/notes/generative-ai/lora/)、[Prompt Weighting](/notes/generative-ai/prompt-weighting/) のノートで扱っています。

---

### 全体の流れ

SDXL で 1 枚を描く時に使う部品と、データの流れは次の通りです。

{{< figure src="images/diffusion_pipeline.webp" alt="プロンプトはテキストエンコーダーで語ごとのベクトルになり、ノイズを予測する UNet に渡る。UNet とサンプラーは潜在空間で 28 回更新を繰り返す。繰り返しの入口は seed から作ったノイズで、出口の潜在表現は VAE のデコーダーで 1024 × 1024 の画像になる" caption="SDXL で 1 枚を描く時の部品の流れ" align="center" >}}

SDXL は [Latent Diffusion Model](https://arxiv.org/abs/2112.10752)（LDM）の構成で、画素の上ではなく、[VAE](https://arxiv.org/abs/1312.6114)（Variational Autoencoder）で画像を縮小した潜在表現（latent）の上でノイズを取り除きます。1024 × 1024 の画像を縮小した潜在表現は、128 × 128 の各位置に 4 つの数を持つ配列です。

テキストエンコーダー（text encoder）はプロンプトを語ごとのベクトルに変え、ノイズを予測する [UNet](https://arxiv.org/abs/1505.04597) が各ステップでそれを参照します。UNet の予測を使って、ノイズを少し引いた次の状態を計算する手順をサンプラーと呼びます。

繰り返しの入口は seed（シード値）から作ったノイズで、出口では VAE のデコーダー（decoder）が潜在表現を画像に戻します。図の σ は、次の節で説明するノイズの大きさです。

本記事の実験で読み込んだチェックポイントのファイルには、UNet・テキストエンコーダー 2 つ・VAE の重みが全て入っています。

---

### ノイズを足す過程

まずは、モデルを作る学習の時の話です。学習では、手持ちの画像（正解の画像）を VAE のエンコーダー（encoder）で潜在表現にし、それにノイズを足します。ComfyUI は、ノイズの大きさを σ（シグマ）という 1 つの数で表し、[Karras 氏らの論文](https://arxiv.org/abs/2206.00364)（EDM、2022 年）の書き方で次のようにノイズを足します。

```text
x = x_0 + σ × eps
```

この式の `x_0` は正解の画像から作った潜在表現で、最初の図で k = 0 とした生成開始時の状態とは異なります。`eps` は[標準正規分布](/ml/math/probability-distributions/)のノイズです。SDXL は学習でノイズの大きさを 1000 通り（1000 段）に分けていて、σ は 0.0292 から 14.6146 までです。なお、生成の時は、ステップ数と同じ数の σ を大きい側から順に使います（どの σ を使うかは、σ の並びを決めるスケジューラーで決まります）。

ノイズを足した状態には、サンプラーが持つ `x` と、モデルに渡す入力の 2 つの形があります。生成の時にサンプラーが持って更新していくのは、この `x` です。ただし σ が大きいと `x` の値の幅も大きくなるので、モデル（UNet）に渡す直前にだけ `x` を `sqrt(1 + σ²)` で割り、値の幅がほぼ一定の入力にします。モデルがその形の入力で学習しているためです（DDPM の論文の式との対応は下の補足に載せました）。

割った後、潜在表現 `x_0` に掛かる係数は `1 / sqrt(1 + σ²)`、ノイズに掛かる係数は `σ / sqrt(1 + σ²)` です。下の図は、2 つの係数と、その σ で実際にノイズを足した画像です。

{{< figure src="images/diffusion_noise_mix.webp" alt="上に、σ 0.03、0.37、0.72、1.52、2.54、6.51、11.74 でノイズを足した灯台の絵を左から並べ、下のグラフの同じ σ の点へ線でつなぐ。グラフの横軸は対数目盛の σ で、潜在表現に掛かる係数は σ 0.37 で 0.94、1.52 で 0.55、6.51 で 0.15 と下がり、ノイズに掛かる係数は逆に 1 へ上がる。σ 0.37 では灯台と雲がはっきり見え、1.52 では雲の橙色の塊と崖の位置だけが分かり、6.51 以上ではノイズだけになる" caption="σ と、潜在表現・ノイズに掛かる係数" align="center" >}}

先に消えるのは灯台の窓や波の筋のような細部で、雲と崖の大きな塊は σ 1.52（潜在表現の係数 0.55）でもまだ見えます。σ 6.51（係数 0.15）では、目で分かる形は残っていません。σ が下がる順に見ると、この図では右から左、最初の上段では左から右です。

図の画像は、28 ステップで描き終えた潜在表現に σ を変えてノイズを足し、`1 / sqrt(1 + σ²)` を掛けてから VAE で画像に戻したものです。最初に示した図の上段も、同じく割った後の形で画像に戻しています。

なお、生成は描く画像がまだない状態から始めるので、`x_0` を 0 として、seed から作ったノイズだけを置きます。ただし、ComfyUI はこのノイズを上の式の σ 倍ではなく、`sqrt(1 + σ²)` 倍（最大の σ 14.6146 なら約 14.65 倍）にします。割った後のモデルへの入力が、ちょうど標準正規分布のノイズになります（[ComfyUI の実装](https://github.com/Comfy-Org/ComfyUI/blob/v0.35.0/comfy/model_sampling.py#L39-L47)）。

<br>

<details>
<summary>DDPM の論文の式と、ComfyUI の実装との対応</summary>

DDPM の論文の式 (4) は、ノイズを足す段を `t`（SDXL では 0〜999）として、`t` 段目の状態の分布を表しています。論文の 3.2 節の書き換えでは、次の形になります。`abar_t`（論文の ᾱ_t）は `t` が進むほど 0 に近づく係数です。

```text
x_t = sqrt(abar_t) × x_0 + sqrt(1 − abar_t) × eps
```

`σ = sqrt((1 − abar_t) / abar_t)` と置くと `sqrt(abar_t) = 1 / sqrt(1 + σ²)` なので、`x_t` は本文の `x` を `sqrt(1 + σ²)` で割ったものと同じです。ComfyUI は σ をこの式で求め（[comfy/model_sampling.py の 180 行目](https://github.com/Comfy-Org/ComfyUI/blob/v0.35.0/comfy/model_sampling.py#L180)）、モデルに渡す直前に [calculate_input](https://github.com/Comfy-Org/ComfyUI/blob/v0.35.0/comfy/model_sampling.py#L31-L33) で `sqrt(1 + σ²)` で割ります。

図の画像は、サンプラーに長さ 1 の σ の列を渡して作りました。この時 ComfyUI はモデルを呼ばず、ノイズを足す処理（[noise_scaling](https://github.com/Comfy-Org/ComfyUI/blob/v0.35.0/comfy/model_sampling.py#L39-L47)）の結果だけを（潜在表現の単位に戻して）返します。

</details>

<br>

---

### モデルはノイズを予測する

学習では、ランダムに選んだ段の σ で正解の画像から作った潜在表現にノイズ `eps` を足し、できた `x` を `sqrt(1 + σ²)` で割ってモデルに渡し、足した `eps` を当てさせます（DDPM の論文の Algorithm 1）。予測と本当のノイズの[差の 2 乗](/ml/ml/loss-functions/)が小さくなるように[重みを更新する](/ml/ml/backpropagation/)ので、モデルの出力は「この中のノイズの推定値 `eps_hat`」になります。

ノイズの推定値が分かれば、`x = x_0 + σ × eps` を逆に解いて、完成図の推定値 `x0_hat = x − σ × eps_hat` も計算できます（[ComfyUI の実装](https://github.com/Comfy-Org/ComfyUI/blob/v0.35.0/comfy/model_sampling.py#L35-L37)）。最初に示した図の下段は、この `x0_hat` です。

<br>

ノイズが大きい段の `x0_hat` がぼやけるのは、モデルの性能が低いからだけではありません。理想的な予測でもぼやけます。ノイズが大きいと、今の `x` と矛盾しない完成図の候補がたくさんあります。2 乗の誤差を最小にする予測は、それらの候補の平均に近づくので、細部が消えた絵になります。例えば候補が「灯台が左」と「灯台が右」の 2 つなら、どちらかに賭けるより、両方に薄い灯台がある絵の方が平均の誤差は小さくなります。EDM の論文の Figure 1 も、ノイズが大きいほど、2 乗の誤差を最小にするノイズ除去の結果が学習データ全体の平均に近づくことを示しています。

---

### サンプラーが少しずつ引く

モデルが 1 回で完成図を予測できるなら、最初のステップで `x0_hat` を答えにすればよいと思うかもしれません。しかし、σ の大きい段の `x0_hat` は、最初に示した図で下段の 2 ステップ目（1 ステップ目を終えた σ 11.7 の状態から出した予測）のように、ぼやけた平均の絵です。そこで、サンプラーは少しだけノイズを引いて、小さくなった σ の段で予測し直します。

サンプラーのコードに渡る `model` は、UNet が出した `eps_hat` を上の式で `x0_hat` に直して返します。以下は、ComfyUI の [euler サンプラー](https://github.com/Comfy-Org/ComfyUI/blob/v0.35.0/comfy/k_diffusion/sampling.py#L190-L212)の抜粋です（ノイズを足し直す `s_churn` の分岐と、プレビューに `denoised` を渡す `callback` の行は省きました）。

```python
# comfy/k_diffusion/sampling.py の sample_euler から抜粋（v0.35.0）
for i in trange(len(sigmas) - 1, disable=disable):
    sigma_hat = sigmas[i]
    denoised = model(x, sigma_hat * s_in, **extra_args)   # x0_hat = x − σ × eps_hat
    d = to_d(x, sigma_hat, denoised)                      # (x − x0_hat) / σ、つまり eps_hat
    dt = sigmas[i + 1] - sigma_hat
    x = x + d * dt
```

`x − x0_hat` は `σ × eps_hat` なので、`d` はノイズの推定値 `eps_hat` と同じです。代入すると、次の状態は `x0_hat + σ_{i+1} × eps_hat` になります。予測した完成図に、予測したノイズを次の段の大きさまで縮小して乗せ直した状態です。図にすると、今の状態から予測 `x0_hat` へ向かう直線の上を次の σ まで進むことになります。

{{< figure src="images/diffusion_euler_step.webp" alt="横軸は σ で、左の σ_i から右の 0 へ進む。縦軸は説明用の 1 次元の状態。今の状態 x から 1 回目の予測 x0_hat（σ 0 の位置の四角）へ点線を引き、その線の上を σ_{i+1} まで矢印で進んだ点が次の状態になる。次の状態から 2 回目の予測へ別の点線を引き、σ_{i+2} まで進む。この例では 2 回目の予測が変わり、点線の傾きも変わる" caption="euler の 1 ステップ：予測へ向かう直線の上を次の σ まで進む" align="center" >}}

予測はステップごとに出し直すので、図の例では 2 ステップ目で進む向きも変わります。次の σ を 0 にすれば、更新後の `x` は `x0_hat` と一致します。EDM の論文でも、σ を 0 まで 1 回で進めると、ノイズ除去の出力と一致すると述べられています。

<br>

ComfyUI でプレビューを有効にした時（起動オプションの `--preview-method` か、画面の設定）に出るのも、`x` ではなくこの `x0_hat` です（[samplers.py の 1003 行目](https://github.com/Comfy-Org/ComfyUI/blob/v0.35.0/comfy/samplers.py#L1003)）。プレビューが「ぼやけた下書きが少しずつ締まる」ように見えるのは、予測がはっきりしていく様子を見ているからです。

<br>

<details>
<summary>最初の図の作り方（lab/wf.py の抜粋）</summary>

最初の図は、このループを途中で止めて作りました。ComfyUI の `SplitSigmas` で 28 ステップの σ の列の先頭 `k + 1` 個だけを切り出し、`SamplerCustom` に渡しています。`SamplerCustom` の 2 つ目の出力は、最後のステップの `x0_hat` です。以下は、送ったワークフローを組み立てる [lab/wf.py](https://github.com/nao1215/debimate/blob/main/content/notes/generative-ai/diffusion-model/lab/wf.py) の抜粋です。

```python
# lab/wf.py の partial() から抜粋。1〜5 はモデル・プロンプト・空の潜在表現を作るノード
wf["10"] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}}
wf["11"] = {"class_type": "BasicScheduler", "inputs": {
    "model": ["1", 0], "scheduler": "normal", "steps": steps, "denoise": 1.0}}   # steps = 28
wf["12"] = {"class_type": "SplitSigmas", "inputs": {"sigmas": ["11", 0], "step": k}}
wf["13"] = {"class_type": "SamplerCustom", "inputs": {
    "model": ["1", 0], "add_noise": True, "noise_seed": SEED, "cfg": CFG,
    "positive": ["3", 0], "negative": ["4", 0], "sampler": ["10", 0],
    "sigmas": ["12", 0], "latent_image": ["5", 0]}}
# 出力 0 の x_k は 1/sqrt(1 + σ_k²) を掛けてから、出力 1 の x0_hat はそのまま VAEDecode に渡す
wf["14"] = {"class_type": "LatentMultiply", "inputs": {"samples": ["13", 0], "multiplier": scale}}
```

</details>

<br>

---

### σ の列とステップ数

サンプラーが 1 ステップの計算の仕方を決めるのに対して、28 ステップで使う 29 個の σ の並び（末尾は 0）を決めるのがスケジューラーです。本記事の実験で使った `normal` は、学習で使う 1000 段の σ から、大きい側の端から小さい側の端まで、段の番号が等間隔になるように選んで並べます（端数の時は、前後にある段の log σ を補間します）（[ComfyUI の実装](https://github.com/Comfy-Org/ComfyUI/blob/v0.35.0/comfy/samplers.py#L671-L693)）。段の番号と σ の関係は一様ではないので、σ は前半で大きく下がります。

`karras` は、EDM の論文の式 (5) で、σ の小さい側にステップを多く配ります。そのぶん、1〜10 ステップ目は `normal` より大きい σ に留まります（[ComfyUI の実装](https://github.com/Comfy-Org/ComfyUI/blob/v0.35.0/comfy/k_diffusion/sampling.py#L23-L29)）。

{{< figure src="images/diffusion_schedule.webp" alt="左は 28 ステップの σ を対数目盛で描いたもの（末尾の 0 は対数目盛に描けないので省いた）。normal と karras はどちらも 14.6 から始まり、ほぼ一定の割合で下がる。normal は最後の 1〜2 ステップで急に落ちる。karras は 11〜26 ステップ目で normal より小さく、27 ステップ目で同じ値になる。右は潜在表現に掛かる係数で、0.07 から 1 に向かって上がり、karras は 15〜20 ステップ目で normal より早く 1 に近づく" caption="28 ステップの σ と、潜在表現に掛かる係数" align="center" >}}

左のグラフは対数目盛なので、ほぼ直線に見えても、前半で σ の値を大きく下げ、後半は小さな σ の間を細かく刻んでいます。右のグラフの係数で見ると、`normal` では 14 ステップ目で 0.55 です。最初の図で 10〜14 ステップ目から下段の配置がほとんど変わらないのは、この辺りで大きな形が決まっているためだと考えられます。

<br>

<details>
<summary>σ の列を NumPy でコピーしたコード（lab/schedule.py の抜粋）</summary>

以下は、Python の数値計算ライブラリ [NumPy](https://numpy.org/) でこの 2 つをコピーした [lab/schedule.py](https://github.com/nao1215/debimate/blob/main/content/notes/generative-ai/diffusion-model/lab/schedule.py) の中心部分です。

```python
# lab/schedule.py から抜粋。ModelSamplingDiscrete と同じ 1000 段の sigma
betas = np.linspace(0.00085 ** 0.5, 0.012 ** 0.5, 1000, dtype=np.float64) ** 2
alphas_cumprod = np.cumprod(1.0 - betas)
SIGMAS = ((1 - alphas_cumprod) / alphas_cumprod) ** 0.5

def normal(steps):       # 段 999 から 0 を等間隔に取り、log sigma を補間する。末尾に 0
    ts = np.linspace(999, 0, steps, dtype=np.float32).astype(np.float64)
    return np.append(sigma(ts), 0.0)

def karras(steps, rho=7.0):
    ramp = np.linspace(0, 1, steps)
    lo, hi = SIGMA_MIN ** (1 / rho), SIGMA_MAX ** (1 / rho)
    return np.append((hi + ramp * (lo - hi)) ** rho, 0.0)
```

この 2 つの関数が返す σ の列が ComfyUI 自身の `calculate_sigmas` と小数 4 桁まで一致することは、ComfyUI のコードを CPU で呼ぶ [lab/check_schedule_comfy.py](https://github.com/nao1215/debimate/blob/main/content/notes/generative-ai/diffusion-model/lab/check_schedule_comfy.py) で確認しました。

</details>

#### ステップ数を変える

本記事の実験は、SDXL 系のチェックポイントで、1024 × 1024、seed を固定、CFG（プロンプトの効きの強さ）5.5、28 ステップを基準に描きました。原則、基準から値を 1 つずつ変えて比べます。

<br>

<details>
<summary>実験の条件（チェックポイント・プロンプト・環境）</summary>

- チェックポイント: waiIllustriousSDXL_v170.safetensors、seed: 20261111、サンプラー: euler、スケジューラー: normal
- プロンプト: `masterpiece, best quality, no humans, scenery, lighthouse, cliff, ocean, sunset, orange sky, cloud, horizon, waves`
- ネガティブプロンプト: `lowres, worst quality, bad quality, low quality, jpeg artifacts, blurry, text, signature, watermark, logo, 1girl, 1boy, person`
- ComfyUI 0.35.0、PyTorch 2.12.0a0+rocm7.13、GPU は AMD Radeon 8060S（2026-11-11）。手順は [lab/README.txt](https://github.com/nao1215/debimate/blob/main/content/notes/generative-ai/diffusion-model/lab/README.txt)

</details>

<br>

ステップ数は、この列で隣り合う σ の間を進む回数です。ステップ数を増やすと、同じ σ の範囲をより細かく刻みます。seed・プロンプト・サンプラー（euler）・スケジューラー（normal）を固定し、ステップ数だけを変えて最後まで生成しました。

<div style="display:flex;justify-content:center;gap:8px;margin:1.5rem 0">
<figure style="margin:0;flex:0 1 180px;min-width:0"><img src="images/steps_08.webp" alt="8 ステップ。灯台と雲と崖の配置は 28 ステップとほぼ同じ。崖の輪郭と波の形が少し違う" width="320" height="320" loading="lazy" style="width:100%;height:auto;margin:0"><figcaption style="margin:4px 0 0;text-align:center;font-weight:normal;font-size:14px">8 ステップ・8.5 秒</figcaption></figure>
<figure style="margin:0;flex:0 1 180px;min-width:0"><img src="images/steps_16.webp" alt="16 ステップ。同じ配置で、崖の輪郭が少し違う" width="320" height="320" loading="lazy" style="width:100%;height:auto;margin:0"><figcaption style="margin:4px 0 0;text-align:center;font-weight:normal;font-size:14px">16 ステップ・15.6 秒</figcaption></figure>
<figure style="margin:0;flex:0 1 180px;min-width:0"><img src="images/steps_28.webp" alt="28 ステップ。最初の図の最後と同じ画像" width="320" height="320" loading="lazy" style="width:100%;height:auto;margin:0"><figcaption style="margin:4px 0 0;text-align:center;font-weight:normal;font-size:14px">28 ステップ・26.7 秒</figcaption></figure>
<figure style="margin:0;flex:0 1 180px;min-width:0"><img src="images/steps_50.webp" alt="50 ステップ。同じ配置で、沖に小さな岩と灯台のような影が増える" width="320" height="320" loading="lazy" style="width:100%;height:auto;margin:0"><figcaption style="margin:4px 0 0;text-align:center;font-weight:normal;font-size:14px">50 ステップ・46.4 秒</figcaption></figure>
</div>

8 ステップでも、灯台・雲・崖の配置は 28 ステップとほぼ同じでした。変わったのは崖の輪郭や波の形のような細部です（縮小した図では見えにくいですが、元の 1024 × 1024 の画像では、50 ステップで沖に小さな岩が増えています）。この実験では、ステップを増やしても絵が「より完成に近づく」わけではなく、同じ出発点のノイズからの道筋を細かく刻み直した結果、細部が少し違う絵になります。

時間は、ステップ数にほぼ比例しました。UNet を呼ぶ回数がステップ数と同じだからです（プロンプトの効きを強める CFG があると、1 ステップで 2 つの予測を計算します）。

<br>

<details>
<summary>全ての依頼の実行時間（lab/output_runs.txt）</summary>

実行時間は ComfyUI が記録した `execution_start` から `execution_success` までです。同じ ComfyUI に別の作業の依頼も入っていたので、表の右端には、依頼を送る直前の GPU 使用率と load average を記録しました。

```text
$ python3 summarize.py
experiment  condition                        seconds  load_before(gpu%, load1m)
trajectory  k= 0 sigma=14.6146               1.65  99, 8.35
trajectory  k= 2 sigma= 9.5436               4.66  31, 10.76
trajectory  k= 4 sigma= 6.5064               5.65  20, 12.7
trajectory  k= 7 sigma= 3.9291               8.51  52, 12.0
trajectory  k=10 sigma= 2.5388              11.16  93, 13.28
trajectory  k=14 sigma= 1.5192              15.10  55, 12.16
trajectory  k=20 sigma= 0.7194              20.50  20, 14.34
trajectory  k=28 sigma= 0.0000              27.58  53, 9.38
steps       steps_08                           8.50  14, 6.68
steps       steps_16                          15.56  90, 6.93
steps       steps_28                          26.72  58, 7.37
steps       steps_50                          46.43  15, 7.07
samplers    sampler_euler_ancestral           26.59  74, 6.59
samplers    sampler_dpmpp_2m_karras           26.44  15, 8.26
cfg         cfg_1.0                           13.53  21, 10.1
cfg         cfg_9.0                           26.08  60, 6.32
rerun       rerun_steps_28                    26.17  14, 6.73  identical_to_steps_28=True identical_to_trajectory_x_28=True
```

</details>

#### サンプラーを変える

サンプラーを変えると、予測から次の状態を作る計算が変わります。同じ 28 ステップでも、絵が変わりました。右端はスケジューラーも変えています。

<div style="display:flex;justify-content:center;gap:8px;margin:1.5rem 0">
<figure style="margin:0;flex:0 1 200px;min-width:0"><img src="images/steps_28.webp" alt="euler と normal の 28 ステップ" width="320" height="320" loading="lazy" style="width:100%;height:auto;margin:0"><figcaption style="margin:4px 0 0;text-align:center;font-weight:normal;font-size:14px">euler・normal</figcaption></figure>
<figure style="margin:0;flex:0 1 200px;min-width:0"><img src="images/sampler_euler_ancestral.webp" alt="euler_ancestral。左に高い崖がそびえ、その上に灯台が立つ別の構図になる" width="320" height="320" loading="lazy" style="width:100%;height:auto;margin:0"><figcaption style="margin:4px 0 0;text-align:center;font-weight:normal;font-size:14px">euler_ancestral・normal</figcaption></figure>
<figure style="margin:0;flex:0 1 200px;min-width:0"><img src="images/sampler_dpmpp_2m_karras.webp" alt="dpmpp_2m と karras。euler とほぼ同じ配置で、雲と灯台の位置がわずかにずれる" width="320" height="320" loading="lazy" style="width:100%;height:auto;margin:0"><figcaption style="margin:4px 0 0;text-align:center;font-weight:normal;font-size:14px">dpmpp_2m・karras</figcaption></figure>
</div>

`dpmpp_2m`（[DPM-Solver++](https://arxiv.org/abs/2211.01095) に基づくサンプラー）は、前のステップの予測も使って次の状態を計算します。ここでは `dpmpp_2m` とよく組み合わせる `karras` も同時に変えたので、2 つの効果は分けていません。それでも配置は euler とほぼ同じでした。出発点のノイズが同じで、どちらも途中でノイズを足さないためと考えられます。

一方で、`euler_ancestral` は、各ステップで次の σ より少し小さい σ まで進めてから、新しいノイズを足して次の σ に戻します（[ComfyUI の実装](https://github.com/Comfy-Org/ComfyUI/blob/v0.35.0/comfy/k_diffusion/sampling.py#L68-L75)）。途中で足すノイズの分だけ道筋が変わるので、seed が同じでも崖の形から別の絵になりました。

---

### 潜在表現と VAE

ここまでの `x` は全て潜在表現です。SDXL の VAE のエンコーダーは、画像の縦横を 3 回半分にして 8 分の 1 にし、各位置を 4 つの数で表します。1024 × 1024 の画像が RGB で持つ 3,145,728 個の値が、65,536 個になり、48 分の 1 です。UNet は全てのステップでこの小さな配列を扱うので、画素の上で同じ処理をするより計算が軽くなります。これが LDM の論文の狙いです。

潜在表現は数の配列ですが、中身は小さな画像に近いものです。28 ステップで描き終えた潜在表現を ComfyUI の `SaveLatent` で保存し、ComfyUI がプレビューに使う一次式（[latent_formats.py の SDXL の latent_rgb_factors](https://github.com/Comfy-Org/ComfyUI/blob/v0.35.0/comfy/latent_formats.py#L37-L48)）で 4 つの数を RGB に直しました（[lab/latent_preview.py](https://github.com/nao1215/debimate/blob/main/content/notes/generative-ai/diffusion-model/lab/latent_preview.py)）。

下のコードの `0.13025` は、VAE のエンコーダーの出力（潜在表現）をサンプラーに渡す前に掛ける係数です（[samplers.py の 1224 行目](https://github.com/Comfy-Org/ComfyUI/blob/v0.35.0/comfy/samplers.py#L1224)）。`SaveLatent` は掛ける前の値を保存するので、ここで掛け直しています。

```python
# lab/latent_preview.py から抜粋。lat は保存した潜在表現 [4, 128, 128]
x = lat * 0.13025                                  # SDXL.scale_factor。モデルが扱う単位に揃える
rgb = np.einsum("chw,cr->hwr", x, RGB) + BIAS      # 4 つの数に 4 × 3 の係数を掛けて RGB にする
img = (np.clip((rgb + 1) / 2, 0, 1) * 255).astype(np.uint8)
```

```text
$ python3 latent_preview.py final.latent latent_rgb.png
shape [4, 128, 128] values 65536 vs pixels 3145728 ratio 48
```

<div style="display:flex;justify-content:center;gap:8px;margin:1.5rem 0">
<figure style="margin:0;flex:0 1 256px;min-width:0"><img src="images/latent_rgb.webp" alt="潜在表現 128 × 128 を一次式で RGB にしたもの。画素の粗いモザイクだが、灯台、雲、崖、波の配置と色が分かる" width="256" height="256" loading="lazy" style="width:100%;height:auto;margin:0;image-rendering:pixelated"><figcaption style="margin:4px 0 0;text-align:center;font-weight:normal;font-size:14px">潜在表現を一次式で RGB に（128 × 128）</figcaption></figure>
<figure style="margin:0;flex:0 1 256px;min-width:0"><img src="images/x_28.webp" alt="同じ潜在表現を VAE のデコーダーで戻した 1024 × 1024 の画像。灯台の窓や波の筋まで描かれる" width="320" height="320" loading="lazy" style="width:100%;height:auto;margin:0"><figcaption style="margin:4px 0 0;text-align:center;font-weight:normal;font-size:14px">VAE のデコーダーで戻した画像</figcaption></figure>
</div>

4 つの数に係数を掛けて足しただけで、灯台・雲・崖の配置と色まで分かります。構図と色は拡散モデルが潜在空間で決めていて、VAE のデコーダーは 8 倍の解像度の細部を描き起こす役割と言えます。[LDM の論文](https://arxiv.org/abs/2112.10752)も、意味の情報は潜在表現に残し、知覚上の細部の圧縮を autoencoder に任せる分け方を取っています。

---

### プロンプトと CFG

プロンプトは、ノイズの予測に条件として渡ります。SDXL は、[CLIP](https://arxiv.org/abs/2103.00020)（画像と文章を同じベクトルの空間に対応付けるよう学習したモデル）型のテキストエンコーダーを 2 つ（CLIP ViT-L と [OpenCLIP](https://github.com/mlfoundations/open_clip) の ViT-bigG）使い、語ごとのベクトルの列を作ります。UNet は各ステップで、潜在表現の各位置からこの列を参照します（cross-attention）。流れの細部は [Prompt Weighting のノート](/notes/generative-ai/prompt-weighting/#前提-プロンプトが-unet-に届くまで)で説明しています。

プロンプトを条件にするだけでは、絵はプロンプトに強く従いません。そこで使うのが CFG（[Classifier-Free Guidance](https://arxiv.org/abs/2207.12598)）です。1 ステップごとに、プロンプトありとネガティブプロンプト（negative prompt）ありの 2 つの予測を計算し、その差を CFG の値の倍率で伸ばします（[samplers.py の 598 行目](https://github.com/Comfy-Org/ComfyUI/blob/v0.35.0/comfy/samplers.py#L598)）。論文ではネガティブプロンプトの代わりに条件なしの予測を使い、ComfyUI の CFG の値は論文の `1 + w` に当たります。

```text
予測 = ネガティブプロンプトでの予測 + cfg × (プロンプトでの予測 − ネガティブプロンプトでの予測)
```

CFG が 1.0 の時はネガティブプロンプト側の予測が式から消えるので、ComfyUI はその計算を省きます（[samplers.py の 610〜611 行目](https://github.com/Comfy-Org/ComfyUI/blob/v0.35.0/comfy/samplers.py#L610-L611)）。以下は、euler・28 ステップで CFG だけを変えた結果です。

<div style="display:flex;justify-content:center;gap:8px;margin:1.5rem 0">
<figure style="margin:0;flex:0 1 200px;min-width:0"><img src="images/cfg_1_0.webp" alt="CFG 1.0。全体が灰色がかってくすみ、灯台は遠くの小島に小さく立つ。夕焼けの色が薄い" width="320" height="320" loading="lazy" style="width:100%;height:auto;margin:0"><figcaption style="margin:4px 0 0;text-align:center;font-weight:normal;font-size:14px">CFG 1.0・13.5 秒</figcaption></figure>
<figure style="margin:0;flex:0 1 200px;min-width:0"><img src="images/steps_28.webp" alt="CFG 5.5。最初の図の最後と同じ画像" width="320" height="320" loading="lazy" style="width:100%;height:auto;margin:0"><figcaption style="margin:4px 0 0;text-align:center;font-weight:normal;font-size:14px">CFG 5.5・26.7 秒</figcaption></figure>
<figure style="margin:0;flex:0 1 200px;min-width:0"><img src="images/cfg_9_0.webp" alt="CFG 9.0。5.5 と同じ配置で、雲と夕焼けの橙色が濃くなり、波の白も強くなる" width="320" height="320" loading="lazy" style="width:100%;height:auto;margin:0"><figcaption style="margin:4px 0 0;text-align:center;font-weight:normal;font-size:14px">CFG 9.0・26.1 秒</figcaption></figure>
</div>

CFG 1.0 は、時間がほぼ半分でした。一方で、夕焼けの色は薄く、灯台は遠くの小島に小さく描かれ、プロンプトの lighthouse や orange sky の効きが弱く見えます。CFG 9.0 は 5.5 と同じ配置のまま、橙色が濃くなりました。ネガティブプロンプトの重みが CFG の式を通して色を崩す例は、Prompt Weighting のノートで扱っています。

---

### 同じ seed で同じ画像になる理由

seed は、最初のノイズを決める値です。ComfyUI は、seed で初期化した CPU の[乱数](/notes/security/random-number/)からノイズを作ります（[comfy/sample.py の prepare_noise](https://github.com/Comfy-Org/ComfyUI/blob/v0.35.0/comfy/sample.py#L22-L27) と、[11 行目](https://github.com/Comfy-Org/ComfyUI/blob/v0.35.0/comfy/sample.py#L11) の `device="cpu"`）。euler は、その後に乱数を使いません。

間に別の依頼を挟んで同じ設定の 28 ステップをもう一度送ると、PNG の画素は完全に一致しました。`KSampler` で描いた画像と、最初の図を作った `SamplerCustom` の 28 ステップ目も一致しています（[lab/run.py](https://github.com/nao1215/debimate/blob/main/content/notes/generative-ai/diffusion-model/lab/run.py) の `rerun`）。

```text
$ python3 run.py rerun <PNG の保存先>      # 実行時間をまとめた output_runs.txt の該当行
rerun       rerun_steps_28                    26.17  14, 6.73  identical_to_steps_28=True identical_to_trajectory_x_28=True
```

ただし、一致したのはこの環境の中での話です。GPU・ドライバ・[PyTorch](https://pytorch.org/) のバージョンが違うと、UNet の計算の細かな誤差が変わり、同じ seed でも画素が一致するとは限りません。

---

### 拡散モデルの特徴と限界

拡散モデルは、ノイズの予測と引き算を繰り返して画像を作ります。この作りから、次の性質が出ます。

- 各ステップで完成図の全体を予測し直すので、大きな配置が先に決まり、細部は後で決まる。[img2img](/notes/generative-ai/img2img-denoise/) は、この列の途中から始める使い方
- UNet をステップ数の回数だけ呼ぶ（CFG ありならステップごとに 2 つの予測を計算する）ので、時間はステップ数にほぼ比例する
- ステップ数・サンプラー・CFG を変えると、同じ seed でも絵が変わる。設定を変えて比べる時は、変えた値以外を全て固定する必要がある
