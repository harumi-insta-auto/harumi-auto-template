#!/usr/bin/env python3
"""リール（縦長の動画）を作る、いちばん小さい道具。あなたの Mac で動かします（GitHub では動かしません）。

    python3 tools/reel_maker.py --voices    # 使える声の一覧（番号と名前）
    python3 tools/reel_maker.py 1           # 第1回の動画を作る

出来るもの:  outputs/reel/ch01.mp4（1080×1920）と ch01_cover.jpg（カバー画像）
          → 2つとも、reels.py の REEL_REPO（公開リポジトリ）にそのまま置きます。

★中身は carousel_chapters.py と同じ文です。ここでは文を作りません。
  表紙 → 本文のスライド1枚ずつ → 最後の案内、の順に、文字を出しながら読み上げます。
★色は content_generator.py のブランドカラー（BASE・ACCENT など）をそのまま使います。
  投稿の色を変えれば、リールも同じ色になります。ここで色を書く必要はありません。
★読み上げは VOICEVOX（無料）です。作る前に、VOICEVOX のアプリを開いておいてください。
  声は下の SPEAKER の番号で選びます（--voices で一覧が出ます）。
  作り終えると「VOICEVOX:◯◯」と、選んだ声のクレジットを表示します。reels.py の VOICE_CREDIT に書き写します。
  🔴 使う声の利用規約は、VOICEVOX の公式サイトで**あなた自身が読んでください**（キャラクターごとに違います）。
★要るもの：VOICEVOX（アプリ）・ffmpeg（`brew install ffmpeg`）・numpy と Pillow（requirements.txt）
★入っていないもの：動く絵・効果音。足したくなったら、Claude Code に
  「tools/reel_maker.py の第◯回の本文の場面に、◯◯が動く絵を足して」と頼んでください。
★できた動画は、必ず一度、自分の目と耳で最後まで確かめてから置いてください（読み間違いはよく起きます）。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import carousel_chapters as ccfg  # noqa: E402
from content_generator import (  # noqa: E402
    ACCENT, BASE, BASE_DARK, BRAND_HANDLE, OUT_DIR, TEXT_SUB, WHITE, get_character, gradient_background, load_font,
)

# ---------------------------------------------------------------------------
# ★ここが書き換える場所です。
# ---------------------------------------------------------------------------

# 声の番号（VOICEVOX の「話者」）。--voices で一覧が出ます。初めは 12 にしてあります。
SPEAKER = 12

# 読む速さ（1.0 が標準）。速すぎて聞き取りにくければ下げます。
SPEED = 1.2

# 読み方を直したい言葉（画面の文字はそのまま・読み上げだけ変わります）。
#   上から順に置き換えます。足すときは ("note", "ノート"), のように1行ずつ。
#   初めから入れてある1つ：英語のままだと「クロード」「コード」と2語に分かれて読むので、
#   カタカナにして1つの名前として続けて読ませます。
READINGS: list[tuple[str, str]] = [
    ("Claude Code", "クロードコード"),
]

# ---------------------------------------------------------------------------

VOICEVOX_HOST = "http://127.0.0.1:50021"
W, H, FPS, SR = 1080, 1920, 30, 44100
SAFE_TOP, SAFE_BOTTOM = 270, 1500   # 上下はアプリの表示が重なるので、文字はこの内側に置く
FADE = 0.25                         # 場面の切り替え（秒）
REEL_DIR = OUT_DIR / "reel"


# --- 声 ---------------------------------------------------------------------
def _post(path: str, data: bytes | None = None, timeout: int = 60) -> bytes:
    req = urllib.request.Request(f"{VOICEVOX_HOST}{path}", data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=timeout).read()


def voices() -> list[tuple[int, str, str]]:
    """(番号, キャラクター名, 声の種類) の一覧。VOICEVOX が開いていなければ止まる。"""
    try:
        data = json.loads(urllib.request.urlopen(f"{VOICEVOX_HOST}/speakers", timeout=10).read())
    except OSError:
        sys.exit("❌ VOICEVOX が見つかりません。VOICEVOX のアプリを開いてから、もう一度実行してください。")
    return [(st["id"], sp["name"], st["name"]) for sp in data for st in sp["styles"]]


def voice_credit() -> str:
    """選んだ声のクレジット（例：VOICEVOX:ずんだもん）。"""
    for vid, name, _ in voices():
        if vid == SPEAKER:
            return f"VOICEVOX:{name}"
    sys.exit(f"❌ SPEAKER = {SPEAKER} の声がありません。--voices で番号を確かめてください。")


def speech_text(text: str) -> str:
    """読み上げ用に整える。かっこや、日本語のあいだの空白で、変な間が入らないようにする。"""
    for a, b in READINGS:
        text = text.replace(a, b)
    text = re.sub(r"[「」『』“”（）()]", "", text)
    text = re.sub(r"(?<=[^\x00-\x7f])[ 　]+|[ 　]+(?=[^\x00-\x7f])", "", text)
    return text


def synth(text: str) -> np.ndarray:
    """文を読み上げた音（-1〜1 の数の並び）。前後の無音は削る。"""
    q = _post("/audio_query?" + urllib.parse.urlencode({"text": speech_text(text), "speaker": SPEAKER}))
    query = json.loads(q)
    query.update(speedScale=SPEED, outputSamplingRate=SR, prePhonemeLength=0.05, postPhonemeLength=0.05)
    wav = _post(f"/synthesis?speaker={SPEAKER}", json.dumps(query).encode(), timeout=120)
    tmp = REEL_DIR / "_tmp.wav"
    tmp.write_bytes(wav)
    with wave.open(str(tmp)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        if w.getnchannels() == 2:
            a = a.reshape(-1, 2).mean(axis=1)
    tmp.unlink()
    loud = np.where(np.abs(a) > 0.02)[0]
    if len(loud):
        a = a[max(0, loud[0] - 800): loud[-1] + 3000]
    return a / (float(np.abs(a).max()) or 1.0) * 0.85


class Track:
    """音を時刻の位置に置いていく入れ物。"""

    def __init__(self):
        self.parts: list[tuple[float, np.ndarray]] = []

    def add(self, t: float, a: np.ndarray) -> None:
        self.parts.append((t, a))

    def write(self, path: Path, total: float) -> None:
        out = np.zeros(int(total * SR) + 1, dtype=np.float32)
        for t, a in self.parts:
            i = int(t * SR)
            out[i:i + len(a)] += a[: max(0, len(out) - i)]
        pcm = (np.clip(out, -1, 1) * 32767).astype(np.int16)
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())


def speak(track: Track, base: float, start: float, texts: list[str], gap: float = 0.25):
    """文を順に読み上げる。それぞれの始まる時刻と、全部が終わる時刻を返す。"""
    starts, t = [], start
    for s in texts:
        a = synth(s)
        track.add(base + t, a)
        starts.append(t)
        t += len(a) / SR + gap
    return starts, t - gap


# --- 絵 ---------------------------------------------------------------------
BG = gradient_background(W, H, BASE, BASE_DARK).convert("RGBA")
_CHAR: dict[tuple[str, int], Image.Image | None] = {}


def character(mood: str, height: int) -> Image.Image | None:
    """キャラ画像（無ければ None＝文字だけで作る）。"""
    key = (mood, height)
    if key not in _CHAR:
        c = get_character(mood)
        _CHAR[key] = c.resize((int(c.width * height / c.height), height)) if c else None
    return _CHAR[key]


def appear(t: float, start: float, dur: float = 0.4) -> float:
    """start から dur 秒かけて 0→1。最後はゆっくり止まる。"""
    p = min(max((t - start) / dur, 0.0), 1.0)
    return 1 - (1 - p) ** 3


def put(d: ImageDraw.ImageDraw, x: int, y: int, s: str, font, color, p: float, dy: int = 40) -> None:
    """下から少し上がりながら、ふわっと出る文字。"""
    if p > 0:
        d.text((x, y + dy * (1 - p)), s, font=font, fill=(*color, int(255 * p)))


def fit(s: str, size: int, bold: bool = True, width: int = W - 64 * 2) -> object:
    """横幅に収まる大きさの字（長ければ少しずつ小さくする）。"""
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    while size > 36 and probe.textlength(s, font=load_font(size, bold=bold)) > width:
        size -= 2
    return load_font(size, bold=bold)


def scene_cover(img, d, t, sc):
    no, ch, cues = sc["no"], sc["chapter"], sc["cues"]
    y = SAFE_TOP + 150
    put(d, 64, y, ccfg.CAROUSEL_SERIES_NAME, fit(ccfg.CAROUSEL_SERIES_NAME, 44), TEXT_SUB, appear(t, cues[0]))
    put(d, 64, y + 86, f"第{no}{ccfg.CAROUSEL_UNIT}", load_font(64, bold=True), ACCENT, appear(t, cues[1]))
    y += 210
    for i, ln in enumerate(ch["title_lines"]):
        put(d, 64, y, ln, fit(ln, 104), WHITE, appear(t, cues[2] + i * 0.3, 0.5))
        y += 140
    p = appear(t, cues[2] + 0.8, 0.5)
    if p > 0:
        d.rounded_rectangle((64, y + 16, 64 + int(380 * p), y + 28), radius=6, fill=(*ACCENT, 255))
    c = character(ch["mood"], 620)
    if c is not None:
        p = appear(t, 0.3, 0.6)
        img.alpha_composite(c, (W - c.width + 10, int(SAFE_BOTTOM - c.height + 60 + (1 - p) * 700)))


def scene_page(img, d, t, sc):
    head, body, cues = sc["head"], sc["body"], sc["cues"]
    y = SAFE_TOP + 130
    p = appear(t, cues["head"] - 0.1, 0.35)
    d.rounded_rectangle((64, y + 8 + int(90 * (1 - p)), 76, y + 98), radius=6, fill=(*ACCENT, 255))
    put(d, 98, y, head, fit(head, 70, width=W - 98 - 64), WHITE, appear(t, cues["head"]), dy=0)
    bf, y, k = load_font(62), y + 220, 0
    for ln in body:
        if not ln:
            y += 60
            continue
        put(d, 64, y, ln, bf, WHITE, appear(t, cues["lines"][k]))
        y += 104
        k += 1


def scene_last(img, d, t, sc):
    y, k = SAFE_TOP + 130, 0
    for head, lines in sc["blocks"]:
        put(d, 64, y, head, fit(head, 70), ACCENT, appear(t, sc["cues"][k]))
        y += 106
        for ln in lines:
            put(d, 64, y, ln, load_font(48), WHITE, appear(t, sc["cues"][k] + 0.3))
            y += 76
        y += 60
        k += 1
    c = character("working", 620)
    if c is not None:
        p = appear(t, 0.3, 0.6)
        img.alpha_composite(c, (W - c.width + 10, int(SAFE_BOTTOM - c.height + 60 + (1 - p) * 700)))


def header(d) -> None:
    """左上のアカウント名（投稿画像と同じ形のピル）。"""
    f = load_font(36, bold=True)
    b = d.textbbox((0, 0), BRAND_HANDLE, font=f)
    x, y = 64, SAFE_TOP - 120
    d.rounded_rectangle((x, y, x + b[2] - b[0] + 44, y + b[3] - b[1] + 28), radius=40, fill=(*ACCENT, 255))
    d.text((x + 22, y + 14 - b[1]), BRAND_HANDLE, font=f, fill=(*BASE, 255))


DRAW = {"cover": scene_cover, "page": scene_page, "last": scene_last}


def frame(sc: dict, t: float) -> Image.Image:
    img = BG.copy()
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    DRAW[sc["kind"]](layer, d, t, sc)
    header(d)
    img.alpha_composite(layer)
    return img


# --- 組み立て -----------------------------------------------------------------
def sentences(body: list[str]) -> list[list[str]]:
    """本文の行を、読み上げのまとまりに分ける（「。」と空行で区切る）。"""
    out, cur = [], []
    for ln in body:
        if ln:
            cur.append(ln)
        if (not ln or ln.endswith(("。", "！", "？"))) and cur:
            out.append(cur)
            cur = []
    return out + ([cur] if cur else [])


def plan(no: int, track: Track) -> list[dict]:
    """場面の並びと、文字を出す時刻（読み上げに合わせる）を決める。"""
    ch = ccfg.CAROUSEL_CHAPTERS[no]
    scenes, base = [], 0.0
    st, end = speak(track, base, 0.5,
                    [f"{ccfg.CAROUSEL_SERIES_NAME}。", f"第{no}{ccfg.CAROUSEL_UNIT}。", ch["title"]], gap=0.15)
    scenes.append({"kind": "cover", "no": no, "chapter": ch, "cues": st, "dur": end + 0.6})
    base += scenes[-1]["dur"]
    for head, body in ch["slides"]:
        groups = sentences(body)
        st, end = speak(track, base, 0.5, [head + "。"] + ["".join(g) for g in groups])
        line_cues = [s for s, g in zip(st[1:], groups) for _ in g]
        scenes.append({"kind": "page", "head": head, "body": body,
                       "cues": {"head": st[0], "lines": line_cues}, "dur": end + 0.7})
        base += scenes[-1]["dur"]
    blocks = [(h.format(part=ch["part"]), [ln.format(part=ch["part"]) for ln in lines])
              for h, lines in ccfg.CAROUSEL_LAST_SLIDE[:2]]
    st, end = speak(track, base, 0.5, ["".join([h, "、"] + lines) + "。" for h, lines in blocks], gap=0.35)
    scenes.append({"kind": "last", "blocks": blocks, "cues": st, "dur": end + 1.2})
    return scenes


def build(no: int) -> Path:
    if no not in ccfg.CAROUSEL_CHAPTERS:
        sys.exit(f"❌ 第{no}回は carousel_chapters.py にまだありません。")
    credit = voice_credit()   # VOICEVOX が開いているかも、ここで確かめる
    REEL_DIR.mkdir(parents=True, exist_ok=True)
    track = Track()
    scenes = plan(no, track)
    bounds = [0.0]
    for sc in scenes:
        bounds.append(bounds[-1] + sc["dur"])
    audio = REEL_DIR / f"ch{no:02d}_audio.wav"
    track.write(audio, bounds[-1])

    out = REEL_DIR / f"ch{no:02d}.mp4"
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(audio),
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium",
         # Instagram（Graph API）のリールの条件：AAC 128kbps・moov を先頭に
         "-c:a", "aac", "-b:a", "128k", "-shortest", "-use_editlist", "0", "-movflags", "+faststart",
         str(out)],
        stdin=subprocess.PIPE,
    )
    for fi in range(int(bounds[-1] * FPS)):
        t_all = fi / FPS
        si = max(i for i in range(len(scenes)) if bounds[i] <= t_all)
        sc, t = scenes[si], t_all - bounds[si]
        img = frame(sc, t)
        # 場面の切り替え：背景の色に溶けて、次の場面が出てくる
        fade = min(t / FADE if si > 0 else 1.0, (sc["dur"] - t) / FADE if si < len(scenes) - 1 else 1.0, 1.0)
        if fade < 1.0:
            img = Image.blend(BG, img, max(fade, 0.0))
        ff.stdin.write(img.convert("RGB").tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        sys.exit("❌ ffmpeg が失敗しました。`brew install ffmpeg` で入っているか確かめてください。")
    audio.unlink()

    cover = REEL_DIR / f"ch{no:02d}_cover.jpg"
    frame(scenes[0], 30.0).convert("RGB").save(cover, "JPEG", quality=92)   # 表紙が出そろったところ
    print(f"🎬 {out}（{bounds[-1]:.1f}秒・場面{len(scenes)}）")
    print(f"🖼  {cover}")
    print(f"🔊 reels.py の VOICE_CREDIT に書く文： {credit}")
    print("   ※ 一度、最後まで見て聞いてから、公開リポジトリに置いてください。")
    return out


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--voices":
        for vid, name, style in voices():
            print(f"{vid:>4}  {name}（{style}）")
        return
    if len(sys.argv) < 2 or not sys.argv[1].isdigit():
        sys.exit(__doc__)
    build(int(sys.argv[1]))


if __name__ == "__main__":
    main()
