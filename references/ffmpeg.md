# ffmpeg 合成

**不要手寫整條 `-filter_complex`。** 用 `templates/build_video.py` 吃一份
`spec.json`，它會算好時間軸、產生指令、執行。手算 `xfade` 的 offset 是這條管線
最容易出錯的地方（每個轉場都會讓時間軸縮短，錯一個後面全錯）。

```bash
python3 ~/.claude/skills/video-production/templates/build_video.py spec.json
python3 ~/.claude/skills/video-production/templates/build_video.py spec.json --dry-run  # 只印指令
```

下面是 `build_video.py` 背後的規則，臨時要手改時看這裡。

---

## 這台 ffmpeg 可能沒有的東西（先確認再用）

```bash
ffmpeg -hide_banner -filters | grep -iE "drawtext|subtitles"
ffmpeg -version | tr ' ' '\n' | grep -E "libass|libfreetype"
```

Homebrew 預設的 `ffmpeg` **沒有 `libfreetype` 也沒有 `libass`**，所以：

- ❌ `drawtext` 不存在 → 所有文字走 HTML 轉 PNG
- ❌ `subtitles=x.srt` 不存在 → 字幕走 PNG 疊圖（下面有做法）
- ✅ `zoompan` `xfade` `overlay` `acrossfade` `afade` `loudnorm` `atrim` `amix`
  `colorkey` `blend` `crop` `pad` `scale` 都有

---

## 時間軸公式（最重要的一段）

n 個場次，長度 `d[0..n-1]`，進入第 i 場的轉場長度 `T[i]`（`T[0]` 不存在）：

```
第 i 場的 xfade offset = Σ d[0..i-1] − Σ T[1..i]
影片總長                = Σ d      − Σ T
```

驗算（實際跑過的一支片）：長度 `[7.2, 4.5, 4.5, 3.5, …]`，`T = [-, 0.6, 0.5, 0.5, …]`

```
offset(1) = 7.2                − 0.6              = 6.6
offset(2) = 7.2+4.5            − (0.6+0.5)        = 10.6
offset(3) = 7.2+4.5+4.5        − (0.6+0.5+0.5)    = 14.6
總長      = 7.2+4.5+4.5+3.5+…  − (0.6+0.5+0.5+…)
```

**每個轉場都會讓總長縮短一個轉場時間。** 忘記扣，最後一場會被切掉。

---

## 各場的預處理

### 靜態圖（帶慢推）

```
[N:v]scale=1920:1080:force_original_aspect_ratio=decrease,
     pad=1920:1080:(ow-iw)/2:(oh-ih)/2:white,setsar=1,
     zoompan=z='min(zoom+0.00020,1.025)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':
             d=<影格數>:s=1920x1080:fps=30,
     trim=duration=<秒>,setpts=PTS-STARTPTS[vN]
```

- `d` 是**影格數**不是秒數：`d = int(秒 × fps) + 2`（多 2 格避免最後一格凍住）
- **`zoompan` 的上限是 1.025。** 1.045 會把畫面上緣的小標籤裁掉，而且只有抽格
  才看得出來——踩過一次
- `pad` 的填色要跟那一頁的背景色一致（淺色頁用 `white`，深色頁用 `black`），
  不然圖沒滿版時會出現一條錯色的邊
- 不要慢推的那一頁（例如前後對比圖，動了會頭暈）：`zoompan=z='1'`

### 影片素材（錄影、動畫）

```
[N:v]scale=1920:1080,setsar=1,trim=duration=<秒>,setpts=PTS-STARTPTS,fps=30[vN]
```

`fps=30` 一定要有——素材可能是 60fps 或可變影格率，不統一 `xfade` 會對不上。

---

## 轉場

```
[v0][v1]xfade=transition=fade:duration=0.5:offset=6.600[x1];
[x1][v2]xfade=transition=fade:duration=0.5:offset=10.600[x2];
...
[xN]format=yuv420p[vout]
```

| 轉場 | 用在哪 |
|---|---|
| `fade` | 預設，九成的場合 |
| `fadewhite` | **深色 → 淺色那一次**。像相機閃光，是整支片最有記憶點的一刀 |
| `fadeblack` | 淺色 → 深色收尾 |
| `wipeleft` / `slideleft` | 同一組東西的橫向對照。**一支片最多一次**，多了很廉價 |

轉場長度：`0.5` 標準，`0.6–0.8` 用在片頭進主體，`0.3` 用在快節奏連續數字頁。

---

## 疊圖層（標題動畫、掃光、字幕、標註）

### 淡入淡出（透明層一定要先 `format=rgba`）

```
[N:v]format=rgba,fps=30,
     fade=t=in:st=0.55:d=0.65:alpha=1,
     fade=t=out:st=3.10:d=0.40:alpha=1[t1]
```

**`:alpha=1` 不能漏。** 漏了會變成往黑色淡入淡出，透明層直接變黑塊。

### 微上飄（片頭主標用）

```
[bg][t1]overlay=x=0:y='34-30*min(max(t-0.55,0)/1.9,1)':shortest=1[a]
```

`t` 是時間軸秒數。`min(max(t-0.55,0)/1.9,1)` 是「從 0.55 秒開始，1.9 秒內
從 0 走到 1」的線性插值，這個寫法可以套用到任何位移動畫。

### 掃光

```
[N:v]format=rgba,fps=30,split=2[st][st2];
[a][st]  overlay=x='if(between(t,1.75,2.75),-900+(t-1.75)*2900,-3000)':y=0:shortest=1[b];
[b][st2] overlay=x='if(between(t,3.62,4.52),2100-(t-3.62)*3400,-3000)':y=0:shortest=1[c]
```

- 掃光素材是一張斜向模糊白條（寬 900 左右）
- `if(between(...), 動, -3000)`：不在時間窗內就丟到畫面外。**必須這樣寫**，
  不然它會一直停在畫面上
- 同一張素材要用兩次就 `split=2`，不能重複引用同一個標籤
- 第二次反向掃（`2100-...`）會比同方向再掃一次好看

### `shortest=1` 要不要加

疊圖層是 `-loop 1 -t <總長>` 讀進來的靜態圖時**要加**，不然輸出會被無限長的
圖片流拉長。

---

## 字幕（沒有 libass 的做法）

`templates/render_text.py --subs` 會吃一份 srt，產生每一句一張透明 PNG。
然後在 xfade 鏈**之後**（也就是最終時間軸上）逐句疊：

```
[vout_pre][s0]overlay=x=0:y=0:enable='between(t,1.20,3.40)'[o0];
[o0][s1]      overlay=x=0:y=0:enable='between(t,3.60,6.10)'[o1];
...
```

- `enable='between(t,起,迄)'` 是關鍵：時間到才顯示，不用做淡入淡出
- 字幕 PNG 一律整張 1920×1080、字已經擺在下方安全區（距底部 80–110px），
  所以 `x=0:y=0` 就對位
- 句數多時 filter 會很長，這是正常的，`build_video.py` 會自動產生
- **同時輸出一份 `.srt` 給使用者**（將來上 YouTube 用），別只燒在畫面上

如果這台 ffmpeg **有** libass，可以改用一行（`build_video.py` 會自動偵測）：

```
subtitles=subs.srt:force_style='FontName=PingFang TC,FontSize=22,PrimaryColour=&H00FFFFFF,BorderStyle=3,BackColour=&H80000000,Outline=0,Shadow=0,MarginV=40'
```

---

## 音軌

```
[A:a]asetpts=PTS-STARTPTS,volume=1.0[ain];
[B:a]asetpts=PTS-STARTPTS,volume=0.85[alt];
[ain][alt]acrossfade=d=0.7:c1=tri:c2=tri[aout]
```

有旁白時要把音樂壓低（`sidechaincompress` 多數版本沒有，用固定分段音量）：

```
[music]volume='if(between(t,8,42),0.28,0.85)':eval=frame[mus];
[mus][nar]amix=inputs=2:duration=first:dropout_transition=0[aout]
```

旁白 −16 LUFS、音樂在旁白段落壓到 0.25–0.30，這個比例講話才聽得清楚。
細節見 `audio.md`。

---

## 輸出

```
-c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p -r 30 \
-c:a aac -b:a 160k -movflags +faststart -t <總長>
```

| 參數 | 為什麼 |
|---|---|
| `-pix_fmt yuv420p` | 不加的話 Safari、LINE、PowerPoint 可能播不出來 |
| `+faststart` | metadata 放到檔頭，網頁與 LINE 才能邊載邊播 |
| `-t <總長>` | 明確指定，避免尾巴多出幾格空白 |
| `crf 20` | 1080p 的甜蜜點。18 檔案大 40% 但看不出差別，23 開始糊 |

---

## 抽格檢查（做完一定要跑）

```bash
for t in 1.0 3.9 6.9 12.0 20.0 30.0; do
  ffmpeg -v error -y -ss $t -i out.mp4 -frames:v 1 -q:v 4 -vf scale=640:-1 f_$t.jpg
done
```

`-ss` 放在 `-i` **前面**（快速尋找）。`qa_check.py` 會自動抽 9 格拼成一張圖。

---

## 踩過的坑

| 症狀 | 原因 | 解法 |
|---|---|---|
| 疊圖層變成黑塊 | `fade` 少了 `:alpha=1` | 補上，並在前面加 `format=rgba` |
| 最後一場被切掉 | 總長忘了扣轉場時間 | `總長 = Σd − ΣT` |
| 畫面上緣的小標籤不見了 | `zoompan` 縮放太大 | 上限 1.025 |
| 圖片沒滿版，邊緣有錯色的框 | `pad` 填色和頁面背景不一致 | 淺色頁 `white`、深色頁 `black` |
| 掃光一直停在畫面上 | `x` 沒有用 `if(between(...))` 包 | 時間窗外丟到 `-3000` |
| 輸出比預期長很多 | 疊靜態圖時少了 `shortest=1` | 補上 |
| `xfade` 對不上、畫面跳動 | 素材影格率不一 | 每一路都加 `fps=30` |
| LINE 或 PowerPoint 播不出來 | 少了 `-pix_fmt yuv420p` | 補上 |
| 「同一張素材用兩次」報錯 | filter 標籤只能用一次 | `split=2` |
| 動畫元素被抽格抽到中途，看起來像瑕疵 | 素材在循環 | 用 `fade=t=out` 明確結束它 |
