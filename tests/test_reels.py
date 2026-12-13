#!/usr/bin/env python3
"""リールのテスト（API もネットも使わない）。

    python3 tests/test_reels.py

確かめること：
  1. REEL_START が "YYYY-MM-DD" のまま（未設定）なら、リールは一度も出ない
  2. 出す順番は日付だけで決まる（見本の設定で、曜日と回の番号を確かめる）
  3. 昼の枠（"B"）以外・reels.py の設定が足りない日・中身の無い回・記事の URL が無い回の日は、
     ふつうの投稿に戻る
  4. 動画の URL はコミットで固定・英数字だけ
  5. キャプションに声のクレジットが入る（"なし" なら入らない）・1行20字以内
  6. あなたの設定で、リールとカルーセルが同じ日に重ならない
     → reels.py を書き換えたら、このテストを実行してください。
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import carousel_chapters as ccfg  # noqa: E402
import content_generator as cg  # noqa: E402
import reels as cfg  # noqa: E402
from content_generator import _display_width, pick_carousel, pick_reel, reel_caption  # noqa: E402

SAMPLE = {
    "part": 1,
    "title": "見本の回",
    "title_lines": ["見本の", "回"],
    "mood": "happy",
    "slides": [("見出し", ["本文の1行目"])] * 3,
}
READY = {
    "REEL_REPO": "example-user/example-reels",
    "REEL_COMMIT": "0123456789abcdef0123456789abcdef01234567",
    "VOICE_CREDIT": "VOICEVOX:見本の声",
}


def d(y, m, day, hour=12):
    return datetime(y, m, day, hour, 30 if hour == 12 else 0)


class Settings:
    """テストの間だけ reels.py の設定を差し替えて、終わったら元に戻す。"""

    def __init__(self, **kw):
        self.kw, self.saved = kw, {}

    def __enter__(self):
        for k, v in self.kw.items():
            self.saved[k] = getattr(cfg, k)
            setattr(cfg, k, v)

    def __exit__(self, *exc):
        for k, v in self.saved.items():
            setattr(cfg, k, v)


class Chapters:
    """テストの間だけ、見本の回と記事の URL を入れる。"""

    def __init__(self, chapters, urls):
        self.chapters, self.urls = chapters, urls

    def __enter__(self):
        self.saved = (cg.CAROUSEL_CHAPTERS, cg.PART_URLS)
        cg.CAROUSEL_CHAPTERS, cg.PART_URLS = self.chapters, self.urls

    def __exit__(self, *exc):
        cg.CAROUSEL_CHAPTERS, cg.PART_URLS = self.saved


def check_off_by_default():
    with Settings(REEL_START="YYYY-MM-DD", **READY), Chapters({1: SAMPLE}, {1: "https://example.com/p1"}):
        for offset in range(30):
            assert pick_reel(d(2030, 1, 1) + timedelta(days=offset), "B") is None


def check_order():
    # 2030-01-02 は水曜（見本）。水・土に出す・全3回
    with Settings(REEL_START="2030-01-02", REEL_WEEKDAYS={2, 5}, REEL_TOTAL=3):
        no = cfg.reel_chapter_no
        assert no(d(2030, 1, 2)) == 1    # 水
        assert no(d(2030, 1, 5)) == 2    # 土
        assert no(d(2030, 1, 9)) == 3    # 水
        assert no(d(2030, 1, 12)) == 1   # 土＝第1回に戻る
        assert no(d(2030, 1, 3)) is None        # 木
        assert no(d(2029, 12, 29)) is None      # 開始より前（土）


def check_fallback():
    base = dict(REEL_START="2030-01-02", REEL_WEEKDAYS={2, 5}, REEL_TOTAL=3)
    with Settings(**base, **READY), Chapters({1: SAMPLE}, {}):
        assert pick_reel(d(2030, 1, 2), "B") is None            # 記事の URL が無い
        cg.PART_URLS[1] = "https://example.com/p1"
        assert pick_reel(d(2030, 1, 2), "B")[0] == 1
        assert pick_reel(d(2030, 1, 2, 8), "A") is None         # 昼の枠ではない
        assert pick_reel(d(2030, 1, 5), "B") is None            # 第2回の中身が無い
    # 設定が足りない日は、ふつうの投稿に戻る
    for k, empty in (("REEL_REPO", "あなたのユーザー名/あなたのリポジトリ名"),
                     ("REEL_COMMIT", ""), ("VOICE_CREDIT", "")):
        kw = {**READY, k: empty}
        with Settings(**base, **kw), Chapters({1: SAMPLE}, {1: "https://example.com/p1"}):
            assert cfg.reel_ready() is not None, k
            assert pick_reel(d(2030, 1, 2), "B") is None, k


def check_urls_and_caption():
    with Settings(**READY):
        for n in (1, 2, 10, 21):
            v, c = cfg.reel_urls(n)
            assert v.isascii() and c.isascii()
            assert cfg.REEL_COMMIT in v and v.endswith(f"/ch{n:02d}.mp4") and c.endswith(f"/ch{n:02d}_cover.jpg")
        with Chapters({1: SAMPLE}, {1: "https://example.com/p1"}):
            cap = reel_caption(1, SAMPLE)
            assert cap.endswith("読み上げの声：\nVOICEVOX:見本の声")
            for line in cap.splitlines():
                assert line.startswith("https://") or _display_width(line) <= 20, line
            with Settings(VOICE_CREDIT="なし"):
                assert cfg.reel_ready() is None
                assert "読み上げの声" not in reel_caption(1, SAMPLE)


def check_your_settings():
    """あなたの設定：リールの日とカルーセルの日が重ならないか（両方を出すときだけ見る）。"""
    if cfg.reel_start() is None or cg._carousel_start() is None:
        return
    start = max(cfg.reel_start(), cg._carousel_start())
    for offset in range(60):
        day = datetime.combine(start + timedelta(days=offset), datetime.min.time())
        if cfg.reel_chapter_no(day) and cg.carousel_chapter_no(day):
            raise AssertionError(f"{day:%Y-%m-%d} にリールとカルーセルが重なります。"
                                 "REEL_WEEKDAYS と CAROUSEL_WEEKDAYS を別の曜日にしてください")
    assert ccfg  # carousel_chapters.py が読めること


def main():
    check_off_by_default()
    check_order()
    check_fallback()
    check_urls_and_caption()
    check_your_settings()
    ready = cfg.reel_ready()
    print(f"✅ test_reels OK（あなたの設定：{'出せる状態' if ready is None else ready}）")


if __name__ == "__main__":
    main()
