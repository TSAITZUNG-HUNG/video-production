# HyperFrames：L4 動態圖形引擎（選配）

HyperFrames 是 HeyGen 開源的「寫 HTML → 渲染成 mp4」框架（Apache 2.0）。一支 HTML 檔用
`data-*` 屬性標時間、GSAP 時間軸做動畫，CLI 用 headless Chrome 逐格擷取再交給 ffmpeg 編碼。
語言和 `render_text.py` 完全同一套，輸出的 mp4 直接當 `spec.json` 的 `"kind": "video"` 場次接進
xfade 鏈。

**只用 CLI，不裝它的 skill。** 它的路由 skill 會宣稱接管所有「做一支影片」的請求，裝進
`~/.claude/skills` 會和本 skill 搶觸發、繞過十三題。這份文件已經把要用到的規則抄下來了。

---

## 什麼時候用、什麼時候不用

| 用 | 不用 |
|---|---|
| 片頭（主標分層進場、Logo 落定） | 資訊頁、截圖頁、清單頁 → 維持 PNG ＋ 慢推 |
| 關鍵數字頁（數字從 0 跑到目標值） | 整支片 → 會變成模板感，而且渲染時間從秒變分鐘 |
| 收尾（網址／按鍵的一個動作 ＋ 淡出） | 使用者沒有 Node 22+（第 0 步自檢會說） |

**一支片最多三個 L4 場。** 動的東西多了，靜態頁反而顯得死；三個場剛好夠「開場、重點、收尾」
各打一記。

---

## 工作流程（分鏡沒確認不准渲染）

```bash
T=~/.claude/skills/video-production/templates

# 1. 從樣板複製一份改字、改配色、改時間
cp $T/hf_scene.html intro.html

# 2. 出分鏡（lint ＋ 抽關鍵格拼成一張圖），先拿去給使用者看
python3 $T/hf_scene.py intro.html --at 1.5,4.8 --sfx whoosh-short,impact-bass-1,pop
#    → 印出 contact-sheet 路徑，自己先看一次，再給使用者確認

# 3. 使用者點頭後才渲染
python3 $T/hf_scene.py intro.html --at 1.5,4.8 --sfx whoosh-short,impact-bass-1,pop --render -o intro.mp4

# 4. 接進 spec.json（音效要保留就加 keep_audio）
#    {"src": "intro.mp4", "dur": 6.0, "kind": "video", "keep_audio": true}
```

為什麼先出分鏡：渲染一個 6 秒片段要 15 秒以上、第一次還要等 npx 啟動約 45 秒；分鏡只要 5 秒。
更重要的是影片的方向錯了（配色、字級、節奏）在分鏡就看得出來，不用等算完。這是從影片教學裡
抄來的 Storyboard 習慣，`hyperframes snapshot` 剛好就是做這件事。

`hf_scene.py` 做的事：在暫存目錄建專案（第一次會 `npm install hyperframes`）、把你的 HTML 放進去當
`index.html`、把音效檔複製到 `assets/sfx/`、跑 lint（有 error 就停）、抽格拼圖、（加 `--render` 才）渲染。

---

## Composition 合約（寫 HTML 前一定要知道的七件事）

這些是 lint 會擋、或不擋但會默默出錯的規則。照 `hf_scene.html` 改就不會踩到。

1. **根元素要標尺寸與長度**：`<div id="root" data-composition-id="main" data-start="0"
   data-duration="6" data-width="1920" data-height="1080">`。**渲染長度是 `data-duration`，不是
   時間軸長度**：時間軸比它長會被切掉、比它短就停在最後一格。
2. **一條 paused 時間軸**，掛在 `window.__timelines["main"]`（key ＝ `data-composition-id`）。
   `gsap.timeline({ paused: true })`，最後 `tl.seek(0)`。
3. **會出現／消失的元素加 `class="clip"` ＋ `data-start` ＋ `data-duration` ＋ `id`**。框架自己管
   clip 的顯示隱藏，**不要**對 `.clip` 本身 tween `opacity`／`visibility`／`autoAlpha`，要動就動它
   的子元素。
4. **CSS 不要寫初始 `transform`，用 `gsap.fromTo`**。CSS 的 `transform: translateX(-40px)` 和 GSAP
   tween 同一個屬性會打架，lint 直接 error（`gsap_css_transform_conflict`）。置中用 flex，不用
   `translate(-50%,-50%)`。
5. **中文字型要宣告 `@font-face`**，不然 lint error 說會退回通用字型：
   ```css
   @font-face { font-family: "PingFang TC";        src: local("PingFang TC"); }
   @font-face { font-family: "Noto Sans TC";       src: local("Noto Sans TC"); }
   @font-face { font-family: "Microsoft JhengHei"; src: local("Microsoft JhengHei"); }
   ```
   `local()` 一行就滿足檢查，不用字型檔。font-family 一樣要寫完整 fallback（鐵則 5）。
6. **每個 `<audio>` 一定要有 `id`**，沒有 id 混音器抓不到，渲染出來是無聲的（而且 lint 只給
   warning 等級以外的提示，很容易漏）。不要加 `crossorigin`。
7. **不能有不確定性**：渲染時不能用 `Date.now()`、沒種子的 `Math.random()`、網路請求、滑鼠狀態。
   `repeat: -1` 只能在有限的 `data-duration` 底下用。

GSAP 是從 jsDelivr CDN 載入的，渲染時要有網路。離線要渲染就把 `gsap.min.js` 下載到專案裡改成相對路徑。

---

## 音效（SFX）

HyperFrames 內建 19 個音效檔（Pixabay 授權，可商用、免標註），`hf_scene.py --list-sfx` 會印清單。
常用的：

| 檔名 | 用在 | 建議 `data-volume` |
|---|---|---|
| `whoosh-short` / `whoosh` / `whoosh-cinematic` | 元素飛進、場景切換 | 0.7–0.8 |
| `impact-bass-1` / `impact-bass-2` | 主標落定、數字頁開場。**原檔很大聲，實測 −7 dB；0.5 疊在 −18 dB 的配樂上還會高出 7 dB 被自檢抓到** | **0.3** |
| `pop` / `click` / `click-soft` | 數字逐個出現、按鍵 | 0.5 |
| `riser` | 片頭爬升、進主體前 | 0.5 |
| `chime` / `sparkle` | 收尾、成功 | 0.6 |

放法（寫在 `#root` 裡任何位置）：

```html
<audio id="sfx-impact" src="assets/sfx/impact-bass-1.mp3" data-start="3.0" data-duration="2.1" data-volume="0.3"></audio>
```

`data-start` 對準視覺落點那一格（主標停住、數字開始跑）。**音效只做切換點，不做鋪底**；配樂仍由
`make_music.py` 或外部音檔在 `spec.json` 的 `audio` 裡鋪，這樣全片音量才由同一處控制。

接進 `build_video.py` 時場次要加 `"keep_audio": true`，不然影片素材預設只取畫面。接進去後**一定要**
跑 `qa_check.py` 看逐秒音量：impact 和配樂疊在一起很容易超過 −14 dB 爆音，超了就回頭調
`data-volume`，不要在 ffmpeg 端補救。

---

## 動態的規則（抄自 LottieFiles motion-design-skill，MIT）

下面這一節是判斷規則，再下一節的參考值是從這些規則算出來的。改樣板時先對規則，再改數字。
來源：github.com/lottiefiles/motion-design-skill，只抄 L4 三種場用得到的，不裝它的 skill。

**1. 一支片只選一種動態性格，整片一致。**

| 性格 | 單一動作時長 | 緩動 | 過衝 | 用在 |
|---|---|---|---|---|
| **Corporate** | 200–400ms | `power3.out`（≈ cubic-bezier(0.2,0,0,1)） | 0–3% | 說明會、統整型、回顧型的預設 |
| **Premium** | 350–600ms | `power2.inOut`（≈ (0.4,0,0.2,1)） | 0% | 發表型片頭，質感優先 |
| **Energetic** | 100–250ms | `expo.out` | 15–30% | 只在回顧型的數字頁，而且要搭配音效 |
| Playful | 150–300ms | `back.out(1.7)` | 10–20% | **不用**。觀眾是來看說明會的，不是玩 App |

樣板裡 emoji 用 `back.out(1.7)` 彈一下是唯一例外：那是 Logo 落定的一記，不是整片的性格。
其他元素全部走 Corporate 或 Premium。

**2. 進場減速、退場加速。** 進場 `*.out`，退場 `*.in`，停在畫面上才移動用 `*.inOut`。
進場要比退場長三到五成：觀眾在意出現的東西，消失的東西快點走。

**3. 永遠不要用 linear 做位移。** linear 只給進度條、轉圈。看起來「像機器」九成是這個原因。

**4. 重要變化不要只動 opacity。** 淡入要配位移或縮放，不然像投影片切頁。

**5. 三分之一法則（兩條）。** 單次位移不超過畫面的三分之一（1080p 就是 360px，實務上 30–60px 就夠）。
三個以上元素時，同一瞬間在動的不超過三分之一，所以三個數字要錯開，不要一起跳出來。

**6. 錯開（stagger）有預算。** 整組錯開總長不超過 500ms。

| 樣式 | 每個間隔 | 總預算 | 用在 |
|---|---|---|---|
| 標準 | 50–100ms | <400ms | 卡片、數字、清單項 |
| 戲劇 | 100–200ms | <600ms | 片頭主角一個一個落定 |
| 細密 | 20–40ms | <200ms | 表格格子、一排小圖示 |

**7. 三層才不會「扁」。** 主角（觀眾盯著的那個）、配角（陰影、底線、進度條）、背景（光暈緩慢呼吸）。
樣板裡：主標是主角、底部進度條是配角、`.glow` 是背景。少一層就會像模板。

**8. 距離放大時長。** 100px 當基準，200px 乘 1.3，400px 乘 1.6。

**9. 數字頁的性格可以比片頭強一級**（Corporate 片頭接 Energetic 數字頁），但音效要跟上，不然會像出 bug。

**10. 出問題先對這張表。**

| 看起來 | 原因 | 修 |
|---|---|---|
| 像機器、生硬 | linear 或沒有弧線 | 換 `power3.out`，位移加一點 x 偏移 |
| 太慢、拖 | 時長超過性格表 | 查表，進場改 `*.out` |
| 便宜、扁 | 只有主角一層 | 加配角與背景 |
| 眼花 | 同時動的太多 | 三分之一法則，降幅度 |
| 沒個性 | 每個元素緩動都不同 | 整片統一一種性格 |

---

## 動畫節奏的參考值（實測 6 秒片頭）

| 元素 | 進場 | 時長 | ease | 對應規則 |
|---|---|---|---|---|
| Logo／emoji | 0.2s | 0.6 | `back.out(1.7)` 彈一下 | 規則 1 的唯一例外 |
| 主標 | 0.6s | 0.7 | `power3.out`，y 從 +40 到 0 | Corporate 進場減速、位移 40px |
| 副標 | 1.0s | 0.6 | `power3.out`，y 從 +30 到 0 | 和主標錯開 400ms，戲劇級 stagger |
| 整組退場 | 2.5s | 0.4 | `power2.in`，y 到 −30，`stagger: .05` | 退場加速、比進場短四成 |
| 數字跑動 | 下一場開始 +0.2s | 1.2 | `power2.out`，三個數字各錯開 0.15s | 三分之一法則、stagger 總長 300ms |
| 底部進度條 | 0 | 全長 | `none`，`scaleX` 0→1，告訴觀眾這段多長 | linear 只給進度條；它是配角層 |
| 背景光暈 | 0 | 全長 | 不動或 `sine.inOut` 極慢呼吸 | 背景層 |

位移量 30–40px 就夠，超過 60px 會像簡報特效。整場 `#root` 不要再加慢推，HyperFrames 的場次本身
就在動。

---

## 踩過的坑

| 現象 | 原因 | 解法 |
|---|---|---|
| 第一次跑 `hf_scene.py` 等了快一分鐘沒反應 | `npm install hyperframes` 加 npx 冷啟動 | 正常，之後 15 秒內 |
| lint 說 `font_family_without_font_face` | 中文系統字型沒宣告 | 上面第 5 條的三行 `@font-face local()` |
| lint 說 `nested_structure_needs_subcomposition`（warning） | 一個 clip 裡有巢狀 div | 可以忽略，只有要用它的 Studio 編輯器才需要拆子 composition |
| 渲染出來無聲 | `<audio>` 沒有 `id`，或 `src` 路徑錯 | 每個 audio 加 id；音效要先用 `--sfx` 複製進專案 |
| 音效比配樂大很多、自檢報「段落斷層」 | impact 原檔 −7 dB | `data-volume` 0.3，渲染後用 `qa_check.py` 量；音效落點高出配樂 3 dB 以內才算對 |
| 接進 `spec.json` 後音效不見了 | 影片素材預設只取畫面 | 場次加 `"keep_audio": true` |
| 自檢說取樣率 48000 | HyperFrames 片段是 48k | `build_video.py` 已固定輸出 44.1k，看到這個代表用了舊版腳本 |
| 片段最後一格停住不動 | 時間軸比 `data-duration` 短 | 兩者對齊，或讓最後 0.4 秒做淡出 |
| 中文字擠出框 | `@font-face local()` 在 Windows 退到正黑體，字寬不同 | 分鏡階段就會看到；字級降 10% 或換行 |
| 它問要不要裝 skill／回饋評分 | CLI 的互動提示 | `hf_scene.py` 已設 `HYPERFRAMES_SKIP_SKILLS=1` 與 `--non-interactive`，不要手動裝 |

---

## 給 Windows 使用者

- 要先裝 **Node.js 22 以上**（`winget install OpenJS.NodeJS.LTS`），`qa_check.py --env` 會檢查。
  沒有 Node 就沒有 L4，Q7 不要給這個選項。
- 系統字型是微軟正黑體，`@font-face` 的 `local("Microsoft JhengHei")` 那行就是為它寫的。
- 渲染用的 Chrome 和 `render_text.py` 共用同一支，不用另外裝。
