# -*- coding: utf-8 -*-
"""
sync_shared.py — shared/ の成果物を各プラットフォームの置き場へ配る。

shared/ が唯一の正。iOS(Swift Package)やブラウザ拡張はバンドルの外にある
ファイルを参照できないため、複製を置く必要がある。

    python scripts/sync_shared.py           … 配る
    python scripts/sync_shared.py --check   … 最新かだけ確認する(差分があれば終了コード1)

CI では --check を回し、「コピー側だけを直してしまった」事故を検出する。

配り方は2種類:
  copy    … そのままコピーする
  js_const… JSONをJSファイルに包む。コンテンツスクリプトは fetch も require も
            使えない(拡張機能内のファイル取得には web_accessible_resources が要る)
            ため、グローバル変数に代入するだけのJSにしておく。
"""

import argparse
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHARED = os.path.join(ROOT, "shared")

CHROME_EXT = os.path.join(ROOT, "chrome_extension")
SAFARI_EXT = os.path.join(ROOT, "ios_app", "SafariExtension", "Resources")

GENERATED_HEADER = (
    "// このファイルは scripts/sync_shared.py が生成する。直接編集しないこと。\n"
    "// 元: shared/{source}\n"
)


def _copy_targets():
    """(種別, コピー元, コピー先) の一覧。コピー先はすべて自動生成物。"""
    return [
        # iOS: Swift Package のリソース
        ("copy",
         os.path.join(SHARED, "rules.default.json"),
         os.path.join(ROOT, "ios_app", "Core", "Sources", "TwoFACore", "Resources", "rules.default.json")),
        ("copy",
         os.path.join(SHARED, "testcases.json"),
         os.path.join(ROOT, "ios_app", "Core", "Tests", "TwoFACoreTests", "Resources", "testcases.json")),

        # ブラウザ拡張: 認証コード欄ディテクタ本体
        ("copy",
         os.path.join(SHARED, "js", "field_detector.js"),
         os.path.join(CHROME_EXT, "field_detector.js")),
        ("copy",
         os.path.join(SHARED, "js", "field_detector.js"),
         os.path.join(SAFARI_EXT, "field_detector.js")),

        # ブラウザ拡張: ディテクタの辞書 (JSに包む)
        ("js_const",
         os.path.join(SHARED, "field-rules.default.json"),
         os.path.join(CHROME_EXT, "field_rules.js")),
        ("js_const",
         os.path.join(SHARED, "field-rules.default.json"),
         os.path.join(SAFARI_EXT, "field_rules.js")),
    ]


def _render(kind: str, src: str) -> bytes:
    """コピー先に書き込むべき内容を作る"""
    if kind == "copy":
        with io.open(src, "rb") as f:
            return f.read()

    if kind == "js_const":
        with io.open(src, encoding="utf-8") as f:
            data = json.load(f)
        header = GENERATED_HEADER.format(source=os.path.basename(src))
        body = json.dumps(data, ensure_ascii=False, indent=2)
        text = header + "self.FIELD_RULES = " + body + ";\n"
        return text.encode("utf-8")

    raise ValueError(f"不明な種別: {kind}")


def sync(check_only: bool) -> int:
    stale = []

    for kind, src, dst in _copy_targets():
        if not os.path.exists(src):
            print(f"エラー: コピー元がありません: {src}", file=sys.stderr)
            return 2

        expected = _render(kind, src)
        rel_dst = os.path.relpath(dst, ROOT)

        current = None
        if os.path.exists(dst):
            with io.open(dst, "rb") as f:
                current = f.read()

        if current == expected:
            print(f"  最新: {rel_dst}")
            continue

        if check_only:
            stale.append(rel_dst)
            continue

        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with io.open(dst, "wb") as f:
            f.write(expected)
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
    parser = argparse.ArgumentParser(description="shared/ の成果物を各プラットフォームへ配る")
    parser.add_argument("--check", action="store_true", help="配らず、最新かどうかだけ確認する")
    args = parser.parse_args()
    sys.exit(sync(args.check))


if __name__ == "__main__":
    main()
