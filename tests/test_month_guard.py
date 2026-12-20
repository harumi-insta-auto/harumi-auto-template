#!/usr/bin/env python3
"""月・週の取り違えガード（_month_violation）と、出来事に添える言い方のテスト。

    python tests/test_month_guard.py

API は使いません。episodes.py を書き換えていても、いなくても動きます
（テストの中で一覧を差し替えます）。
"""
from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import episodes  # noqa: E402
from content_generator import _facts_context, _month_violation  # noqa: E402
from episodes import relative_year_label  # noqa: E402

# 金曜（2026-12-04）の朝の投稿が出なかった、という出来事を例にします。
SAMPLE = [
    {"when": "2026-06-19", "what": "本番稼働を始めた。", "keys": ["稼働"]},
    {"when": "2026-12-04", "what": "朝の投稿が、公開の最後の一歩で断られて出なかった。",
     "keys": ["最後の一歩"], "month_keys": ["出なかった"]},
]

# 弾く（日付はその投稿が出る日）
MUST_FLAG = [
    ((2026, 12, 9), "先月の金曜、\n朝の投稿が\n出なかったことがありました。"),
    ((2026, 12, 11), "先月、\n朝の投稿が\n出なかったことがありました。\n\nInstagram 側から\n"
                     "最後の一歩で断られて、\nそこで止まっていたんです。"),
    ((2027, 2, 8), "先月、朝の投稿が出なかったことがありました。"),
    ((2026, 12, 25), "先週、朝の投稿が出なかったことがありました。"),
    ((2027, 1, 8), "今月、朝の投稿が出なかったことがありました。"),
]

# 通す
MUST_PASS = [
    ((2026, 12, 11), "先週の金曜、朝の投稿が出なかったことがありました。"),
    ((2026, 12, 20), "今月、朝の投稿が出なかったことがありました。"),
    ((2027, 1, 8), "先月、朝の投稿が出なかったことがありました。"),
    ((2026, 12, 11), "先月は寒い日が多かったですね。"),                 # 出来事の話ではない
    ((2026, 12, 11), "AIが「先月こんな不具合がありました」と書いたことがあります。"),  # 引用
]

# 出来事に添える言い方
LABELS = [
    ("2026-12-04", (2026, 12, 5), "昨日"),
    ("2026-12-04", (2026, 12, 11), "先週の金曜"),
    ("2026-12-04", (2026, 12, 15), "今月4日"),
    ("2026-12-04", (2027, 1, 8), "先月（12月）"),
    ("2026-12-04", (2027, 2, 8), "去年の12月"),
    ("2026-11-25", (2026, 12, 12), "先月（11月）"),
    ("2026-06-19", (2026, 12, 12), "今年の6月"),
]


def check(text: str, ymd: tuple) -> str | None:
    return _month_violation({"headline": "", "caption": text}, datetime(*ymd, 8))


def main() -> int:
    bad = 0
    original = episodes.REAL_EPISODES
    episodes.REAL_EPISODES = SAMPLE
    try:
        for ymd, t in MUST_FLAG:
            if check(t, ymd) is None:
                print(f"❌ 弾けていない：{t!r}")
                bad += 1
        for ymd, t in MUST_PASS:
            hit = check(t, ymd)
            if hit is not None:
                print(f"❌ 誤って弾いた（{hit}）：{t!r}")
                bad += 1
        for when, ymd, want in LABELS:
            got = relative_year_label(when, date(*ymd))
            if got != want:
                print(f"❌ {when} を {ymd} から見て：{got}（正しくは {want}）")
                bad += 1

        # プロンプトに「先週の金曜」が入っている
        if "2026-12-04（先週の金曜）" not in _facts_context(datetime(2026, 12, 12, 8)):
            print("❌ プロンプトに「2026-12-04（先週の金曜）」が無い")
            bad += 1

        # 一覧が雛形のまま：止まらず、何も弾かない（見分ける出来事が無い）
        episodes.REAL_EPISODES = [{"when": "YYYY-MM-DD", "what": "（例）", "keys": ["出なかった"]}]
        if check("先月、朝の投稿が出なかったことがありました。", (2026, 12, 11)) is not None:
            print("❌ 一覧が空のときに弾いた")
            bad += 1
    finally:
        episodes.REAL_EPISODES = original

    total = len(MUST_FLAG) + len(MUST_PASS) + len(LABELS) + 2
    print(f"{'✅' if bad == 0 else '❌'} 月・週の取り違えガード：{total - bad}/{total}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
