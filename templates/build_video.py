#!/usr/bin/env python3
"""吃一份 spec.json，算好時間軸、產生 ffmpeg 指令、合成影片。

  build_video.py spec.json              # 產生並執行
  build_video.py spec.json --dry-run    # 只印指令，不執行
  build_video.py spec.json --print-timeline   # 只印每一場的起訖秒數

為什麼要有這支：xfade 的 offset 是累積的（每個轉場都讓時間軸縮短一個轉場長度），
手算一定會錯，而且錯了要抽格才看得出來。公式在 references/ffmpeg.md。

spec.json 格式
--------------
{
  "out": "影片.mp4",
  "fps": 30,                       // 可省，預設 30
  "size": [1920, 1080],            // 可省
  "crf": 20,                       // 可省

  "scenes": [
    // 第一場不需要 trans
    // 影片素材預設只取畫面；HyperFrames 片段的音效要留就加 keep_audio（可再給 vol）
    {"src": "intro.mp4", "dur": 7.2, "kind": "video", "keep_audio": true},
    // 靜態圖：zoom 是慢推的縮放上限（1 = 不推）；上限 1.025，再多會裁掉邊緣
    {"src": "sc1.png", "dur": 4.5, "zoom": 1.025, "pad": "white",
     "trans": "fadewhite", "trans_dur": 0.6},
    {"src": "sc2.png", "dur": 4.5, "trans": "fade"}
  ],

  // 疊在「最終時間軸」上的透明 PNG（字幕、標註、掃光）
  "overlays": [
    {"src": "sub_001.png", "start": 1.2, "end": 3.4},
    // x/y 可以寫 ffmpeg 的時間運算式（做位移動畫）
    {"src": "streak.png", "start": 1.75, "end": 2.75,
     "x": "-900+(t-1.75)*2900", "y": "0"}
  ],

  // 音樂。兩段以上會用 acrossfade 接起來（xfade 寫在後一段上）
  "audio": [
    {"src": "music_intro.wav", "vol": 1.0},
    {"src": "music_main.wav", "vol": 0.85, "xfade": 0.7}
  ],

  // 旁白（可省）。有旁白時音樂會在該區間自動壓低
  "narration": {"src": "nar.wav", "start": 7.2, "end": 34.0, "duck": 0.28}
}
"""
import argparse, json, os, subprocess, sys

def die(msg):
    print(f"❌ {msg}")
    sys.exit(1)

def build(spec, spec_dir):
    fps = spec.get("fps", 30)
    W, H = spec.get("size", [1920, 1080])
    scenes = spec.get("scenes") or die("spec 裡沒有 scenes")
    overlays = spec.get("overlays", [])
    audio = spec.get("audio", [])
    nar = spec.get("narration")

    def path(p):
        q = p if os.path.isabs(p) else os.path.join(spec_dir, p)
        if not os.path.exists(q):
            die(f"找不到素材：{q}")
        return q

    # ---------------- 時間軸（references/ffmpeg.md 的公式）----------------
    # offset(i) = Σdur[0..i-1] − ΣT[1..i]  ；  總長 = Σdur − ΣT
    trans = [None] + [float(s.get("trans_dur", 0.5)) for s in scenes[1:]]
    offsets, acc_d, acc_t = [], 0.0, 0.0
    for i, s in enumerate(scenes):
        if i == 0:
            acc_d += float(s["dur"])
            continue
        acc_t += trans[i]
        offsets.append(round(acc_d - acc_t, 3))
        acc_d += float(s["dur"])
    total = round(acc_d - acc_t, 3)

    timeline = []
    t = 0.0
    for i, s in enumerate(scenes):
        if i > 0:
            t = offsets[i - 1]
        timeline.append((i, s["src"], round(t, 3), round(t + float(s["dur"]), 3)))

    # ---------------- 輸入 ----------------
    inputs, fc = [], []
    for i, s in enumerate(scenes):
        d = float(s["dur"])
        if s.get("kind") == "video":
            inputs += ["-i", path(s["src"])]
        else:
            inputs += ["-loop", "1", "-t", str(d), "-i", path(s["src"])]
    ov_base = len(scenes)
    for o in overlays:
        inputs += ["-loop", "1", "-t", str(total), "-i", path(o["src"])]
    au_base = ov_base + len(overlays)
    for a in audio:
        inputs += ["-i", path(a["src"])]
    nar_idx = None
    if nar:
        nar_idx = au_base + len(audio)
        inputs += ["-i", path(nar["src"])]

    # ---------------- 每一場的預處理 ----------------
    for i, s in enumerate(scenes):
        d = float(s["dur"])
        if s.get("kind") == "video":
            fc.append(f"[{i}:v]scale={W}:{H},setsar=1,trim=duration={d},"
                      f"setpts=PTS-STARTPTS,fps={fps}[v{i}]")
        else:
            zoom = float(s.get("zoom", 1.025))
            if zoom > 1.03:
                print(f"⚠️  第 {i} 場 zoom={zoom} 超過 1.025，畫面邊緣的內容會被裁掉")
            pad = s.get("pad", "white")
            frames = int(d * fps) + 2
            z = ("z='1'" if zoom <= 1.0
                 else f"z='min(zoom+{(zoom-1)/(d*fps):.8f},{zoom})'")
            fc.append(
                f"[{i}:v]scale={W}:{H}:force_original_aspect_ratio=decrease,"
                f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:{pad},setsar=1,"
                f"zoompan={z}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={frames}:s={W}x{H}:fps={fps},"
                f"trim=duration={d},setpts=PTS-STARTPTS[v{i}]")

    # ---------------- 轉場鏈 ----------------
    prev = "v0"
    for i in range(1, len(scenes)):
        tr = scenes[i].get("trans", "fade")
        td = trans[i]
        tag = f"x{i}"
        fc.append(f"[{prev}][v{i}]xfade=transition={tr}:duration={td}:"
                  f"offset={offsets[i-1]:.3f}[{tag}]")
        prev = tag

    # ---------------- 疊圖層（在最終時間軸上）----------------
    for k, o in enumerate(overlays):
        idx = ov_base + k
        st, en = float(o["start"]), float(o["end"])
        x, y = o.get("x", "0"), o.get("y", "0")
        fc.append(f"[{idx}:v]format=rgba,fps={fps}[ol{k}]")
        tag = f"o{k}"
        fc.append(f"[{prev}][ol{k}]overlay=x='{x}':y='{y}':"
                  f"enable='between(t,{st},{en})':shortest=1[{tag}]")
        prev = tag
    fc.append(f"[{prev}]format=yuv420p[vout]")

    # ---------------- 音軌 ----------------
    amap = None
    # 影片素材自帶的音軌（keep_audio）：對齊該場在最終時間軸上的起點
    scene_a = []
    for i, s in enumerate(scenes):
        if s.get("kind") == "video" and s.get("keep_audio"):
            ms = int(timeline[i][2] * 1000)
            fc.append(f"[{i}:a]asetpts=PTS-STARTPTS,atrim=duration={float(s['dur'])},"
                      f"volume={s.get('vol', 1.0)},adelay={ms}|{ms}[sa{i}]")
            scene_a.append(f"sa{i}")
    if audio:
        for k, a in enumerate(audio):
            idx = au_base + k
            vol = a.get("vol", 1.0)
            if nar and not a.get("no_duck"):
                # 旁白區間把音樂壓低（sidechaincompress 多數版本沒有，用分段音量）
                duck = nar.get("duck", 0.28)
                vexpr = (f"if(between(t,{float(nar['start'])},{float(nar['end'])}),"
                         f"{duck},{vol})")
                fc.append(f"[{idx}:a]asetpts=PTS-STARTPTS,"
                          f"volume='{vexpr}':eval=frame[a{k}]")
            else:
                fc.append(f"[{idx}:a]asetpts=PTS-STARTPTS,volume={vol}[a{k}]")
        cur = "a0"
        for k in range(1, len(audio)):
            xf = audio[k].get("xfade", 0.7)
            fc.append(f"[{cur}][a{k}]acrossfade=d={xf}:c1=tri:c2=tri[ax{k}]")
            cur = f"ax{k}"
        amap = cur
    if scene_a:
        # normalize=0：amix 預設會把每路音量除以路數，音樂會突然變小
        if amap:
            fc.append(f"[{amap}]" + "".join(f"[{t}]" for t in scene_a) +
                      f"amix=inputs={1 + len(scene_a)}:duration=first:"
                      f"dropout_transition=0:normalize=0[amix_s]")
            amap = "amix_s"
        elif len(scene_a) == 1:
            amap = scene_a[0]
        else:
            fc.append("".join(f"[{t}]" for t in scene_a) +
                      f"amix=inputs={len(scene_a)}:duration=longest:"
                      f"dropout_transition=0:normalize=0[amix_s]")
            amap = "amix_s"
    if nar:
        st = float(nar["start"])
        fc.append(f"[{nar_idx}:a]asetpts=PTS-STARTPTS,"
                  f"adelay={int(st*1000)}|{int(st*1000)}[nar]")
        if amap:
            fc.append(f"[{amap}][nar]amix=inputs=2:duration=first:"
                      f"dropout_transition=0,volume=1.4[aout]")
        else:
            fc.append("[nar]anull[aout]")
        amap = "aout"
    elif amap:
        fc.append(f"[{amap}]anull[aout]")
        amap = "aout"

    out = spec.get("out", "影片.mp4")
    out = out if os.path.isabs(out) else os.path.join(spec_dir, out)
    cmd = (["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"] + inputs +
           ["-filter_complex", ";".join(fc), "-map", "[vout]"] +
           (["-map", f"[{amap}]"] if amap else []) +
           ["-c:v", "libx264", "-preset", "medium",
            "-crf", str(spec.get("crf", 20)),
            "-pix_fmt", "yuv420p", "-r", str(fps)] +
           (["-c:a", "aac", "-b:a", "160k", "-ar", "44100"] if amap else ["-an"]) +   # 影片素材多半是 48k，固定成規格的 44.1k
           ["-movflags", "+faststart", "-t", f"{total:.3f}", out])
    return cmd, total, timeline, out

def main():
    p = argparse.ArgumentParser()
    p.add_argument("spec")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--print-timeline", action="store_true")
    args = p.parse_args()

    if not os.path.exists(args.spec):
        die(f"找不到 spec：{args.spec}")
    spec = json.load(open(args.spec, encoding="utf-8"))
    spec_dir = os.path.dirname(os.path.abspath(args.spec))
    cmd, total, timeline, out = build(spec, spec_dir)

    print("\n── 時間軸 ──────────────────────────────────────")
    for i, src, a, b in timeline:
        print(f"  {i:2d}  {a:7.2f} → {b:7.2f}   {os.path.basename(src)}")
    print(f"  {'':4}總長 {total:.2f} 秒　（＝Σ每場長度 − Σ轉場長度）")

    if args.print_timeline:
        return
    if args.dry_run:
        print("\n── ffmpeg 指令 ─────────────────────────────────")
        print(" ".join(f"'{c}'" if (" " in c or ";" in c) else c for c in cmd))
        return

    print(f"\n合成中…（{total:.1f} 秒的片子，1080p 大約要 {int(total*1.5)}–{int(total*4)} 秒）")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("❌ ffmpeg 失敗：\n" + (r.stderr[-2500:] or r.stdout[-2500:]))
        print("\n常見原因見 references/ffmpeg.md 最後的「踩過的坑」表。")
        sys.exit(1)
    print(f"✅ 已輸出：{out}")
    print("\n⚠️  還沒完：一定要跑交片前自檢，兩項都看過才算做完")
    print(f"   python3 {os.path.join(os.path.dirname(os.path.abspath(__file__)), 'qa_check.py')} \"{out}\"")

if __name__ == "__main__":
    main()
