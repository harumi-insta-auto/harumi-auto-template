"""media_publish のやり直し（9007 のときだけ）を確かめる。API は呼ばない。

実行: python3 tests/test_publish_retry.py
"""
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import instagram_poster as ip  # noqa: E402


class FakeRes:
    def __init__(self, status, body):
        self.status_code = status
        self.ok = status < 400
        self._body = body
        self.text = str(body)

    def json(self):
        return self._body

    def raise_for_status(self):
        if not self.ok:
            raise ip.requests.HTTPError(f"{self.status_code}")


NOT_READY = FakeRes(400, {"error": {"message": "Media ID is not available",
                                    "code": 9007, "error_subcode": 2207027}})
OTHER = FakeRes(400, {"error": {"message": "Invalid token", "code": 190}})
OK = FakeRes(200, {"id": "999"})


def run(responses):
    with mock.patch.object(ip.requests, "post", side_effect=responses) as p, \
         mock.patch.object(ip.time, "sleep") as sl:
        try:
            result = ip.publish_media("u", "t", "c", retry_wait=0)
        except ip.requests.HTTPError as e:
            result = e
        return result, p.call_count, sl.call_count


def main():
    fails = 0

    def check(name, cond):
        nonlocal fails
        print(("OK  " if cond else "NG  ") + name)
        fails += 0 if cond else 1

    r, calls, _ = run([OK])
    check("1回目で成功 → そのまま", r == "999" and calls == 1)

    r, calls, sleeps = run([NOT_READY, OK])
    check("9007 のあと成功 → 2回で成功", r == "999" and calls == 2 and sleeps == 1)

    r, calls, _ = run([NOT_READY, NOT_READY, NOT_READY, OK])
    check("9007 が3回続いても4回目で成功", r == "999" and calls == 4)

    r, calls, _ = run([NOT_READY] * 4)
    check("9007 が4回続いたら失敗（やり直しは3回まで）",
          isinstance(r, ip.requests.HTTPError) and calls == 4)

    r, calls, sleeps = run([OTHER])
    check("ほかのエラーはやり直さずに失敗",
          isinstance(r, ip.requests.HTTPError) and calls == 1 and sleeps == 0)

    print("全部OK" if fails == 0 else f"{fails}件NG")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
