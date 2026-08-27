# -*- coding: utf-8 -*-
"""
共通テストコーパス(../testcases.json)を Python実装で回すテスト。

    python -m unittest discover -s shared/python
    または
    python shared/python/test_code_extractor.py

Kotlin/Swift/JS の移植版も同じ testcases.json を読み、同じ結果になること。
"""

import io
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from code_extractor import CodeExtractor, Rule  # noqa: E402

_SHARED_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir)
_CASES_PATH = os.path.join(_SHARED_DIR, "testcases.json")


def _load_cases():
    with io.open(_CASES_PATH, encoding="utf-8") as f:
        return json.load(f)


class GenericExtractionTest(unittest.TestCase):
    """サイト固有ルールなしで、どれだけ汎用に当たるか"""

    @classmethod
    def setUpClass(cls):
        cls.extractor = CodeExtractor.load()
        cls.cases = _load_cases()

    def test_positive(self):
        for case in self.cases["generic"]["positive"]:
            with self.subTest(case=case["id"]):
                result = self.extractor.extract(case["body"], subject=case["subject"])
                self.assertIsNotNone(result, f"{case['id']}: 検出できなかった")
                self.assertEqual(case["expected"], result.code, case["id"])
                self.assertEqual("generic", result.source, case["id"])

    def test_negative(self):
        """コードではないもの(注文番号・金額・日付・電話番号等)を拾わない"""
        for case in self.cases["generic"]["negative"]:
            with self.subTest(case=case["id"]):
                result = self.extractor.extract(case["body"], subject=case["subject"])
                self.assertIsNone(
                    result,
                    f"{case['id']}: 誤検出 -> {result.code if result else ''}",
                )


class UserRuleTest(unittest.TestCase):
    """config.json のユーザー定義ルールが汎用検出より優先されること"""

    @classmethod
    def setUpClass(cls):
        cls.cases = _load_cases()

    def test_rules(self):
        for case in self.cases["rules"]:
            with self.subTest(case=case["id"]):
                extractor = CodeExtractor.load([Rule.from_dict(case["rule"])])
                result = extractor.extract(
                    case["body"], subject=case["subject"], sender=case["sender"]
                )
                self.assertIsNotNone(result, case["id"])
                self.assertEqual(case["expected"], result.code, case["id"])
                self.assertEqual(case["expectedSource"], result.source, case["id"])


class NormalizeTest(unittest.TestCase):

    def test_strip_html_and_fullwidth(self):
        from code_extractor import normalize
        self.assertEqual(
            "認証コード 123456",
            normalize("<p>認証コード</p>\n<b>１２３４５６</b>"),
        )

    def test_script_is_removed(self):
        from code_extractor import normalize
        self.assertNotIn("999999", normalize("<script>var x='999999';</script><p>認証コード 111222</p>"))

    def test_entities_are_unescaped_without_tags(self):
        """タグが無くても実体参照は戻す (Gmail APIの snippet 対策)。
        Swift版 testNormalizeUnescapesEntities と同じ期待値にすること。"""
        from code_extractor import normalize
        self.assertEqual("A&B", normalize("A&amp;B"))
        self.assertEqual("認証コード 123456", normalize("認証コード&nbsp;123456"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
