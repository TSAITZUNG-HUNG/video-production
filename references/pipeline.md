# 管線總覽

```
文字重點 ──┐
截圖／示意 ─┼─→ HTML 版面 ──→ headless Chrome ──→ PNG（1920×1080）──┐
配色／骨架 ─┘                                                      │
                                                                   ├─→ ffmpeg 合成 ──→ mp4
錄音 m4a ──→ 旁白音軌 ──┐                                          │
音樂（合成或外部檔）────┼─→ 音軌 ────────────────────────────────┘
旁白稿 ──→ 字幕 PNG ───┘
（L4 選配）HTML＋GSAP ──→ HyperFrames 渲染 ──→ mp4 片段（片頭／數字頁／收尾，含音效）──→ 當影片素材接進去
```

**為什麼所有文字都走 HTML 轉 PNG**：多數 ffmpeg 版本（含 Homebrew 預設）沒有
`libfreetype`／`libass`，`drawtext` 和 `subtitles` 濾鏡根本不存在。用 HTML 反而更好：
CJK 斷行、字距、陰影、emoji 都是瀏覽器等級的排版，比 `drawtext` 精準得多。

---

## 三種長度檔次

| | 1 分鐘以內 | 1–3 分鐘 | 3–10 分鐘 |
|---|---|---|---|
| 場數 | 6–10 | 12–25 | 以錄影片段為主 ＋ 靜態頁當章節分隔 |
| 每場秒數 | 2–4.5 | 3–6 | 錄影段 15–60，靜態頁 2–3 |
| 旁白 | 沒有 | 有 | 全程 |
| 字幕 | 不用 | 建議 | **強制** |
| 音樂 | 全程，是主角 | 全程，鋪底 | 鋪底，旁白處自動壓低 |
| 節奏來源 | 音樂 | 旁白 | 旁白 |

**為什麼 3 分鐘以上不能只用靜態頁**：一支 5 分鐘的片如果全是靜態頁，等於 60–80
張投影片連播，沒有旁白沒人看得完。所以 3 分鐘以上**必須有旁白**，而且畫面主體要
是錄影或會動的東西。

---

## 3–10 分鐘：先試自動，做不到就開口要

流程固定是這樣，**不要一開始就叫使用者去錄**：

```
1. 跑環境自檢
2. 能螢幕錄影？
   ├─ 能 → 自己開瀏覽器操作並錄下來（下面有指令）
   └─ 不能 → 跟使用者要錄影檔（QuickTime 或手機都行，一句話說明）
3. 有旁白錄音？
   ├─ 有 → 用真人聲（優先，永遠比 TTS 好）
   ├─ 沒有 但有中文 TTS → 自動生成，並告知使用者「這是機器音，要換成你的聲音隨時說」
   └─ 沒有 且沒 TTS → 跟使用者要錄音
4. 素材還缺什麼 → 列清單問，不要自己猜著做
```

**開口要素材的話術**（照抄，不要寫得太技術）：
> 「這一段我沒辦法自己錄畫面（你的電腦沒開螢幕錄製權限）。你用 QuickTime →
> 檔案 → 新增螢幕錄製，把操作過程錄一次丟給我就好，錄壞了不用重錄，我會剪。」

### 自動螢幕錄影

**macOS**（要先在「系統設定 → 隱私權與安全性 → 螢幕錄製」勾選終端機／Claude，
第一次一定會失敗，失敗就照上面的話術改成請使用者自己錄）：

```bash
# 先列裝置，找到 "Capture screen 0" 的編號（通常是 3，但不保證）
ffmpeg -f avfoundation -list_devices true -i "" 2>&1 | grep -i "capture screen"

# 錄 60 秒，只錄畫面不錄聲音
ffmpeg -y -f avfoundation -capture_cursor 1 -framerate 30 -i "3" -t 60 \
  -c:v libx264 -preset ultrafast -crf 18 -pix_fmt yuv420p rec.mp4
```

**Windows**：

```bash
ffmpeg -y -f gdigrab -framerate 30 -i desktop -t 60 \
  -c:v libx264 -preset ultrafast -crf 18 -pix_fmt yuv420p rec.mp4
```

**Linux**：`-f x11grab -i :0.0`（多數環境沒有，直接跟使用者要檔案）

### 錄影素材的後處理（幾乎一定要做）

```bash
# 1. 裁掉開頭找路和結尾發呆的部分
ffmpeg -y -ss 3.5 -to 48.0 -i rec.mp4 -c copy seg1.mp4

# 2. 縮到 1920×1080（錄下來常常是 Retina 的 2倍大小）
ffmpeg -y -i seg1.mp4 -vf "scale=1920:1080:force_original_aspect_ratio=decrease,\
pad=1920:1080:(ow-iw)/2:(oh-ih)/2:black,setsar=1,fps=30" -c:v libx264 -crf 20 seg1n.mp4

# 3. 加速無聊的段落（打字、載入）
ffmpeg -y -i seg1n.mp4 -vf "setpts=0.5*PTS,fps=30" -an seg1fast.mp4
```

**標註（箭頭、圈選、遮住個資）不要用 ffmpeg 畫**，用 HTML 做一張透明 PNG
疊上去（見 `visuals.md` 的透明層），這樣才能控制樣式，而且和片子其他部分同一套視覺。

---

## 旁白

### 優先順序

1. **使用者的真人錄音**（m4a／wav 都可以）
2. macOS TTS（只在自檢通過時）
3. 跟使用者要

### 真人錄音的處理

錄音通常有雜訊、音量不一、有廢話。三步：

```bash
# 1. 轉成統一格式
ffmpeg -y -i 旁白.m4a -ac 2 -ar 44100 nar_raw.wav

# 2. 音量正規化到 −16 LUFS（旁白的標準值，會蓋過音樂但不刺耳）
ffmpeg -y -i nar_raw.wav -af "loudnorm=I=-16:TP=-1.5:LRA=11" nar.wav

# 3. 廢話用 atrim 切段再接（先聽出時間點；沒有逐字稿就先做逐字稿）
```

**要拿到旁白的逐字稿才能對齊字幕與分鏡。** 用本機語音辨識：

```bash
~/venv/bin/mlx_whisper --model mlx-community/whisper-large-v3-mlx \
  --language zh --condition-on-previous-text False --compression-ratio-threshold 2.0 \
  --output-format srt 旁白.m4a
```

（`--output-format srt` 直接給你帶時間碼的字幕，省掉自己對時間。
沒有 mlx-whisper 就跟使用者要文字稿。）

### TTS（僅 macOS，且只在使用者沒錄音時）

```bash
# 先確認有中文語音
say -v '?' | grep zh_TW

# 生成（Meijia 是女聲、Eddy 較年輕、-r 調速，中文 180 上下自然）
say -v Meijia -r 180 -o nar.aiff "這裡是旁白文字"
ffmpeg -y -i nar.aiff -ac 2 -ar 44100 -af "loudnorm=I=-16:TP=-1.5:LRA=11" nar.wav
```

**用了 TTS 一定要主動告知使用者**「這是機器音，要換成你的聲音隨時說」。
不要讓他自己發現。

---

## 場次時間怎麼定

**有旁白的片子：旁白決定秒數，不是版面決定秒數。**
先把旁白切成一句一段，量出每段長度，那就是對應那一頁的秒數（再加 0.3 秒緩衝）。

**沒旁白的片子：用「念完的時間 ×1.4」。**
把那一頁的字念一遍計時，乘 1.4。不要低於 2 秒（來不及讀），不要高於 5 秒（會無聊）。

---

## 檔案放哪

| 東西 | 放哪 |
|---|---|
| HTML 版面、中間 PNG、音軌、測試輸出 | 暫存目錄（scratchpad） |
| 成品 mp4、封面靜圖、各場靜圖 | 使用者指定的資料夾（沒指定就放專案根目錄或 Downloads） |
| 建置腳本（spec.json、build 指令） | 暫存目錄，但要在交付訊息裡告訴使用者路徑，方便下次改 |
