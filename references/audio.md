# 音樂與音軌

## 兩條路

| | 自己合成 | 使用者給音檔 |
|---|---|---|
| 版權 | 沒問題 | **要確認**——影片會公開播、傳 LINE 群 |
| 對齊分鏡 | 可以精準對到秒 | 只能剪裁與淡出 |
| 質感 | 夠用（重擊、pad、撥奏） | 通常更好 |
| 建議 | 預設走這條 | 使用者明確有想用的曲子才走 |

---

## 自己合成

`templates/make_music.py` 有三種預設結構，用 `--style` 選：

```bash
python3 ~/.claude/skills/video-production/templates/make_music.py \
  --style launch --dur 7.6 --out music_intro.wav      # 重磅發表
python3 ~/.claude/skills/video-production/templates/make_music.py \
  --style light --dur 29.5 --out music_main.wav       # 輕快
python3 ~/.claude/skills/video-production/templates/make_music.py \
  --style calm --dur 40 --out music_calm.wav          # 沉穩
```

### 重磅發表（`launch`）
給發表型的片頭。骨架固定：

| 時間 | 事件 |
|---|---|
| 0.05s | 第一記低頻重擊（52→30Hz 掃頻 ＋ 短噪音瞬態） |
| 0.25–1.75s | 低音 drone 漸強 |
| 0.95–1.75s | 爬升音（110→900Hz） |
| 1.75s | 第二記重擊（配合主標出現） |
| 1.90–3.60s | 小調 pad（緊張） |
| 3.25–3.72s | 大爬升（160→1600Hz） |
| 3.72s | **主重擊**（配合品名揭示） |
| 3.80s 起 | 大調 pad ＋ 八分音符撥奏，交棒給後段 |

**重擊要對齊畫面事件的秒數**，不是隨便放。畫面在 3.72 秒揭示品名，重擊就在 3.72。

### 輕快（`light`）
撥奏 ＋ 輕貝斯，適合教學、統整。整段音量平穩，讓旁白當主角。

### 沉穩（`calm`）
低頻和聲鋪底 ＋ 稀疏的鋼琴音，適合回顧型。

---

## 外部音檔

```bash
# 1. 統一格式
ffmpeg -y -i 使用者的音樂.mp3 -ac 2 -ar 44100 mus_raw.wav

# 2. 正規化到 −20 LUFS（配樂用；旁白是 −16，要留空間給旁白）
ffmpeg -y -i mus_raw.wav -af "loudnorm=I=-20:TP=-2:LRA=11" mus.wav

# 3. 裁到影片長度並在尾巴淡出 1.5 秒
ffmpeg -y -i mus.wav -af "atrim=0:36.1,afade=t=out:st=34.6:d=1.5" mus_cut.wav

# 4. 太短就 apad 補靜音（不要 loop，接縫會很明顯）
ffmpeg -y -i mus.wav -af "apad=whole_dur=36.1" mus_pad.wav
```

**外部音檔一定要問來源。** 不確定授權就換成合成的——一句「這首歌來源不確定，
我換成合成的，你要用原本那首就跟我說」比事後被檢舉好。

---

## 音量：唯一的硬規則

**相鄰段落的 RMS 差不能超過 2 dB。**

音樂接縫是這條管線最常出事的地方。曾經有一段掉到 −29 dB，其他段是 −20 dB，
聽起來像音樂中途斷掉——而且抽格看畫面完全看不出來，只有量音量才會發現。

```bash
python3 ~/.claude/skills/video-production/templates/qa_check.py 影片.mp4 --audio
```

會逐秒印 RMS 長條圖並標出超過 2 dB 的接縫。

### 參考值

| 內容 | RMS |
|---|---|
| 純音樂（沒有旁白） | −18 ～ −21 dB |
| 有旁白時的配樂 | −28 ～ −32 dB |
| 旁白本身 | −16 LUFS（約 −18 dB RMS） |
| 重擊的瞬間峰值 | −13 dB 上下，峰值不超過 0.95 |

### 接兩段音樂

```
[a1]asetpts=PTS-STARTPTS,volume=1.0[x1];
[a2]asetpts=PTS-STARTPTS,volume=0.85[x2];
[x1][x2]acrossfade=d=0.7:c1=tri:c2=tri[aout]
```

`acrossfade` 會讓總長變成 `len1 + len2 − d`。**先把兩段各自的尾／頭 RMS 對齊到
±2 dB**，再交叉淡入——不然淡入淡出只會把落差變成一個緩坡，聽起來還是不對。

實際做法：合成第一段時，刻意把它最後 2 秒的音量壓到接近第二段開頭的 RMS。

---

## 音效（SFX，只在 L4 場次）

切換點的 whoosh／impact／pop 不在這裡做，寫在 HyperFrames 的 composition 裡（`<audio data-start>`
對準視覺落點），隨片段一起渲染出來；`spec.json` 該場加 `"keep_audio": true` 才會留下。
19 個內建音效（Pixabay 授權，可商用免標註）用 `hf_scene.py --list-sfx` 看。**impact 原檔 −7 dB
很大聲，`data-volume` 壓到 0.5**；接進配樂後一定要跑 `qa_check.py` 看逐秒音量。詳見 `hyperframes.md`。

## 旁白 ＋ 音樂混音

`sidechaincompress`（自動壓低）多數 ffmpeg 版本沒有，所以用**固定分段音量**：

```
[mus]volume='if(between(t,8,42),0.28,0.85)':eval=frame[m];
[m][nar]amix=inputs=2:duration=first:dropout_transition=0[aout]
```

- `between(t, 旁白開始, 旁白結束)` 期間把音樂壓到 `0.28`
- 旁白多段的話就多層 `if`，或改用 `volume` 的分段運算式串接
- `eval=frame` 不能漏，不加的話運算式只會算一次

**旁白和音樂的比例**：旁白 −16 LUFS、音樂壓到 0.25–0.30。這個比例講話才聽得清楚，
音樂又還在。

---

## 字幕的時間從哪來

不要自己猜。用語音辨識直接出帶時間碼的字幕：

```bash
~/venv/bin/mlx_whisper --model mlx-community/whisper-large-v3-mlx \
  --language zh --condition-on-previous-text False \
  --compression-ratio-threshold 2.0 --output-format srt 旁白.m4a
```

出來的 srt 再人工掃一遍（人名、專有名詞、數字最容易錯），然後交給
`templates/render_text.py --subs` 產生字幕 PNG。

**專有名詞一定要改對。** 辨識會把「iBV」聽成「愛比威」、把人名聽成別的字，
這種錯在影片裡被公開播出去很尷尬。
