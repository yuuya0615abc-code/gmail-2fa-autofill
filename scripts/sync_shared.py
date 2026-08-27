# -*- coding: utf-8 -*-
"""
sync_shared.py — shared/ のJSONを各プラットフォームのリソース置き場へ複製する。

shared/rules.default.json と shared/testcases.json が唯一の正。
iOS(Swift Package) や Android(assets) はビルド時にファイルをバンドルへ含める必要があり、
パッケージの外にあるファイルは参照できないため、複製を置く。

    python scripts/sync_shared.py           … 複製する
    python scripts/sync_shared.py --check   … 複製が最新かだけ確認する(差分があれば終了コード1)

CI では --check を回し、「コピー側だけを直してしまった」事故を検出する。
"""

import argparse
import filecmp
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHARED = os.path.join(ROOT, "shared")

# (コピー元, コピー先) — コピー先は自動生成物であり、直接編集してはいけない
TARGETS = [
    (
        os.path.join(SHARED, "rules.default.json"),
        os.path.join(ROOT, "ios_app", "Core", "Sources", "TwoFACore", "Resources", "rules.default.json"),
    ),
    (
        os.path.join(SHARED, "testcases.json"),
        os.path.join(ROOT, "ios_app", "Core", "Tests", "TwoFACoreTests", "Resources", "testcases.json"),
    ),
]


def sync(check_only: bool) -> int:
    stale = []
    for src, dst in TARGETS:
        if not os.path.exists(src):
            print(f"エラー: コピー元がありません: {src}", file=sys.stderr)
            return 2

        up_to_date = os.path.exists(dst) and filecmp.cmp(src, dst, shallow=False)
        rel_dst = os.path.relpath(dst, ROOT)

        if up_to_date:
            print(f"  最新: {rel_dst}")
            continue

        if check_only:
            stale.append(rel_dst)
            continue

        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        print(f"  更新: {rel_dst}")

    if stale:
        print(
            "\nエラー: 以下が shared/ と食い違っています:\n  "
            + "\n  ".join(stale)
            + "\n\nshared/ 側を直したうえで `python scripts/sync_shared.py` を実行し、"
              "生成された差分もコミットしてください。",
            file=sys.stderr,
        )
        return 1

    return 0


def main():
    parser = argparse.ArgumentParser(description="shared/ のJSONを各プラットフォームへ複製する")
    parser.add_argument("--check", action="store_true", help="複製せず、最新かどうかだけ確認する")
    args = parser.parse_args()
    sys.exit(sync(args.check))


if __name__ == "__main__":
    main()
