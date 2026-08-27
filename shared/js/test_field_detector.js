// 認証コード欄ディテクタのテスト。
//
//   node shared/js/test_field_detector.js
//
// DOMを使わない記述子ベースなので、ブラウザもjsdomも要らない。
// パターンを足すときは、先に shared/field-testcases.json にケースを足すこと。

"use strict";

const fs = require("fs");
const path = require("path");
const assert = require("assert");

const FieldDetector = require("./field_detector.js");

const SHARED = path.join(__dirname, "..");
const rulesJson = JSON.parse(fs.readFileSync(path.join(SHARED, "field-rules.default.json"), "utf8"));
const corpus = JSON.parse(fs.readFileSync(path.join(SHARED, "field-testcases.json"), "utf8"));

const rules = FieldDetector.compileRules(rulesJson);

let passed = 0;
const failures = [];

function check(testCase, expected) {
  const context = testCase.context || corpus.defaultContext;
  const result = FieldDetector.scoreDescriptor(testCase.descriptor, context, rules);

  if (result.isCodeField === expected) {
    passed += 1;
    return;
  }
  failures.push(
    `  ${testCase.id}: 期待 ${expected ? "検出する" : "検出しない"} / ` +
    `実際 ${result.isCodeField ? "検出した" : "検出しなかった"} ` +
    `(score=${result.score})\n    根拠: ${result.reasons.join(", ")}`
  );
}

for (const testCase of corpus.positive) check(testCase, true);
for (const testCase of corpus.negative) check(testCase, false);

// 辞書の正規表現がすべてJSで有効か(移植時のルール4の確認)
for (const entry of rulesJson.field.positive.concat(rulesJson.field.negative)) {
  assert.doesNotThrow(
    () => FieldDetector.compile(entry.regex),
    `辞書の正規表現が不正: ${entry.id}`
  );
}

// 同点のときに最も高いものが選ばれること(findCodeInputの前提)
assert.strictEqual(
  FieldDetector.scoreDescriptor({ type: "text", name: "otp" }, corpus.defaultContext, rules).isCodeField,
  true
);

// ------------------------------------------------------------------
// DOMアダプタの通しテスト
//
// describeInput / describeContext / findCodeInput は DOM に触るため、
// 最小限のフェイクDOMで動かす。jsdomは入れない(依存を増やさないため)。
// ------------------------------------------------------------------

function fakeInput(attrs, extra) {
  const el = Object.assign({
    tagName: "INPUT",
    value: "",
    disabled: false,
    readOnly: false,
    hidden: false,
    maxLength: -1,
    previousElementSibling: null,
    getAttribute(name) {
      const v = attrs[name === "class" ? "className" : name];
      return v === undefined ? null : v;
    },
    getClientRects() { return [{}]; },   // 既定では表示されている扱い
    closest() { return null; }
  }, extra || {});
  el.ownerDocument = null;
  return el;
}

function fakeDocument(inputs) {
  const doc = {
    querySelectorAll() { return inputs; },
    querySelector() { return null; }     // <label for=...> は無い前提
  };
  inputs.forEach((el) => { el.ownerDocument = doc; });
  return doc;
}

function runDomCase(name, inputs, expectedName) {
  const doc = fakeDocument(inputs);
  const hit = FieldDetector.findCodeInput(doc, rulesJson);
  const actual = hit ? hit.element.getAttribute("name") : null;
  if (actual === expectedName) {
    passed += 1;
    return;
  }
  failures.push(
    `  [DOM] ${name}: 期待 ${expectedName === null ? "検出なし" : expectedName} / 実際 ${actual === null ? "検出なし" : actual}` +
    (hit ? `\n    根拠: ${hit.reasons.join(", ")}` : "")
  );
}

let domCaseCount = 0;

// 通常のログイン画面(ユーザー名 + パスワード)では何も拾わない
domCaseCount += 1;
runDomCase(
  "ログイン画面",
  [
    fakeInput({ type: "text", name: "username" }),
    fakeInput({ type: "password", name: "password" })
  ],
  null
);

// 入力欄が1つだけの確認画面。name に手がかりが無くても拾う
domCaseCount += 1;
runDomCase(
  "1項目だけの確認画面",
  [fakeInput({ type: "password", name: "q1w2e3" })],
  "q1w2e3"
);

// 直前の要素のテキストがラベル代わりになっている場合
domCaseCount += 1;
runDomCase(
  "直前のテキストがラベル",
  [
    fakeInput({ type: "text", name: "u" }),
    fakeInput({ type: "text", name: "f2" }, {
      previousElementSibling: { tagName: "LABEL", textContent: "  認証コード  " }
    }),
    fakeInput({ type: "password", name: "password" })
  ],
  "f2"
);

// 非表示の欄は数にも入れないし選ばない
domCaseCount += 1;
runDomCase(
  "非表示の欄は無視",
  [
    fakeInput({ type: "text", name: "otp" }, { getClientRects() { return []; } }),
    fakeInput({ type: "text", name: "verification_code" })
  ],
  "verification_code"
);

// 候補が複数あるときは最高スコアを選ぶ
domCaseCount += 1;
runDomCase(
  "複数候補から最高スコアを選ぶ",
  [
    fakeInput({ type: "text", name: "code" }),
    fakeInput({ type: "text", name: "one_time_code", autocomplete: "one-time-code" })
  ],
  "one_time_code"
);

const total = corpus.positive.length + corpus.negative.length + domCaseCount;

if (failures.length > 0) {
  console.error(`✗ ${failures.length}/${total} 件が失敗しました:\n`);
  console.error(failures.join("\n"));
  process.exit(1);
}

console.log(`✓ 認証コード欄ディテクタ: ${passed}/${total} 件すべてパス`);
