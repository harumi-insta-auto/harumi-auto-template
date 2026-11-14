#!/usr/bin/env python3
"""カルーセルのテスト（API を使わない）。

    python3 tests/test_carousel.py

確かめること：
  1. CAROUSEL_START が "YYYY-MM-DD" のまま（未設定）なら、カルーセルは一度も出ない
  2. 出す順番は日付だけで決まる（見本の設定で、曜日と回の番号を確かめる）
  3. 朝の枠（"A"）以外・中身の無い回・記事の URL が無い回の日は、ふつうの投稿に戻る
  4. carousel_chapters.py に書いた回が、スライドの幅・枚数・キャプションの幅に収まる
     → 回を足したら、このテストを実行してください。
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image, ImageDraw  # noqa: E402

import carousel_chapters as cfg  # noqa: E402
from content_generator import (  # noqa: E402
    CANVAS_W, CAROUSEL_BODY_SIZE, _display_width, carousel_caption, carousel_chapter_no, load_font, pick_carousel,
)

BODY_WIDTH = CANVAS_W - 64 * 2

SAMPLE = {
    "part": 1,
    "title": "見本の回",
    "title_lines": ["見本の", "回"],
    "mood": "happy",
    "slides": [("見出し", ["本文の1行目", "", "本文の2行目"])] * 3,
}


def d(y, m, day):
    return datetime(y, m, day, 8, 0)


class Settings:
    """テストの間だけ設定を差し替えて、終わったら元に戻す。"""

    def __init__(self, **kw):
        self.kw, self.saved = kw, {}

    def __enter__(self):
        for k, v in self.kw.items():
            self.saved[k] = getattr(cfg, k)
            setattr(cfg, k, v)

    def __exit__(self, *exc):
        for k, v in self.saved.items():
            setattr(cfg, k, v)


def check_off_by_default():
    with Settings(CAROUSEL_START="YYYY-MM-DD"):
        for offset in range(30):
            assert carousel_chapter_no(d(2030, 1, 1) + timedelta(days=offset)) is None


def check_order():
    # 2030-01-01 は火曜（見本）。火・木・日に出す・全3回
    with Settings(CAROUSEL_START="2030-01-01", CAROUSEL_WEEKDAYS={1, 3, 6}, CAROUSEL_TOTAL=3):
        assert carousel_chapter_no(d(2030, 1, 1)) == 1   # 火
        assert carousel_chapter_no(d(2030, 1, 3)) == 2   # 木
        assert carousel_chapter_no(d(2030, 1, 6)) == 3   # 日
        assert carousel_chapter_no(d(2030, 1, 8)) == 1   # 火＝第1回に戻る
        assert carousel_chapter_no(d(2030, 1, 2)) is None       # 水
        assert carousel_chapter_no(d(2029, 12, 30)) is None     # 開始より前


def check_fallback():
    with Settings(CAROUSEL_START="2030-01-01", CAROUSEL_WEEKDAYS={1, 3, 6}, CAROUSEL_TOTAL=3,
                  CAROUSEL_CHAPTERS={1: SAMPLE}, PART_URLS={}):
        import content_generator as cg
        cg.CAROUSEL_CHAPTERS, cg.PART_URLS = cfg.CAROUSEL_CHAPTERS, cfg.PART_URLS
        try:
            assert pick_carousel(d(2030, 1, 1), "A") is None          # 記事の URL が無い
            cfg.PART_URLS[1] = "https://example.com/part1"
            assert pick_carousel(d(2030, 1, 1), "A")[0] == 1
            assert pick_carousel(d(2030, 1, 1), "B") is None          # 朝の枠ではない
            assert pick_carousel(d(2030, 1, 3), "A") is None          # 第2回の中身が無い
        finally:
            import importlib
            importlib.reload(cfg)
            cg.CAROUSEL_CHAPTERS, cg.PART_URLS = cfg.CAROUSEL_CHAPTERS, cfg.PART_URLS


def check_widths(chapters: dict):
    draw = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    head_font, body_font = load_font(70, bold=True), load_font(CAROUSEL_BODY_SIZE)
    import content_generator as cg
    for no, ch in chapters.items():
        assert 3 <= len(ch["slides"]) <= 8, f"第{no}回：本文のスライドは3〜8枚（表紙と案内を足して10枚まで）"
        for head, body in ch["slides"]:
            assert draw.textlength(head, font=head_font) <= BODY_WIDTH - 34, f"第{no}回 見出しが長い：{head}"
            for ln in body:
                assert draw.textlength(ln, font=body_font) <= BODY_WIDTH, f"第{no}回 本文の行が長い：{ln}"
        added = ch["part"] not in cg.PART_URLS
        if added:  # 公開前の部は仮の URL でキャプションの幅だけ確かめる
            cg.PART_URLS[ch["part"]] = "https://example.com/unpublished"
        try:
            cap = carousel_caption(no, ch)
        finally:
            if added:
                del cg.PART_URLS[ch["part"]]
        for line in cap.splitlines():
            assert line.startswith("https://") or _display_width(line) <= 20, f"第{no}回 キャプションの行が長い：{line}"


def main():
    check_off_by_default()
    check_order()
    check_fallback()
    check_widths({1: SAMPLE})
    check_widths(cfg.CAROUSEL_CHAPTERS)   # あなたが書いた回
    print(f"✅ test_carousel OK（書いてある回：{len(cfg.CAROUSEL_CHAPTERS)}）")


if __name__ == "__main__":
    main()
