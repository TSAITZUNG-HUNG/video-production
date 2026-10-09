#!/usr/bin/env python3
"""影片製作的環境自檢與交片前自檢。

用法：
  qa_check.py --env              # 第 0 步：環境自檢（做圖做片之前先跑）
  qa_check.py 影片.mp4            # 交片前：抽格 ＋ 音量 ＋ 規格，全部跑
  qa_check.py 影片.mp4 --frames   # 只抽格
  qa_check.py 影片.mp4 --audio    # 只量音量
  qa_check.py 影片.mp4 -n 12      # 抽 12 格（預設 9）
"""
import argparse, json, math, os, shutil, subprocess, sys, tempfile

# ---------------------------------------------------------------- 工具

def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)

def find_chrome():
    """跨平台找 Chrome/Chromium/Edge。找不到回 None。"""
    cands = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    for c in cands:
        if os.path.exists(c):
            return c
    for n in ("google-chrome", "google-chrome-stable", "chromium",
              "chromium-browser", "chrome", "msedge"):
        p = shutil.which(n)
        if p:
            return p
    return None

def ffmpeg_filters():
    r = sh(["ffmpeg", "-hide_banner", "-filters"])
    return r.stdout if r.returncode == 0 else ""

# ---------------------------------------------------------------- 環境自檢

def env_check():
    ok, warn, bad = [], [], []

    ff = shutil.which("ffmpeg")
    if ff:
        v = sh(["ffmpeg", "-version"]).stdout.splitlines()[0]
        ok.append(f"ffmpeg：{v.split(' Copyright')[0]}")
    else:
        bad.append("ffmpeg 沒有安裝 → macOS：brew install ffmpeg／"
                   "Windows：winget install Gyan.FFmpeg")

    ch = find_chrome()
    if ch:
        ok.append(f"Chrome：{ch}")
    else:
        bad.append("找不到 Chrome/Chromium/Edge → 版面轉圖需要它，請先安裝 Chrome")

    node = shutil.which("node")          # 只有 L4（HyperFrames 動態圖形）要用，所以缺了是 ⚠️ 不是 ❌
    if node:
        nv = sh([node, "--version"]).stdout.strip().lstrip("v")
        try:
            major = int(nv.split(".")[0])
        except ValueError:
            major = 0
        if major >= 22:
            ok.append(f"Node.js {nv} → Q7 可以給 L4 動態圖形（HyperFrames）")
        else:
            warn.append(f"Node.js {nv} 太舊（HyperFrames 需要 22+）→ Q7 不要給 L4")
    else:
        warn.append("沒有 Node.js → Q7 不要給 L4 動態圖形（要的話：brew install node／"
                    "winget install OpenJS.NodeJS.LTS）")

    if ff:
        F = ffmpeg_filters()
        need = ["zoompan", "xfade", "overlay", "acrossfade", "afade", "loudnorm"]
        miss = [n for n in need if f" {n} " not in F]
        if miss:
            bad.append(f"ffmpeg 缺少必要濾鏡：{'、'.join(miss)} → 換完整版的 ffmpeg")
        else:
            ok.append("必要濾鏡齊全（zoompan / xfade / overlay / acrossfade / loudnorm）")

        has_text = ("drawtext" in F) or ("subtitles" in F)
        if has_text:
            ok.append("ffmpeg 可以畫字（有 drawtext／subtitles）→ 字幕可以走 srt 燒字")
        else:
            warn.append("ffmpeg 不能畫字（沒有 drawtext／subtitles）→ 這是常態。"
                        "所有文字與字幕都走 HTML 轉 PNG，不要用 drawtext")

        D = sh(["ffmpeg", "-hide_banner", "-devices"]).stdout
        if "avfoundation" in D:
            L = sh(["ffmpeg", "-f", "avfoundation", "-list_devices", "true", "-i", ""]).stderr
            if "capture screen" in L.lower():
                ok.append("可以螢幕錄影（avfoundation）→ 記得系統設定要先授權螢幕錄製")
            else:
                warn.append("avfoundation 在，但列不到螢幕裝置 → 多半是沒授權螢幕錄製，"
                            "改成請使用者自己錄")
        elif "gdigrab" in D:
            ok.append("可以螢幕錄影（gdigrab，Windows）")
        else:
            warn.append("不能自動螢幕錄影 → 3–10 分鐘那一檔要請使用者自己錄畫面")

    if sys.platform == "darwin":
        r = sh(["say", "-v", "?"])
        zh = [l for l in r.stdout.splitlines() if "zh_TW" in l or "zh_CN" in l]
        tw = [l.split()[0] for l in r.stdout.splitlines() if "zh_TW" in l]
        seen, names = set(), []
        for n in tw:                      # 同一把聲音會有 zh_TW/zh_CN 兩筆，去重
            if n not in seen:
                seen.add(n); names.append(n)
        if zh:
            ok.append(f"有中文 TTS（台灣中文 {len(names)} 種，例如 "
                      f"{'、'.join(names[:5])}）→ 可提供自動旁白")
        else:
            warn.append("沒有中文 TTS 語音 → 旁白只能請使用者自己錄")
    else:
        warn.append("非 macOS，沒有系統中文 TTS → 旁白只能請使用者自己錄")

    fonts = []
    for d in ("/System/Library/Fonts", "/Library/Fonts",
              os.path.expanduser("~/Library/Fonts"), "C:\\Windows\\Fonts",
              "/usr/share/fonts",
              # macOS 15 起 PingFang 等系統字型搬到這裡，不加會誤報「找不到中文字型」
              "/System/Library/AssetsV2/com_apple_MobileAsset_Font7"):
        if not os.path.isdir(d):
            continue
        try:                              # 要遞迴：macOS 的字型有一層 Supplemental/
            for root, _, files in os.walk(d):
                fonts += files
        except OSError:
            pass
    blob = " ".join(fonts).lower()
    found = [n for n, k in [("PingFang", "pingfang"), ("Noto Sans TC", "notosanstc"),
                            ("Noto Sans CJK", "notosanscjk"), ("微軟正黑體", "msjh"),
                            ("Heiti", "heiti"), ("STHeiti", "stheiti")]
             if k in blob.replace(" ", "").replace("-", "").replace("_", "")]
    if found:
        ok.append(f"中文字型：{'、'.join(found)}")
    else:
        warn.append("找不到常見中文字型 → 版面一定要寫完整的 font-family fallback")

    try:
        import numpy  # noqa
        ok.append(f"numpy {numpy.__version__}（音樂合成要用）")
    except ImportError:
        bad.append("沒有 numpy → pip3 install numpy（音樂合成要用）")
    try:
        from PIL import Image  # noqa
        import PIL
        ok.append(f"Pillow {PIL.__version__}（抽格拼圖要用）")
    except ImportError:
        bad.append("沒有 Pillow → pip3 install Pillow（抽格拼圖要用）")

    print("\n" + "=" * 66)
    print("  影片製作環境自檢")
    print("=" * 66)
    for m in ok:
        print(f"  ✅  {m}")
    for m in warn:
        print(f"  ⚠️   {m}")
    for m in bad:
        print(f"  ❌  {m}")
    print("=" * 66)
    if bad:
        print("\n  🚫 有 ❌ 就先解決，不要開始問使用者題目——素材收完才發現做不出來最傷。\n")
        return 1
    print("\n  可以開始了。⚠️ 的項目會影響「能給使用者哪些選項」，記得照 SKILL.md 的判讀規則。\n")
    return 0

# ---------------------------------------------------------------- 影片資訊

def probe(path):
    r = sh(["ffprobe", "-v", "error", "-print_format", "json",
            "-show_format", "-show_streams", path])
    if r.returncode != 0:
        print(f"❌ 讀不到影片：{path}\n{r.stderr}")
        sys.exit(1)
    return json.loads(r.stdout)

def spec_check(path):
    info = probe(path)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    dur = float(info["format"]["duration"])
    rows, bad = [], 0

    def chk(name, got, want, hard=True):
        nonlocal bad
        try:                       # 30.0 和 30 是同一件事，不要字串比較
            good = abs(float(got) - float(want)) < 1e-6
        except (TypeError, ValueError):
            good = (str(got) == str(want))
        if not good and hard:
            bad += 1
        rows.append((("✅" if good else ("❌" if hard else "⚠️ ")), name, got, want))

    if v:
        chk("解析度", f"{v['width']}×{v['height']}", "1920×1080")
        fps = v.get("r_frame_rate", "0/1")
        n, d = (fps.split("/") + ["1"])[:2]
        chk("影格率", round(float(n) / float(d), 3), 30)
        chk("視訊編碼", v["codec_name"], "h264")
        chk("像素格式", v.get("pix_fmt"), "yuv420p")
    else:
        print("❌ 沒有視訊軌"); bad += 1
    if a:
        chk("音訊編碼", a["codec_name"], "aac")
        chk("取樣率", a.get("sample_rate"), "44100", hard=False)
        chk("聲道", a.get("channels"), 2, hard=False)
    else:
        rows.append(("⚠️ ", "音訊軌", "沒有", "aac"))

    fs = sh(["ffprobe", "-v", "trace", "-i", path]).stderr
    fast = "moov" in fs.split("mdat")[0] if "mdat" in fs else None
    rows.append(("✅" if fast else "⚠️ ", "faststart", "有" if fast else "不確定／沒有", "有"))

    print("\n── ③ 規格核對 ────────────────────────────────────")
    for mk, name, got, want in rows:
        print(f"  {mk} {name:<10} {str(got):<16} 應為 {want}")
    print(f"  ℹ️  長度 {dur:.2f} 秒　（和你計畫的秒數對一下，差超過 0.5 秒就是時間軸算錯）")
    print(f"  ℹ️  檔案 {int(info['format']['size'])/1048576:.1f} MB")
    return dur, bad

# ---------------------------------------------------------------- 抽格

def frames(path, dur, n=9, out=None):
    try:
        from PIL import Image
    except ImportError:
        print("❌ 需要 Pillow：pip3 install Pillow")
        return
    out = out or (os.path.splitext(path)[0] + "_自檢抽格.jpg")
    tmp = tempfile.mkdtemp()
    ts = [round(dur * (i + 0.5) / n, 2) for i in range(n)]
    ims = []
    for i, t in enumerate(ts):
        f = os.path.join(tmp, f"f{i}.jpg")
        sh(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", path,
            "-frames:v", "1", "-q:v", "4", "-vf", "scale=640:-1", f])
        if os.path.exists(f):
            ims.append((t, Image.open(f)))
    if not ims:
        print("❌ 抽格失敗")
        return
    cols = 3 if n <= 9 else 4
    rows_ = math.ceil(len(ims) / cols)
    w, h = ims[0][1].size
    sheet = Image.new("RGB", (w * cols, h * rows_), (24, 24, 28))
    for i, (t, im) in enumerate(ims):
        sheet.paste(im, ((i % cols) * w, (i // cols) * h))
    sheet.save(out, quality=86)
    print("\n── ① 抽格（一定要真的看過這張圖）────────────────────")
    print(f"  已存：{out}")
    print(f"  時間點：{'、'.join(str(t) + 's' for t, _ in ims)}")
    print("""  照這九項看：
   1 第一格是不是想給人看的畫面（那就是 LINE／YouTube 的縮圖）
   2 文字有沒有被裁掉（慢推縮放太大最常見）
   3 按鈕／重點有沒有被裁掉
   4 有沒有元素疊在一起
   5 表格欄位有沒有被切斷
   6 數字是不是真的有值（整欄「—」或 0 就是讀到舊資料了）
   7 轉場中間那一格好不好看
   8 示意動畫有沒有被抽到中途（會像瑕疵）
   9 邊緣有沒有錯色的框（pad 填色不對）""")

# ---------------------------------------------------------------- 音量

def audio(path, dur):
    try:
        import numpy as np
    except ImportError:
        print("❌ 需要 numpy：pip3 install numpy")
        return
    tmp = os.path.join(tempfile.mkdtemp(), "a.wav")
    r = sh(["ffmpeg", "-v", "error", "-y", "-i", path, "-vn",
            "-ac", "2", "-ar", "44100", tmp])
    if not os.path.exists(tmp):
        print(f"\n── ② 音量 ──\n  ⚠️  這支片沒有音訊軌，跳過。{r.stderr[:200]}")
        return
    import wave
    w = wave.open(tmp)
    a = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2) / 32768.0
    SR = w.getframerate()
    # 逐秒算 RMS 與峰值
    secs = []
    for s in range(int(len(a) / SR)):
        seg = a[s * SR:(s + 1) * SR]
        if len(seg) < SR // 4:
            break
        secs.append((20 * math.log10(max(float(np.sqrt((seg ** 2).mean())), 1e-6)),
                     float(np.abs(seg).max())))

    # ⚠️ 不要逐秒比相鄰兩秒！重磅片頭本來就是「重擊 → 安靜 → 重擊」，
    #    那種起伏是設計，逐秒比會整片亮紅燈（我自己踩過這個誤報）。
    #    真正的問題是「持續性的音量斷層」——本來平穩，突然掉下去而且沒回來。
    #    所以改成比較接縫前後各 3 秒的平均，差超過 4 dB 才報。
    WIN, THRESH = 3, 4.0
    def mean_db(lo, hi):
        v = [r for r, _ in secs[max(0, lo):hi]]
        return sum(v) / len(v) if v else None

    print("\n── ② 逐秒音量（比較接縫前後 3 秒平均，差 > 4 dB 才是問題）──")
    alerts = []
    for s, (rms, pk) in enumerate(secs):
        flag = ""
        before, after = mean_db(s - WIN, s), mean_db(s, s + WIN)
        # 最後 2 秒不檢查斷層——結尾本來就要淡出，那是設計不是缺陷
        near_end = s >= len(secs) - 2
        if before is not None and after is not None and len(secs) > 2 * WIN and not near_end:
            if abs(after - before) > THRESH:
                flag += f" ← ⚠️ 段落斷層：前 3 秒均 {before:.1f} → 後 3 秒均 {after:.1f}"
                alerts.append((f"{s}s", "斷層", round(abs(after - before), 1)))
        if pk > 0.98:                      # AAC 編碼會稍微過衝，0.95 太嚴
            flag += f" ← ⚠️ 峰值 {pk:.2f} 已削頂"
            alerts.append((f"{s}s", "削頂"))
        print(f"  {s:3d} s  {rms:6.1f} dB {'#' * max(0, int(rms + 40))}{flag}")
    # 結尾檢查看最後 0.3 秒。門檻 −25 dB：−30 太嚴，正常的淡出尾巴會被誤判
    tail = a[-int(SR * 0.3):]
    tail_rms = 20 * math.log10(max(float(np.sqrt((tail ** 2).mean())), 1e-6))
    if tail_rms > -25:
        print(f"  ⚠️  最後 0.3 秒還有 {tail_rms:.1f} dB → 結尾沒淡出，會突然斷掉")
        alerts.append(("結尾", "沒淡出"))
    print(f"\n  {'✅ 音量沒問題' if not alerts else f'❌ {len(alerts)} 處要修：{alerts}'}")

# ---------------------------------------------------------------- main

def main():
    p = argparse.ArgumentParser()
    p.add_argument("video", nargs="?")
    p.add_argument("--env", action="store_true", help="環境自檢")
    p.add_argument("--frames", action="store_true", help="只抽格")
    p.add_argument("--audio", action="store_true", help="只量音量")
    p.add_argument("-n", type=int, default=9, help="抽幾格（預設 9）")
    p.add_argument("-o", help="抽格拼圖的輸出路徑")
    args = p.parse_args()

    if args.env or not args.video:
        sys.exit(env_check())
    if not os.path.exists(args.video):
        print(f"❌ 找不到檔案：{args.video}")
        sys.exit(1)

    only = args.frames or args.audio
    dur, bad = (probe(args.video), 0)[1], 0
    dur = float(probe(args.video)["format"]["duration"])
    if not only:
        dur, bad = spec_check(args.video)
    if args.frames or not only:
        frames(args.video, dur, args.n, args.o)
    if args.audio or not only:
        audio(args.video, dur)
    if not only:
        print("\n" + "=" * 66)
        print("  兩項自檢都看過了嗎？抽格那張圖要真的打開看，不是跑完就算。")
        print("  有問題 → 改素材或 spec → 重新產片 → 重跑這支。只修不驗最容易漏。")
        print("=" * 66 + "\n")
        sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
