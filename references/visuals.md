# 版面、配色、動畫

## 版面規格

**一律用 960×540 的 CSS 版面，轉圖時放大 2 倍 → 1920×1080。**

為什麼不直接寫 1920×1080：字級寫起來會變成 32px、64px 這種難調的數字，而 960
的版面用 14–36px 就跟平常寫網頁一樣，改起來直覺得多。

```bash
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
"$CHROME" --headless --disable-gpu --hide-scrollbars \
  --force-device-scale-factor=2 --window-size=960,540 \
  --virtual-time-budget=2500 --allow-file-access-from-files \
  --screenshot=sc1.png "file://$(pwd)/sc1.html"
```

| 參數 | 為什麼要有 |
|---|---|
| `--force-device-scale-factor=2` | 960×540 版面 → 1920×1080 輸出 |
| `--hide-scrollbars` | 不然右邊會有一條灰色捲軸 |
| `--virtual-time-budget=2500` | 等 CSS 動畫、字型、圖片載完。太小會拍到半成品 |
| `--allow-file-access-from-files` | `<img src="file://...">` 才載得到 |
| `--default-background-color=00000000` | **只有做透明疊圖層時才加**，加了背景就是透明 |

Chrome 路徑跨平台（`render_text.py` 會自動找，手寫時參考）：

```
macOS   /Applications/Google Chrome.app/Contents/MacOS/Google Chrome
        /Applications/Chromium.app/Contents/MacOS/Chromium
        /Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge
Windows C:\Program Files\Google\Chrome\Application\chrome.exe
        C:\Program Files (x86)\Google\Chrome\Application\chrome.exe
Linux   google-chrome / chromium / chromium-browser（which 找）
```

---

## 字型（最容易在別人機器上爆掉的一項）

**永遠用這一整串，不要只寫一個：**

```css
font-family: -apple-system, "PingFang TC", "Noto Sans TC",
             "Microsoft JhengHei", "Heiti TC", "Hiragino Sans GB", sans-serif;
```

- `PingFang TC` 是 macOS 專屬。只寫它，Windows 會默默換成別的字，字寬不同 → 換行
  位置改變 → 版面爆掉，而**你在自己的 Mac 上看不出來**。
- `Microsoft JhengHei`（微軟正黑體）是 Windows 的對應字。
- emoji 不用特別指定，系統會自己接手。

**字級（960 版面）**

| 元素 | 大小 |
|---|---|
| 片頭主標 | 150–190px，`font-weight:900`，字距 `.03em`–`.10em` |
| 內頁大標 | 29–36px，`font-weight:800` |
| 段落標題 | 13–16px，`font-weight:700` |
| 說明文字 | 10.5–13px |
| 眉標（上方小字） | 12.5px，`font-weight:700`，字距 `.12em` |

**中文字距的兩個細節**
- 加了 `letter-spacing` 之後整行會偏左，要補一樣的 `text-indent` 才會真的居中
- 大標用 `text-wrap: balance`，兩行的長度才不會一長一短

---

## 配色

四組都在 `templates/slide.html` 裡以 CSS 變數定義好，換一行就換整支片。

### 沿用專案主色（優先）
專案有網站或簡報已經在用的顏色就沿用。**理由不是好看，是連續性**——觀眾看完影片
打開網站，是同一個顏色，那才像同一個東西。

### 靛藍（科技／工具／系統）
```css
--accent:#5b5bd6; --accent-ink:#4747b8; --accent-soft:#eef0fb;
--dark:#04050c;   --dark-2:#0d1030;    --ink:#1d2033; --muted:#6b7086;
--paper:#ffffff;  --paper-2:#fafbff;   --line:#eceef7;
--warn:#d97706;   --bad:#b91c1c;       --good:#15803d;
```

### 暖橘（活動／人／成果回顧）
```css
--accent:#d97706; --accent-ink:#b45309; --accent-soft:#fff8ed;
--dark:#1a1206;   --dark-2:#2b1d08;    --ink:#241a0d; --muted:#7a6a52;
--paper:#ffffff;  --paper-2:#fffdf8;   --line:#f3ead9;
```

### 墨綠（健康／成長／穩健）
```css
--accent:#15803d; --accent-ink:#14532d; --accent-soft:#eefaf1;
--dark:#04120a;   --dark-2:#0a2416;    --ink:#152018; --muted:#5f7268;
--paper:#ffffff;  --paper-2:#f9fdfa;   --line:#e6f2ea;
```

**用色紀律**：一支片只有一個強調色。強調色只用在「要人看的那一個東西」上——
一頁最多一處。整頁都是強調色等於沒有強調色。

---

## 三種版面基調

**三明治（建議）**
```
片頭（深色，幾乎沒字）
  ↓ 白閃
內頁（淺色，資訊）× N
  ↓ 淡入
收尾（深色 ＋ 一個網址／一個動作）
```
深淺交界處的切換是整支片最有記憶點的一刀。深色接深色觀眾看不出換段了，這也是
為什麼片頭進第一張內頁要用**白閃**（`fadewhite`）而不是普通淡入。

**全淺色**：文件感，適合統整型。段落之間用普通淡入，靠版面而不是靠顏色分段。

**全深色**：發表會感。要注意截圖多半是白底，貼在深色頁上要加圓角卡片和邊框，
不然會像一塊挖空。

---

## 每一頁怎麼排

### 一頁一個重點（建議）
```
眉標（12.5px，小、灰、有字距）
大標（29–36px，一句話，就是這一頁唯一的重點）
證據（一張截圖 或 一組數字 或 三行條列）
```

### 一頁多個重點
橫向 3–4 欄，每欄「編號 ＋ 一行標題 ＋ 兩行說明 ＋ 一張小圖」。
**上限 4 欄**，第 5 欄開始字會小到手機上讀不到。

### 數字頁
數字用 60–90px、`font-weight:900`、`font-variant-numeric: tabular-nums`；
單位和說明用 12px 放在下方。**一頁最多三個數字**。

### 截圖怎麼放
```css
.shot{border:1px solid var(--line); border-radius:9px; overflow:hidden;
      background:#fff;
      box-shadow:0 1px 3px rgba(29,32,51,.08), 0 6px 18px rgba(29,32,51,.06)}
.shot img{width:100%; display:block}
```
截圖要裁到只剩重點。整頁截圖縮到 1/4 大小等於什麼都看不到——**寧可裁成一個區塊
放大，也不要放完整頁面**。

---

## 透明疊圖層（標題動畫、字幕、標註都用這個）

做法：HTML 只放要疊的東西、背景留空，轉圖時加 `--default-background-color=00000000`。

```bash
"$CHROME" --headless --disable-gpu --hide-scrollbars \
  --force-device-scale-factor=1 --window-size=1920,1080 \
  --virtual-time-budget=1200 --allow-file-access-from-files \
  --default-background-color=00000000 \
  --screenshot=layer.png "file://$(pwd)/layer.html"
```

注意疊圖層用 `--force-device-scale-factor=1` ＋ `--window-size=1920,1080`
（直接就是最終尺寸，因為它要和影片逐像素對齊）。

疊圖層做成**整張 1920×1080、內容已經擺在正確位置**，這樣 ffmpeg 只要
`overlay=x=0:y=0` 就對位了，不用算座標。要做位移動畫時再用 `y` 的時間運算式微調。

---

## 動畫等級

### L1 安靜
只有淡入淡出。適合統整型、文件感的片子。

### L2 標準（建議）
1. **背景慢推**：`zoompan`，上限 **1.025**（見 `ffmpeg.md`，再多會裁掉邊緣內容）
2. **淡入淡出**：`xfade=transition=fade:duration=0.5`
3. **掃光**：一張斜向模糊白條 PNG，用 `overlay` 的 `x` 時間運算式掃過。用在
   「揭示」的那一刻，一支片最多兩次
4. **白閃**：`xfade=transition=fadewhite`，只用在深→淺的那一次切換

### L3 加強（只用在發表型片頭）
L2 再加：元素分層進場（🛸 先出現 → 主標淡入 → 副標上飄）、主標帶微上飄
（`overlay` 的 `y` 時間運算式，位移 20–30px，不要更多）。

**整片都用 L3 會變成很廉價的模板感。** L3 只給片頭那 7 秒。

### L4 動態圖形（選配，要有 Node.js 22+）
片頭、關鍵數字頁、收尾這三種場不再是「PNG ＋ 慢推」，改用 HyperFrames 渲染成真正會動的 mp4 片段：
主標分層進場帶 ease、數字從 0 跑到目標值、底部進度條、切換點帶 whoosh／impact 音效。
其他資訊頁照舊是 PNG，片段用 `"kind": "video"` 接進 xfade 鏈。

**一支片最多三個 L4 場。** 規格、合約、音效、節奏參考值全在 `hyperframes.md`；樣板是
`templates/hf_scene.html`。分鏡沒給使用者看過不准渲染。

---

## 示意圖

畫面還不存在、或要講抽象的感受（「以前很累 vs 現在很輕鬆」）時用。

- 用 CSS 畫（圓形、圓角矩形、線條）＋ emoji，不要去找圖庫圖片
- 前後對比就左右分割，左邊灰階、右邊上色——顏色本身就在說「哪邊比較好」
- **示意就讓它看起來像示意**（扁平、無陰影、灰階底），不要做得像真的截圖
- 如果要動（例如一滴汗落下），做成多張透明 PNG，用 `overlay` ＋ alpha 淡入淡出
  控制出現時機。**注意會不會循環**——曾經有一滴汗因為循環播放，被抽格抽到中途，
  看起來像衣服上的污漬

---

# 兩種圖片風格（做圖前先決定，不要混）

同一套管線可以出兩種調性。**選錯風格比做壞版面更嚴重**——給組員的圖做成資訊風，
他會直接滑掉。

| | 手繪標註風 | 乾淨資訊風 |
|---|---|---|
| 給誰 | 要**照著操作**的人（組員、新人、非技術者） | 要**快速掃讀**的人（幹部、管理者、自己） |
| 感覺 | 像有人坐下來幫你標的 | 像系統產生的 |
| 主角 | 真實截圖 | 文字與結構 |
| 預設 | **這個**（除非明確要資訊風） | 少數場合 |

---

## 手繪標註風（預設）

**溫度的來源是「看得出有人動手標過」。** 下面九項缺一就會退回冷調。

### 1. 真實截圖是主角
佔畫面**至少 60% 面積**，而且要看得清每一個字。
**寧可裁一塊放大，絕不要縮小整頁。** 縮小的截圖等於沒有截圖。

### 2. 一步一色的粗框
```css
.step-box{border:6px solid var(--c); border-radius:6px; padding:6px; background:#fff}
```
一個步驟一個顏色，**顏色本身就是步驟編號**，不用再標 1234。
建議順序（飽和、彼此好分辨）：
```
紫 #6b3fd4  →  紅 #e11d48  →  綠 #16a34a  →  藍 #1d4ed8  →  青 #06b6d4
```

### 3. 粗黑箭頭順著操作路徑連
用 inline SVG 畫，`stroke-width:10`–`14`，箭頭頭要大（`marker` 或直接畫三角形）。
**箭頭要順著手指真實的移動路線**，不是隨便從 A 拉到 B。

```html
<svg class="arrow" viewBox="0 0 400 200">
  <path d="M20 180 C120 160 200 90 340 40" stroke="#000" stroke-width="12"
        fill="none" stroke-linecap="round"/>
  <polygon points="340,40 316,44 330,64" fill="#000"/>
</svg>
```
箭頭用 `position:absolute` 疊在最上層（`z-index`），可以跨越截圖邊界。

### 4. 粗圓圈圈出要按的地方
```css
.ring{position:absolute; border:7px solid #000; border-radius:50%}
```
圈在真的要點的那顆按鈕上。這是整張圖裡最重要的一個提示。

### 5. 黑底白字橫條放關鍵警語
```css
.bar{background:#000; color:#fff; font-weight:900; font-size:32px; padding:8px 18px}
```
像拿麥克筆槓的。一張圖**最多兩條**，多了就沒重點。

### 6. 手指 emoji 直接指
👆 👉 ✋ 直接放在要看的東西旁邊。不要害羞，這是溫度。

### 7. 顏色飽和
不要低飽和的柔和色。這裡要的是「一眼看到」，不是「有質感」。

### 8. 字要大
標題 **40–56px**、標註 **24–32px**（960 版面）。
**不要出現 11px 的灰色說明文字**——那是資訊風的東西。

### 9. 允許輕微歪斜
`transform: rotate(-1deg)`（0.5–1.5 度）用在標註條、貼紙、箭頭上。
嚴格對齊網格會讓它變回「系統產生的」。

### 禁忌（這些就是「冷」的來源）
- 1px 細邊框
- 低對比的灰色小字
- 縮小的截圖當配圖
- 等寬四欄的整齊表格
- 一段一段的散文說明 → 改成短句 ＋ 箭頭指到畫面上

---

## 密度高的內容怎麼套（重點：B 選項的難處）

進度表、清單、狀態總表這類東西**沒有操作路徑可以連箭頭**，硬畫箭頭只會更亂。
改用同一套語彙的另一種組合：

| 用 | 不用 |
|---|---|
| **分區粗框**：一個區塊一個顏色（完成＝綠、待辦＝紅、不做＝灰） | 一項一個顏色（會變成彩虹） |
| **黑底白字標題條**當每一區的抬頭 | 灰色小標 |
| **大字級對比**：項目名 26–30px、說明 16–18px | 全部 11–13px |
| **手寫感勾選**：粗框方塊 ＋ 大勾（30px+），或直接用 ✅ ❌ emoji | 小色塊 |
| **每一項旁邊放真實截圖當證據** → 從「文字清單」變成「看圖說話」 | 純文字 |
| **一個超大數字**當結論（例如「6 / 7」用 90px） | 小膠囊標籤 |

原則：**密度高的時候，粗框負責分區、字級負責分層、截圖負責可信度**，箭頭留給
真的有路徑的圖。

---

## 乾淨資訊風（少數場合才用）

只有在「觀眾要在 10 秒內掃完一大堆並列項目，而且他本來就懂這個領域」時才用。
規格就是本檔前半段寫的那些（細邊框、克制配色、小字說明、等寬欄位）。

**判斷方式**：問自己「這張圖是要人照著做，還是要人快速知道現況？」
照著做 → 手繪標註風。快速知道現況 → 才考慮資訊風。
