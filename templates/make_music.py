#!/usr/bin/env python3
"""合成配樂（numpy，不需要任何音源檔）。

  make_music.py --style launch --dur 7.6  --out music_intro.wav
  make_music.py --style light  --dur 29.5 --out music_main.wav
  make_music.py --style calm   --dur 40   --out music_calm.wav

  --target-rms -20     # 想讓這段和另一段接得順時，指定目標 RMS（見下）
  --fade-out 1.5       # 尾巴淡出秒數（結尾不淡出會突然斷掉）

三種結構
  launch  重磅發表：三記重擊 ＋ 兩段爬升 ＋ 明亮和聲收尾（給發表型片頭）
  light   輕快：撥奏 ＋ 輕貝斯（給教學、統整；音量平穩，讓旁白當主角）
  calm    沉穩：低頻和聲鋪底 ＋ 稀疏鋼琴音（給回顧型）

接兩段音樂的關鍵
  相鄰段落的 RMS 差不能超過 2 dB。做法：先生第二段、量它開頭的 RMS，
  再用 --target-rms 生第一段，讓第一段的尾巴收到同一個值。
  qa_check.py --audio 會逐秒印出來讓你核對。
"""
import argparse, math, wave
import numpy as np

SR = 44100

# ---------------------------------------------------------------- 音色元件

def _lp(x, a=0.25):
    """一階低通（讓合成的音色不要那麼刺）"""
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc += a * (x[i] - acc)
        y[i] = acc
    return y

def boom(dur=1.8, f0=58, f1=32, amp=1.0):
    """低頻重擊：掃頻正弦 ＋ 短瞬態"""
    m = int(SR * dur); x = np.arange(m) / SR
    f = f0 * np.exp(-x * 2.2) + f1
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-x * 2.0)
    click = np.random.randn(m) * np.exp(-x * 55) * 0.25
    return amp * ((body + click) * np.exp(-x * 1.7))

def riser(dur, f_start, f_end, amp=0.5):
    """爬升音：指數掃頻 ＋ 調變噪音，音量線性漸強"""
    m = int(SR * dur); x = np.arange(m) / SR
    f = f_start * (f_end / f_start) ** (x / dur)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) * 0.5 + np.sin(ph * 2) * 0.18
    y = y * 0.6 + np.random.randn(m) * 0.25 * np.sin(ph * 0.5)
    return amp * y * (np.linspace(0, 1, m) ** 1.8)

def env(dur, a, d, hold, curve=1.6):
    m = int(SR * dur); e = np.ones(m); x = np.arange(m) / SR
    ai = max(int(SR * a), 1); e[:ai] = np.linspace(0, 1, ai) ** 1.2
    ds = int(SR * (a + hold))
    if ds < m:
        e[ds:] = np.exp(-curve * (x[ds:] - x[ds]) / max(d, 1e-3))
    return e

def pad(dur, freqs, amp=0.25, a=0.4, d=1.2, hold=None, det=0.004):
    """和聲鋪底：每個音三個微失諧的正弦 ＋ 八度泛音"""
    m = int(SR * dur); x = np.arange(m) / SR
    y = np.zeros(m)
    for f in freqs:
        for k, dd in enumerate((-det, 0, det)):
            y += np.sin(2 * np.pi * f * (1 + dd) * x + k) * (0.6 if dd == 0 else 0.3)
        y += np.sin(2 * np.pi * f * 2 * x) * 0.10
    y /= len(freqs) * 1.6
    return amp * y * env(dur, a, d, dur * 0.5 if hold is None else hold)

def pluck(f, dur=0.42, amp=0.22):
    m = int(SR * dur); x = np.arange(m) / SR
    y = (np.sin(2 * np.pi * f * x) * 0.7 + np.sin(2 * np.pi * f * 2 * x) * 0.22
         + np.sin(2 * np.pi * f * 3 * x) * 0.09)
    return amp * y * np.exp(-x * 6.5)

def piano(f, dur=1.4, amp=0.22):
    m = int(SR * dur); x = np.arange(m) / SR
    y = (np.sin(2 * np.pi * f * x) * 0.62 + np.sin(2 * np.pi * f * 2 * x) * 0.24
         + np.sin(2 * np.pi * f * 3 * x) * 0.09 + np.sin(2 * np.pi * f * 4 * x) * 0.05)
    return amp * y * np.exp(-x * 2.3)

def noiseburst(dur=1.1, amp=0.3):
    m = int(SR * dur); x = np.arange(m) / SR
    nz = np.random.randn(m)
    nz = np.diff(np.concatenate([[0.0], nz])) * 0.7 + nz * 0.3   # 粗略高通
    return amp * nz * np.exp(-x * 4.5)

def rev(sig, dly=0.09, decay=0.42, taps=6):
    out = sig.copy()
    for k in range(1, taps + 1):
        d = int(SR * dly * k); g = decay ** k
        if d < len(sig):
            out[d:] += sig[:len(sig) - d] * g
    return out

# ---------------------------------------------------------------- 三種結構

class Track:
    def __init__(self, dur):
        self.n = int(SR * dur)
        self.L = np.zeros(self.n)
        self.R = np.zeros(self.n)

    def add(self, sig, st, pan=0.0, gain=1.0):
        i = int(st * SR)
        if i >= self.n:
            return
        m = min(len(sig), self.n - i)
        if m <= 0:
            return
        l = gain * (1 - max(pan, 0) * 0.7)
        r = gain * (1 + min(pan, 0) * 0.7)
        self.L[i:i + m] += sig[:m] * l
        self.R[i:i + m] += sig[:m] * r

def style_launch(t, dur):
    """重磅發表。重擊要對齊畫面事件的秒數——這裡的 0.05 / 1.75 / 3.72
       對應「開場 / 主標出現 / 品名揭示」。畫面改了，這三個數字也要改。"""
    t.add(rev(boom(2.2, 58, 30, 1.0), .11, .35), 0.05, 0, 0.95)
    t.add(pad(1.9, [55, 82.5], amp=.20, a=1.2, d=.5, hold=.2), 0.25)
    t.add(riser(0.82, 110, 900, .34), 0.93)
    t.add(rev(boom(2.0, 62, 34, .95), .10, .34), 1.75, 0, 0.9)
    t.add(rev(noiseburst(1.0, .22), .07, .30), 1.75, 0, 0.9)
    t.add(pad(1.85, [110, 130.81, 164.81], amp=.34, a=.45, d=.6, hold=.9), 1.90)
    t.add(pad(1.90, [55, 73.42], amp=.26, a=.30, d=.8, hold=1.0), 1.85)
    t.add(riser(0.50, 160, 1600, .44), 3.24)
    t.add(rev(boom(2.6, 66, 32, 1.1), .12, .40), 3.72)
    t.add(rev(noiseburst(1.4, .30), .06, .36), 3.72)
    t.add(pad(3.55, [146.83, 185.0, 220.0, 293.66], amp=.46, a=.50, d=1.1, hold=2.55), 3.80)
    t.add(pad(3.30, [587.33, 739.99], amp=.115, a=.90, d=1.2, hold=1.9), 3.95)
    ARP = [587.33, 739.99, 880.0, 1174.66, 880.0, 739.99]
    for i in range(40):
        st = 4.30 + i * 0.20
        if st > dur - 0.45:
            break
        t.add(rev(pluck(ARP[i % len(ARP)]), .075, .28, 4), st,
              (-1) ** i * 0.35, 0.30 * min(0.35 + i * 0.06, 1.0))
    for i in range(40):
        st = 4.40 + i * 0.80
        if st > dur - 0.9:
            break
        t.add(boom(0.85, 58, 34, 0.42), st, 0, 0.55)

def style_light(t, dur):
    """輕快。音量刻意平穩——這種片子多半有旁白，音樂不能搶。"""
    CH = [[261.63, 329.63, 392.0], [246.94, 293.66, 369.99],
          [220.0, 277.18, 329.63], [196.0, 246.94, 293.66]]
    ARP = [523.25, 659.25, 783.99, 1046.5, 783.99, 659.25]
    bar = 0
    st = 0.0
    while st < dur - 0.5:
        ch = CH[bar % len(CH)]
        t.add(pad(2.0, ch, amp=.17, a=.25, d=.9, hold=1.0), st, 0, 0.9)
        t.add(pluck(ch[0] / 2, 0.6, 0.26), st, 0, 0.8)                 # 貝斯
        for i in range(8):
            s2 = st + i * 0.25
            if s2 > dur - 0.4:
                break
            t.add(rev(pluck(ARP[(bar * 8 + i) % len(ARP)], 0.38, 0.20), .07, .24, 3),
                  s2, (-1) ** i * 0.3, 0.85)
        st += 2.0
        bar += 1

def style_calm(t, dur):
    """沉穩。給回顧型——留白比密度重要。"""
    CH = [[130.81, 164.81, 196.0], [116.54, 146.83, 174.61],
          [98.0, 130.81, 146.83], [110.0, 138.59, 164.81]]
    MEL = [392.0, 440.0, 523.25, 440.0, 349.23, 392.0]
    st, bar = 0.0, 0
    while st < dur - 0.5:
        t.add(pad(3.6, CH[bar % len(CH)], amp=.22, a=.9, d=1.4, hold=1.6), st, 0, 0.95)
        if bar % 2 == 0:
            t.add(rev(piano(MEL[bar % len(MEL)], 1.6, 0.20), .12, .34, 5), st + 0.4, 0.15)
        if bar % 2 == 1:
            t.add(rev(piano(MEL[(bar + 2) % len(MEL)], 1.4, 0.15), .12, .34, 5), st + 1.6, -0.15)
        st += 3.0
        bar += 1

STYLES = {"launch": style_launch, "light": style_light, "calm": style_calm}

# ---------------------------------------------------------------- 主程式

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--style", required=True, choices=sorted(STYLES))
    p.add_argument("--dur", type=float, required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--fade-out", type=float, default=1.2,
                   help="尾巴淡出秒數（0 = 不淡出，接下一段音樂時才用 0）")
    p.add_argument("--target-rms", type=float, default=None,
                   help="把最後 2 秒收到這個 RMS（dB），用來和下一段音樂對齊")
    p.add_argument("--seed", type=int, default=7)
    args = p.parse_args()

    np.random.seed(args.seed)          # 固定種子，重跑會得到一樣的結果
    t = Track(args.dur)
    STYLES[args.style](t, args.dur)
    L, R = t.L, t.R

    # 頭尾各留一點淡入淡出，不然會有「啪」的一聲
    fi = int(SR * 0.02)
    L[:fi] *= np.linspace(0, 1, fi); R[:fi] *= np.linspace(0, 1, fi)
    if args.fade_out > 0:
        fo = min(int(SR * args.fade_out), len(L))
        L[-fo:] *= np.linspace(1, 0, fo); R[-fo:] *= np.linspace(1, 0, fo)

    # 軟限幅（tanh）比硬切好聽，但仍要留 headroom 給 AAC
    soft = lambda x: np.tanh(x * 0.85) / np.tanh(0.85)
    L, R = soft(L), soft(R)

    # ⚠️ 正規化只到 0.82，不要 0.94。
    #    AAC 編碼會過衝約 1 dB：原始 0.94 → 轉出來 1.00（削頂），0.88 → 0.98（還是踩線）。
    #    0.82 轉出來大約 0.91，安全。這是實際交片後被 qa_check.py 抓出來才調的，
    #    不要為了「大聲一點」把它調回去——削頂在說明會的音響上會很明顯。
    PEAK = 0.82
    peak = max(float(np.abs(L).max()), float(np.abs(R).max()), 1e-9)
    L, R = L / peak * PEAK, R / peak * PEAK

    # 要和下一段音樂接得順：把最後 2 秒收到指定 RMS
    if args.target_rms is not None:
        seg = int(SR * 2)
        cur = 20 * math.log10(max(float(np.sqrt((L[-seg:] ** 2).mean())), 1e-9))
        g = 10 ** ((args.target_rms - cur) / 20)
        ramp = np.concatenate([np.linspace(1, g, seg // 2), np.full(seg - seg // 2, g)])
        L[-seg:] *= ramp; R[-seg:] *= ramp
        print(f"尾段 RMS {cur:.1f} → {args.target_rms:.1f} dB（乘 {g:.2f}）")

    data = np.clip(np.stack([L, R], 1), -1, 1)
    w = wave.open(args.out, "wb")
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((data * 32767).astype("<i2").tobytes())
    w.close()

    print(f"✅ {args.out}　{args.dur:.1f} 秒　style={args.style}")
    print("   逐秒音量：")
    for s in range(int(args.dur)):
        seg = data[s * SR:(s + 1) * SR]
        if len(seg) < SR // 4:
            break
        r = 20 * math.log10(max(float(np.sqrt((seg ** 2).mean())), 1e-9))
        print(f"     {s:3d} s  {r:6.1f} dB {'#' * max(0, int(r + 40))}")
    print("\n   接另一段音樂前，先確認兩邊接縫的 RMS 差在 2 dB 以內（--target-rms）")

if __name__ == "__main__":
    main()
