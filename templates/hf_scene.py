#!/usr/bin/env python3
"""HyperFrames L4 場次：分鏡 →（確認後）渲染。

  hf_scene.py intro.html --at 1.5,4.8 --sfx whoosh-short,impact-bass-1,pop
      → lint ＋ 抽格拼成 contact-sheet，印出路徑。先給使用者看，不渲染。
  hf_scene.py intro.html --at 1.5,4.8 --sfx ... --render -o intro.mp4
      → 使用者點頭後才加 --render。
  hf_scene.py --list-sfx
      → 列出內建 19 個音效與用途。

做的事：在暫存目錄建 HyperFrames 專案（第一次 npm install，約一分鐘）、把 HTML 放進去當
index.html、複製音效到 assets/sfx/、lint（有 error 就停）、snapshot、render。
只用 CLI，不裝它的 skill（原因見 references/hyperframes.md）。
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile

MIN_NODE = 22
ENV = dict(os.environ, HYPERFRAMES_SKIP_SKILLS="1", CI="1")

def die(msg):
    print(f"❌ {msg}"); sys.exit(1)

def sh(cmd, cwd=None, check=True, quiet=False):
    r = subprocess.run(cmd, cwd=cwd, env=ENV, capture_output=True, text=True)
    if check and r.returncode != 0:
        print(r.stdout[-3000:]); print(r.stderr[-3000:])
        die(f"指令失敗：{' '.join(cmd)}")
    if not quiet and r.stdout.strip():
        print(r.stdout.rstrip()[-2000:])
    return r

def node_ok():
    node = shutil.which("node")
    if not node:
        return None
    v = sh([node, "--version"], quiet=True).stdout.strip().lstrip("v")
    major = int(v.split(".")[0])
    return v if major >= MIN_NODE else f"too-old:{v}"

def project_dir(explicit=None):
    if explicit:
        os.makedirs(explicit, exist_ok=True); return explicit
    base = os.environ.get("HF_PROJECT_DIR") or os.path.join(tempfile.gettempdir(), "video-production-hf")
    os.makedirs(base, exist_ok=True)
    return base

def ensure_project(d):
    """專案目錄裡要有 node_modules/hyperframes、hyperframes.json、package.json。"""
    if not os.path.isdir(os.path.join(d, "node_modules", "hyperframes")):
        print("⏳ 第一次使用：npm install hyperframes（約一分鐘）…")
        if not os.path.exists(os.path.join(d, "package.json")):
            sh(["npm", "init", "-y"], cwd=d, quiet=True)
        sh(["npm", "install", "--no-audit", "--no-fund", "hyperframes"], cwd=d, quiet=True)
    if not os.path.exists(os.path.join(d, "hyperframes.json")):
        json.dump({
            "$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
            "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
            "media": {"autoProxy": True},
        }, open(os.path.join(d, "hyperframes.json"), "w"), indent=2)
    os.makedirs(os.path.join(d, "assets", "sfx"), exist_ok=True)

def sfx_dir(d):
    p = os.path.join(d, "node_modules", "hyperframes", "dist", "skills", "media-use", "audio", "assets", "sfx")
    if not os.path.isdir(p):
        die(f"找不到內建音效目錄：{p}（hyperframes 版本可能變了，去 node_modules/hyperframes 裡找 sfx/）")
    return p

def list_sfx(d):
    m = json.load(open(os.path.join(sfx_dir(d), "manifest.json")))
    print(f"{'檔名':<18}{'秒':>5}  用途")
    for k, v in m.items():
        print(f"{k:<18}{v.get('duration', 0):>5}  {v.get('description', '')}")
    print("\n授權：Pixabay Content License（可商用、免標註）。impact 類原檔很大聲，data-volume 壓到 0.5。")

def hf(d, *args):
    return ["npx", "--yes", "hyperframes", *args]

def main():
    p = argparse.ArgumentParser()
    p.add_argument("html", nargs="?", help="composition HTML（會複製成專案的 index.html）")
    p.add_argument("-o", "--out", help="渲染輸出 mp4（加 --render 才用）")
    p.add_argument("--at", default="", help="抽格秒數，逗號分隔，例如 1.5,4.8；省略則平均抽 5 格")
    p.add_argument("--sfx", default="", help="要用的內建音效，逗號分隔，例如 whoosh-short,impact-bass-1")
    p.add_argument("--render", action="store_true", help="分鏡確認後才加這個")
    p.add_argument("--quality", default="looks", help="draft／looks（預設）／delivery")
    p.add_argument("--project", help="專案目錄（預設在系統暫存目錄，可重複使用）")
    p.add_argument("--list-sfx", action="store_true")
    a = p.parse_args()

    nv = node_ok()
    if nv is None:
        die(f"沒有 Node.js → L4 做不了。macOS：brew install node；Windows：winget install OpenJS.NodeJS.LTS（需 {MIN_NODE}+）")
    if str(nv).startswith("too-old"):
        die(f"Node.js {nv.split(':')[1]} 太舊，HyperFrames 需要 {MIN_NODE}+")

    d = project_dir(a.project)
    ensure_project(d)

    if a.list_sfx:
        list_sfx(d); return
    if not a.html:
        die("要給 composition HTML（或用 --list-sfx）")
    if not os.path.exists(a.html):
        die(f"找不到 {a.html}")

    # 複製 HTML 與音效
    shutil.copy(a.html, os.path.join(d, "index.html"))
    if a.sfx:
        src = sfx_dir(d)
        for name in [s.strip() for s in a.sfx.split(",") if s.strip()]:
            f = os.path.join(src, f"{name}.mp3")
            if not os.path.exists(f):
                die(f"沒有這個音效：{name}（用 --list-sfx 看清單）")
            shutil.copy(f, os.path.join(d, "assets", "sfx", f"{name}.mp3"))
    # 檢查 HTML 引用的音效都在
    html = re.sub(r"<!--.*?-->", "", open(a.html, encoding="utf-8").read(), flags=re.S)  # 註解裡的字不算
    for ref in re.findall(r'src="assets/sfx/([^"]+)"', html):
        if not os.path.exists(os.path.join(d, "assets", "sfx", ref)):
            die(f"HTML 用到 assets/sfx/{ref}，但沒有用 --sfx 複製進來")
    for m in re.finditer(r"<audio\b(?![^>]*\bid=)[^>]*>", html):
        die(f"<audio> 沒有 id，渲染會無聲：{m.group(0)[:80]}")

    # lint：error 就停
    r = sh(hf(d, "lint"), cwd=d, check=False, quiet=True)
    errs = [l for l in r.stdout.splitlines() if l.strip().startswith("✗")]
    if errs:
        print("\n".join(r.stdout.splitlines()[-40:]))
        die(f"lint 有 {len(errs)} 個 error，先修（規則見 references/hyperframes.md）")
    tail = [l for l in r.stdout.splitlines() if "error(s)" in l]
    print("✅ lint：" + (tail[-1].strip(" ◇") if tail else "通過"))

    # 分鏡
    snap_dir = os.path.join(d, "snapshots")
    shutil.rmtree(snap_dir, ignore_errors=True)
    args = ["snapshot", "-o", snap_dir]
    args += ["--at", a.at, "--no-end"] if a.at else ["--frames", "5"]
    sh(hf(d, *args), cwd=d, quiet=True)
    sheet = os.path.join(snap_dir, "contact-sheet.jpg")
    frames = sorted(f for f in os.listdir(snap_dir) if f.endswith(".png"))
    print(f"🎞  分鏡：{sheet}")
    for f in frames:
        print(f"     {os.path.join(snap_dir, f)}")
    if not a.render:
        print("\n⏸  先自己看一次拼圖，再給使用者確認。點頭後加 --render -o 輸出.mp4")
        return

    # 渲染
    out = os.path.abspath(a.out or "scene.mp4")
    print(f"\n⏳ 渲染中（{a.quality}）…")
    r = sh(hf(d, "render", "--quality", a.quality, "-o", out), cwd=d, check=False, quiet=True)
    if r.returncode != 0 or not os.path.exists(out):
        print(r.stdout[-3000:]); print(r.stderr[-2000:])
        die("渲染失敗")
    summary = [l for l in r.stdout.splitlines() if "rendered in" in l]
    print(f"✅ {out}" + (f"　{summary[-1].strip()}" if summary else ""))
    print("   接進 spec.json：{\"src\": \"%s\", \"dur\": <秒>, \"kind\": \"video\", \"keep_audio\": true}"
          % os.path.basename(out))

if __name__ == "__main__":
    main()
