#!/usr/bin/env python3
"""リール（縦長の動画）を、決まった曜日の昼の枠に出すための設定。

★このファイルは何のためにあるか
  carousel_chapters.py の回ごとに作った動画（リール）を、決まった曜日の昼の枠
  （TIME_SLOTS の "B"）で、ふつうの投稿の代わりに出すためのものです。
  動画は投稿のたびに作りません。**手元で作って確かめた動画**を、公開リポジトリに
  1回だけ置いておき、その URL を Instagram に渡します。

★使わない人は、何も書き換えなくてかまいません。
  REEL_START が "YYYY-MM-DD" のままなら、リールは一度も出ず、
  毎回ふつうの投稿になります。

★動き方
  - REEL_START の日から、REEL_WEEKDAYS の曜日の昼の枠で、
    第1回 → 第2回 → … → 最後まで行ったら第1回に戻る、を繰り返します。
  - 何回目かは日付だけで決まります（どこまで出したかを覚えておく仕組みは要りません）。
  - キャプションはカルーセルと同じ文面です（carousel_chapters.py の題と記事の URL を使います）。
    そのため、CAROUSEL_CHAPTERS に**まだ書いていない回の日**と、PART_URLS に**記事の URL が
    無い回の日**は、ふつうの投稿に戻ります（投稿は止まりません）。
  - カルーセルの曜日（CAROUSEL_WEEKDAYS）とは、違う曜日にしてください
    （同じ日に同じ回がカルーセルとリールで2回出てしまいます）。

★動画の置き方
  1. 公開リポジトリを1つ作ります（例：あなたのユーザー名/あなたのリポジトリ名）。
     Instagram は動画を URL から取りに来るので、**公開**でないと読めません。
  2. 第1回なら ch01.mp4 と ch01_cover.jpg（カバー画像）、第2回なら ch02.mp4 … と置いて push します。
     動画は縦長（1080×1920）・mp4。カバー画像を置かないと、最初のコマがサムネイルになります。
  3. push したコミットの番号（40桁）を REEL_COMMIT に書きます。
     URL はこのコミットに固定されます（あとで動画を差し替えても、出す動画は変わりません。
     差し替えたら、新しいコミットの番号に書き換えます）。
  4. 出す前に、Actions の「Reel probe（公開しない試験）」で1本試してください。
     Instagram が動画を受け取れるか（FINISHED になるか）だけ確かめ、アカウントには何も出ません。

★声のクレジット
  VOICEVOX などの読み上げを使うときは、使ったことが分かる表記が要ります
  （VOICEVOX なら「VOICEVOX:キャラクター名」の形）。条件はキャラクターごとの規約が優先です。
  **使った声の規約を、あなた自身で読んでください。**
  VOICE_CREDIT が空のあいだは、リールは出ません（書き忘れたまま出さないため）。
  読み上げを使っていない動画なら "なし" と書きます（キャプションに何も足しません）。
"""
from __future__ import annotations

from datetime import date as Date, datetime, timedelta

# ---------------------------------------------------------------------------
# ★ここが書き換える場所です。
# ---------------------------------------------------------------------------

# 第1回を出す日。"YYYY-MM-DD" のままなら、リールは出ません。
# REEL_WEEKDAYS のどれかの曜日にしてください。
REEL_START = "YYYY-MM-DD"

# 出す曜日（月=0, 火=1, 水=2, 木=3, 金=4, 土=5, 日=6）。例：水・土なら {2, 5}
REEL_WEEKDAYS = {2, 5}

# 出す枠。TIME_SLOTS の "B"（昼）。朝の枠 "A" はカルーセルが使います。
REEL_SLOT = "B"

# 全部で何本あるか。最後まで行ったら第1回に戻ります。
REEL_TOTAL = 10

# 動画を置いた公開リポジトリと、そのコミットの番号（40桁）。
REEL_REPO = "あなたのユーザー名/あなたのリポジトリ名"
REEL_COMMIT = ""

# 読み上げの声のクレジット。例："VOICEVOX:ずんだもん"／読み上げなしなら "なし"
VOICE_CREDIT = ""

# ---------------------------------------------------------------------------


def reel_start() -> Date | None:
    """第1回を出す日。"YYYY-MM-DD" のまま（未設定）なら None。"""
    try:
        return datetime.strptime(REEL_START, "%Y-%m-%d").date()
    except ValueError:
        return None


def reel_ready() -> str | None:
    """リールを出せる状態なら None。足りないものがあれば、その説明。"""
    if "/" not in REEL_REPO or REEL_REPO.startswith("あなたの"):
        return "REEL_REPO（動画を置いた公開リポジトリ）が書かれていません"
    if len(REEL_COMMIT) != 40:
        return "REEL_COMMIT（動画を push したコミットの番号・40桁）が書かれていません"
    if not VOICE_CREDIT.strip():
        return 'VOICE_CREDIT（声のクレジット）が空です。読み上げを使っていないなら "なし" と書きます'
    return None


def reel_urls(no: int) -> tuple[str, str]:
    """(動画の URL, カバー画像の URL)"""
    base = f"https://raw.githubusercontent.com/{REEL_REPO}/{REEL_COMMIT}"
    return f"{base}/ch{no:02d}.mp4", f"{base}/ch{no:02d}_cover.jpg"


def reel_chapter_no(day: datetime) -> int | None:
    """その日に回ってくる回の番号。リールの日でなければ None。"""
    start = reel_start()
    d = day.date()
    if start is None or d < start or d.weekday() not in REEL_WEEKDAYS:
        return None
    n = sum(1 for i in range((d - start).days)
            if (start + timedelta(days=i)).weekday() in REEL_WEEKDAYS)
    return n % max(REEL_TOTAL, 1) + 1


def credit_block() -> str:
    """キャプションの最後に足す声のクレジット（"なし" なら空）。"""
    credit = VOICE_CREDIT.strip()
    if not credit or credit == "なし":
        return ""
    return f"読み上げの声：\n{credit}"
