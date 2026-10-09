# video-production — 給 Claude Code 的影片製作 skill

把「文字重點＋截圖＋錄音」做成 1 到 10 分鐘的成品影片：發表型、回顧型、統整型。
不用剪輯軟體，全部是 HTML 排版 → headless Chrome 轉圖 → ffmpeg 合成；可自動配樂、旁白、字幕，
選配 HyperFrames 做片頭與數字頁的動態圖形。

這個 skill 的核心不是特效，是**先問對十三個問題**（給誰看、要他做什麼、放幾個重點、配色、
動畫等級、音樂、旁白、字幕……），再開工。流程在 [SKILL.md](SKILL.md)。

---

## 安裝

### 最快：把連結丟給 Claude Code

在 Claude Code 裡直接說：

```text
幫我安裝這個 skill：https://github.com/TSAITZUNG-HUNG/video-production
```

Claude 會照下面「給 Claude 的安裝步驟」做。

### 手動：一行 git clone

```bash
git clone https://github.com/TSAITZUNG-HUNG/video-production.git ~/.claude/skills/video-production
```

Windows（PowerShell）：

```powershell
git clone https://github.com/TSAITZUNG-HUNG/video-production.git "$env:USERPROFILE\.claude\skills\video-production"
```

裝完**重開 Claude Code**，說「做一支影片」就會觸發。更新用 `git pull`。

### 用 skills CLI

```bash
npx skills add TSAITZUNG-HUNG/video-production
```

---

## 給 Claude 的安裝步驟

如果你是 Claude Code，使用者把這個 repo 的連結給你並要你安裝：

1. `git clone https://github.com/TSAITZUNG-HUNG/video-production.git ~/.claude/skills/video-production`
   （Windows 是 `%USERPROFILE%\.claude\skills\video-production`）。目錄已存在就 `git pull`。
2. 跑環境自檢並把結果唸給使用者：
   ```bash
   python3 ~/.claude/skills/video-production/templates/qa_check.py --env
   ```
3. 缺 ffmpeg 或 Chrome 就先給安裝指令（下表）。Node.js 是選配，只有 L4 動態圖形要用，缺了不用擋。
4. 提醒使用者重開 Claude Code 讓 skill 載入。

---

## 需要先裝的東西

`qa_check.py --env` 會一項一項告訴你缺什麼。

| | macOS | Windows |
|---|---|---|
| ffmpeg | `brew install ffmpeg` | `winget install Gyan.FFmpeg` |
| Chrome | 從 google.com/chrome 下載 | 同左 |
| Python 套件 | `pip3 install numpy Pillow` | `pip install numpy Pillow` |
| Node.js 22+（**選配**，只有 L4 動態圖形要） | `brew install node` | `winget install OpenJS.NodeJS.LTS` |

Windows 使用者會遇到的四件事，先講：

1. 沒有蘋方字體，版面會用微軟正黑體，字寬不同，**版面要重新看過一次**
2. 沒有系統中文 TTS，旁白只能自己錄
3. 螢幕錄影走 `gdigrab` 而不是 `avfoundation`
4. L4 的中文也會落到正黑體，分鏡那一步就會看到，字級降一成或換行再渲染

---

## 檔案

```
SKILL.md                     決策流程與十三題
references/
  pipeline.md                管線總覽、三種長度、螢幕錄影、旁白
  visuals.md                 版面、配色、字型 fallback、動畫等級、兩種圖片風格
  ffmpeg.md                  合成、時間軸公式、字幕、踩過的坑
  audio.md                   配樂、外部音檔、音量接縫、音效
  qa.md                      交片前的兩項硬性自檢
  hyperframes.md             L4 動態圖形：HyperFrames 合約、動態規則、音效、分鏡→渲染
templates/
  slide.html                 版面樣板（配色變數 ＋ 三種骨架）
  render_text.py             HTML → PNG（版面／疊圖層／字幕）
  make_music.py              配樂合成（launch／light／calm）
  build_video.py             spec.json → mp4（自己算時間軸）
  qa_check.py                環境自檢 ＋ 交片前自檢
  hf_scene.html              L4 場次樣板（片頭 ＋ 關鍵數字，含音效）
  hf_scene.py                L4：lint → 分鏡拼圖 →（確認後）渲染 mp4
```

---

## 致謝

- L4 動態圖形引擎用 [HyperFrames](https://github.com/heygen-com/hyperframes)（Apache 2.0），只用 CLI，不裝它的 skill。
  內建音效來自 Pixabay，可商用免標註。
- 動態節奏的規則抄自 [LottieFiles motion-design-skill](https://github.com/lottiefiles/motion-design-skill)（MIT），只取影片片頭與數字頁用得到的部分。
