# -*- coding: utf-8 -*-
"""
code_extractor.py — 2段階認証コード抽出エンジン(参照実装)

PC版(Python) / Androidアプリ(Kotlin) / iOSアプリ(Swift) / ブラウザ拡張(JS) の
4実装で同じ結果になることを目標とした共通エンジン。アルゴリズムはこのファイルが
正であり、辞書とテストは言語非依存のJSON(../rules.default.json / ../testcases.json)
に置く。移植時の注意は ../README.md を参照。

抽出は2段構え:
  1. ユーザー定義ルール (config.json の rules) … 送信元/件名が一致したら専用の正規表現
  2. 汎用検出                                  … キーワード近傍のコード候補をスコアリング

「サイト固有の設定を書かなくてもだいたい当たる」ことを狙いつつ、
誤検出(注文番号・金額・日付・電話番号などをコードと誤認する)を
除外スパン方式で潰している。
"""

from __future__ import annotations

import html
import json
import os
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Sequence, Tuple

_DEFAULT_RULES_PATH = os.path.join(os.path.dirname(__file__), os.pardir, "rules.default.json")

_TAG_RE = re.compile(r"<[a-zA-Z/!][^>]*>")
_SCRIPT_STYLE_RE = re.compile(r"(?is)<(script|style)\b.*?</\1>")
_LOOKS_LIKE_HTML_RE = re.compile(r"<[a-zA-Z/!][^>]*>")
_WS_RE = re.compile(r"\s+")


# --------------------------------------------------------------------------
# データ構造
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Rule:
    """ユーザー定義のサイト別ルール (rules.schema.json と対応)"""
    id: str
    code_pattern: str
    name: str = ""
    enabled: bool = True
    sender_match: str = ""
    subject_match: str = ""
    code_group: int = 1
    ttl_seconds: int = 300
    site_url_match: str = ""

    @staticmethod
    def from_dict(d: dict) -> "Rule":
        return Rule(
            id=d["id"],
            code_pattern=d["codePattern"],
            name=d.get("name", ""),
            enabled=d.get("enabled", True),
            sender_match=d.get("senderMatch", ""),
            subject_match=d.get("subjectMatch", ""),
            code_group=int(d.get("codeGroup", 1)),
            ttl_seconds=int(d.get("ttlSeconds", 300)),
            site_url_match=d.get("siteUrlMatch", ""),
        )


@dataclass(frozen=True)
class ExtractResult:
    code: str
    source: str            # "rule" または "generic"
    score: int = 0
    rule_id: str = ""
    rule_name: str = ""


@dataclass
class _Candidate:
    id: str
    regex: "re.Pattern[str]"
    weight: int
    require_digit: bool = False
    require_letter: bool = False
    require_symbol: bool = False


@dataclass
class _Generic:
    window_after: int
    window_before: int
    distance_penalty_per_chars: int
    min_score: int
    prefix_bonus: int
    prefix_chars: frozenset
    keywords: List[Tuple["re.Pattern[str]", int]] = field(default_factory=list)
    candidates: List[_Candidate] = field(default_factory=list)
    reject_spans: List["re.Pattern[str]"] = field(default_factory=list)


# --------------------------------------------------------------------------
# 正規化
# --------------------------------------------------------------------------

def strip_html(text: str) -> str:
    """HTMLメール本文からタグを落として素のテキストにする"""
    if not _LOOKS_LIKE_HTML_RE.search(text):
        return text
    text = _SCRIPT_STYLE_RE.sub(" ", text)
    return _TAG_RE.sub(" ", text)


def normalize(text: str) -> str:
    """抽出前の正規化。

    - HTMLタグを除去
    - 実体参照を戻す (&amp; → &、&nbsp; → NBSP)
    - NFKC正規化 (全角英数字「１２３４５６」→「123456」、全角コロン「：」→「:」、
      NBSP → 半角スペース)
    - 連続する空白・改行を半角スペース1個に畳む (キーワードとの距離を数えやすくするため)

    実体参照はタグが無くても戻す。Gmail APIの snippet は
    タグを含まないのに `&nbsp;` などが残っている形式のため。
    """
    if not text:
        return ""
    text = strip_html(text)
    text = html.unescape(text)
    text = unicodedata.normalize("NFKC", text)
    return _WS_RE.sub(" ", text).strip()


# --------------------------------------------------------------------------
# エンジン本体
# --------------------------------------------------------------------------

class CodeExtractor:

    def __init__(self, rules_default: dict, user_rules: Optional[Sequence[Rule]] = None):
        self._generic = self._build_generic(rules_default["generic"])
        self._rules = list(user_rules or [])

    # ---- 生成 -----------------------------------------------------------

    @classmethod
    def load(cls, user_rules: Optional[Sequence[Rule]] = None,
             rules_path: Optional[str] = None,
             config_path: Optional[str] = None) -> "CodeExtractor":
        """rules.default.json と(あれば)config.json を読み込んで組み立てる。

        user_rules を直接渡すこともできる(config.json を経由せずルールを適用したい場合)。
        辞書のJSONは繰り返し読むのでキャッシュする(サーバー常駐時の無駄を避けるため)。
        """
        rules_default = _load_rules_default(rules_path or _DEFAULT_RULES_PATH)

        rules: List[Rule] = list(user_rules or [])
        if config_path and os.path.exists(config_path):
            with open(config_path, encoding="utf-8") as f:
                config = json.load(f)
            rules.extend(Rule.from_dict(r) for r in config.get("rules", []))

        return cls(rules_default, rules)

    @staticmethod
    def _build_generic(g: dict) -> _Generic:
        return _Generic(
            window_after=int(g.get("windowAfter", 60)),
            window_before=int(g.get("windowBefore", 30)),
            distance_penalty_per_chars=max(1, int(g.get("distancePenaltyPerChars", 10))),
            min_score=int(g.get("minScore", 14)),
            prefix_bonus=int(g.get("prefixBonus", 3)),
            prefix_chars=frozenset(g.get("prefixChars", [])),
            keywords=[(re.compile(k["regex"]), int(k["weight"])) for k in g["keywords"]],
            candidates=[
                _Candidate(
                    id=c["id"],
                    regex=re.compile(c["regex"]),
                    weight=int(c["weight"]),
                    require_digit=bool(c.get("requireDigit", False)),
                    require_letter=bool(c.get("requireLetter", False)),
                    require_symbol=bool(c.get("requireSymbol", False)),
                )
                for c in g["candidates"]
            ],
            reject_spans=[re.compile(r["regex"]) for r in g["rejectSpans"]],
        )

    # ---- 公開API --------------------------------------------------------

    def extract(self, body: str, subject: str = "", sender: str = "") -> Optional[ExtractResult]:
        """メールからコードを1つ取り出す。見つからなければ None。

        件名にコードが載る形式(「認証コード 552418」等)があるため、件名も本文に
        つなげて走査する。
        """
        text = normalize((subject + "\n" + body) if subject else body)
        if not text:
            return None

        hit = self._match_rules(text, normalize(subject), sender or "")
        if hit is not None:
            return hit

        return self._match_generic(text)

    # ---- 1段目: ユーザー定義ルール ---------------------------------------

    def _match_rules(self, text: str, subject: str, sender: str) -> Optional[ExtractResult]:
        for rule in self._rules:
            if not rule.enabled:
                continue
            if rule.sender_match and not re.search(rule.sender_match, sender):
                continue
            if rule.subject_match and not re.search(rule.subject_match, subject):
                continue
            m = re.search(rule.code_pattern, text)
            if not m:
                continue
            try:
                code = (m.group(rule.code_group) or "").strip()
            except (IndexError, re.error):
                continue
            if code:
                return ExtractResult(
                    code=code, source="rule", score=100,
                    rule_id=rule.id, rule_name=rule.name or rule.id,
                )
        return None

    # ---- 2段目: 汎用検出 -------------------------------------------------

    def _match_generic(self, text: str) -> Optional[ExtractResult]:
        g = self._generic
        dead = self._dead_zones(text)

        # (スコア, 出現位置, コード)。同点のときは後に出てきた方を採る
        # (「認証コード 111111 は失効しました。新しい認証コード 222222 を…」対策)
        best: Optional[Tuple[int, int, str]] = None

        for kw_re, kw_weight in g.keywords:
            for km in kw_re.finditer(text):
                windows = (
                    (km.end(), min(len(text), km.end() + g.window_after), True),
                    (max(0, km.start() - g.window_before), km.start(), False),
                )
                for win_start, win_end, is_after in windows:
                    if win_start >= win_end:
                        continue
                    segment = text[win_start:win_end]
                    for cand in g.candidates:
                        for cm in cand.regex.finditer(segment):
                            code = cm.group(1)
                            if not self._satisfies(cand, code):
                                continue
                            abs_start = win_start + cm.start(1)
                            abs_end = win_start + cm.end(1)
                            if self._overlaps(dead, abs_start, abs_end):
                                continue

                            distance = (abs_start - km.end()) if is_after else (km.start() - abs_end)
                            score = kw_weight + cand.weight
                            score -= max(0, distance) // g.distance_penalty_per_chars
                            if not is_after:
                                # コードがキーワードより前にある形式はやや弱い根拠
                                score -= 2
                            prefix = text[:abs_start].rstrip()
                            if prefix and prefix[-1] in g.prefix_chars:
                                score += g.prefix_bonus

                            if best is None or (score, abs_start) > (best[0], best[1]):
                                best = (score, abs_start, code)

        if best is None or best[0] < g.min_score:
            return None
        return ExtractResult(code=best[2], source="generic", score=best[0])

    # ---- 補助 -----------------------------------------------------------

    @staticmethod
    def _satisfies(cand: _Candidate, code: str) -> bool:
        if cand.require_digit and not any(c.isdigit() for c in code):
            return False
        if cand.require_letter and not any(c.isalpha() for c in code):
            return False
        if cand.require_symbol and all(c.isalnum() for c in code):
            return False
        return True

    def _dead_zones(self, text: str) -> List[Tuple[int, int]]:
        """コードとみなしてはいけない範囲(URL・金額・日付・注文番号など)を集める"""
        spans: List[Tuple[int, int]] = []
        for pattern in self._generic.reject_spans:
            for m in pattern.finditer(text):
                spans.append((m.start(), m.end()))
        return _merge_spans(spans)

    @staticmethod
    def _overlaps(spans: Iterable[Tuple[int, int]], start: int, end: int) -> bool:
        for s, e in spans:
            if start < e and s < end:
                return True
        return False


_rules_cache: dict = {}


def _load_rules_default(path: str) -> dict:
    key = os.path.abspath(path)
    if key not in _rules_cache:
        with open(key, encoding="utf-8") as f:
            _rules_cache[key] = json.load(f)
    return _rules_cache[key]


def _merge_spans(spans: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
    if not spans:
        return []
    spans.sort()
    merged = [spans[0]]
    for s, e in spans[1:]:
        last_s, last_e = merged[-1]
        if s <= last_e:
            merged[-1] = (last_s, max(last_e, e))
        else:
            merged.append((s, e))
    return merged


# --------------------------------------------------------------------------
# 動作確認用
# --------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    extractor = CodeExtractor.load()
    raw = sys.stdin.read()
    result = extractor.extract(raw)
    if result is None:
        print("検出できませんでした")
    else:
        print(f"コード: {result.code}  (方式: {result.source}, スコア: {result.score})")
