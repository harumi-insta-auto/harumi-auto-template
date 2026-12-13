#!/usr/bin/env python3
"""リールを作る道具（tools/reel_maker.py）のテスト。VOICEVOX も ffmpeg も使わない。

    python3 tests/test_reel_maker.py

確かめること：読み上げのまとまりの分け方・読み上げ用の整え方・場面の絵が描けること（見本の回で）。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import reel_maker as rm  # noqa: E402


def main():
    # 「。」と空行で区切る
    assert rm.sentences(["一文目の", "続き。", "二文目", "", "三文目"]) == [["一文目の", "続き。"], ["二文目"], ["三文目"]]
    # かっこを外し、日本語のあいだの空白を詰める・READINGS で読みを変える
    assert rm.speech_text("「自動」で Code の 画面") == "自動でCodeの画面"
    saved = rm.READINGS
    try:
        rm.READINGS = [("note", "ノート")]
        assert rm.speech_text("noteで読めます") == "ノートで読めます"
    finally:
        rm.READINGS = saved
    # 場面の絵（見本）が、1080×1920 で描ける
    sample = {"part": 1, "title": "見本の回", "title_lines": ["見本の", "回"], "mood": "happy",
              "slides": [("見出し", ["本文の1行目。", "", "本文の2行目。"])]}
    scenes = [
        {"kind": "cover", "no": 1, "chapter": sample, "cues": [0, 0.5, 1.0], "dur": 3},
        {"kind": "page", "head": "見出し", "body": sample["slides"][0][1],
         "cues": {"head": 0, "lines": [0.5, 1.0]}, "dur": 3},
        {"kind": "last", "blocks": [("続きは記事で", ["プロフィールのリンクから"])], "cues": [0], "dur": 3},
    ]
    for sc in scenes:
        for t in (0.0, 0.5, 2.0, 30.0):
            assert rm.frame(sc, t).size == (rm.W, rm.H)
    print("✅ test_reel_maker OK")


if __name__ == "__main__":
    main()
