#!/usr/bin/env python3
"""HTML → PNG（版面頁、透明疊圖層、字幕）。

多數 ffmpeg 版本沒有 libfreetype／libass，drawtext 和 subtitles 濾鏡不存在，
所以影片裡所有的字都要先變成 PNG。這支就是做這件事的。

  # 版面頁：960×540 的 CSS 版面 → 1920×1080 的 PNG
  render_text.py sc1.html -o sc1.png

  # 透明疊圖層（標題動畫、掃光、標註）：直接就是 1920×1080
  render_text.py layer.html -o layer.png --transparent

  # 字幕：一句一張透明 PNG，並印出可以貼進 spec.json 的 overlays 陣列
  render_text.py --subs 旁白.srt --out-dir subs/

  # 手繪標註風的圖（截圖當主角，直接用 1920 版面比較好對位）
  render_text.py warm.html -o warm.png --native
"""
import argparse, json, os, re, shutil, subprocess, sys

def find_chrome():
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
    print("❌ 找不到 Chrome/Chromium/Edge。版面轉圖需要它，請先安裝 Chrome。")
    sys.exit(1)

# 完整的中文字型 fallback。只寫 PingFang TC 在 Windows 會默默換字、版面爆掉，
# 而且你在自己的 Mac 上看不出來。
FONT_STACK = ('-apple-system,"PingFang TC","Noto Sans TC",'
              '"Microsoft JhengHei","Heiti TC","Hiragino Sans GB",sans-serif')

def shot(html, out, w, h, scale, transparent, budget=2500):
    ch = find_chrome()
    cmd = [ch, "--headless", "--disable-gpu", "--hide-scrollbars",
           f"--force-device-scale-factor={scale}",
           f"--window-size={w},{h}",
           f"--virtual-time-budget={budget}",
           "--allow-file-access-from-files"]
    if transparent:
        cmd.append("--default-background-color=00000000")
    cmd += [f"--screenshot={out}", "file://" + os.path.abspath(html)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if not os.path.exists(out):
        print(f"❌ 轉圖失敗：{html}\n{r.stderr[-1200:]}")
        sys.exit(1)
    try:
        from PIL import Image
        print(f"✅ {out}　{Image.open(out).size}")
    except ImportError:
        print(f"✅ {out}")

# ---------------------------------------------------------------- 字幕

def parse_srt(path):
    """回傳 [(起秒, 迄秒, 文字)]。srt 由語音辨識產生，時間碼直接沿用。"""
    txt = open(path, encoding="utf-8-sig").read().replace("\r", "")
    cues = []
    for blk in re.split(r"\n\s*\n", txt.strip()):
        lines = [l for l in blk.split("\n") if l.strip()]
        if len(lines) < 2:
            continue
        tl = next((l for l in lines if "-->" in l), None)
        if not tl:
            continue
        def sec(s):
            s = s.strip().replace(",", ".")
            hh, mm, ss = s.split(":")
            return int(hh) * 3600 + int(mm) * 60 + float(ss)
        a, b = tl.split("-->")
        body = " ".join(lines[lines.index(tl) + 1:]).strip()
        if body:
            cues.append((sec(a), sec(b), body))
    return cues

SUB_TPL = """<meta charset="utf-8"><style>
 *{{box-sizing:border-box;margin:0;padding:0}}
 html,body{{width:1920px;height:1080px;overflow:hidden;background:transparent}}
 body{{font-family:{font}}}
 .wrap{{position:absolute;left:0;right:0;bottom:88px;display:flex;justify-content:center}}
 .cue{{max-width:1500px;text-align:center;font-size:{size}px;font-weight:800;
      line-height:1.35;color:#fff;background:rgba(0,0,0,.72);
      padding:12px 26px;border-radius:8px;
      text-shadow:0 2px 6px rgba(0,0,0,.6)}}
</style><div class="wrap"><div class="cue">{text}</div></div>"""

def render_subs(srt, out_dir, size):
    os.makedirs(out_dir, exist_ok=True)
    cues = parse_srt(srt)
    if not cues:
        print(f"❌ {srt} 讀不到任何字幕")
        sys.exit(1)
    overlays = []
    for i, (a, b, text) in enumerate(cues):
        html = os.path.join(out_dir, f"sub_{i:03d}.html")
        png = os.path.join(out_dir, f"sub_{i:03d}.png")
        open(html, "w", encoding="utf-8").write(
            SUB_TPL.format(font=FONT_STACK, size=size,
                           text=text.replace("&", "&amp;").replace("<", "&lt;")))
        shot(html, png, 1920, 1080, 1, True, budget=900)
        overlays.append({"src": os.path.relpath(png, os.path.dirname(out_dir) or "."),
                         "start": round(a, 2), "end": round(b, 2)})
    js = os.path.join(out_dir, "overlays.json")
    json.dump(overlays, open(js, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\n✅ {len(overlays)} 句字幕，PNG 在 {out_dir}/")
    print(f"   把 {js} 的內容貼進 spec.json 的 \"overlays\"")
    print("\n⚠️  語音辨識最常錯的是人名、專有名詞、數字（iBV 會變成「愛比威」）。")
    print("   影片會被公開播，這幾類一定要人工掃一遍再轉圖。")

# ---------------------------------------------------------------- main

def main():
    p = argparse.ArgumentParser()
    p.add_argument("html", nargs="?", help="要轉圖的 HTML")
    p.add_argument("-o", "--out", help="輸出的 PNG")
    p.add_argument("--transparent", action="store_true",
                   help="背景透明（疊圖層用）；同時切成 1920×1080 @1x")
    p.add_argument("--native", action="store_true",
                   help="直接用 1920×1080 版面 @1x（截圖當主角的手繪標註風用這個）")
    p.add_argument("--budget", type=int, default=2500,
                   help="等 CSS／字型／圖片載入的毫秒數，太小會拍到半成品")
    p.add_argument("--subs", help="srt 檔，一句轉一張透明 PNG")
    p.add_argument("--out-dir", default="subs", help="字幕 PNG 的輸出資料夾")
    p.add_argument("--sub-size", type=int, default=34, help="字幕字級（1920 版面）")
    args = p.parse_args()

    if args.subs:
        render_subs(args.subs, args.out_dir, args.sub_size)
        return
    if not args.html:
        p.error("要給一個 HTML，或用 --subs")
    out = args.out or (os.path.splitext(args.html)[0] + ".png")
    if args.transparent or args.native:
        # 疊圖層與手繪標註風都用最終尺寸 @1x：前者要和影片逐像素對位，
        # 後者的主角是真實截圖，用原尺寸貼才不會被縮小。
        shot(args.html, out, 1920, 1080, 1, args.transparent, args.budget)
    else:
        # 版面頁：960×540 的 CSS 放大 2 倍。字級寫 14–36px 就跟平常寫網頁一樣，
        # 不用去算 32px、64px 這種難調的數字。
        shot(args.html, out, 960, 540, 2, False, args.budget)

if __name__ == "__main__":
    main()
