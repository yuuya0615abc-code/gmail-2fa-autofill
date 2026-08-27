// ページに差し込まれるコンテンツスクリプト。
//
// iOSでは認証コード欄が type="password" のことが多く、カスタムキーボードも
// iOS 18のワンタイムコードAutoFillも効かない。DOMを直接触れるこのスクリプトが
// 自動入力の主力になる。
//
// 認証コード欄の判定は shared/js/field_detector.js に委ねる
// (このフォルダの field_detector.js は scripts/sync_shared.py が配る複製)。
// サイトごとにセレクタを書かなくても推定できる。

const LOG_PREFIX = "[2段階認証自動入力]";

// コードの到着を待つ間隔と回数。PC版 content_common.js と揃えている。
const FILL_INTERVAL_MS = 3000;
const MAX_FILL_ATTEMPTS = 10;
// 認証コード欄が連続でこの回数見つからなければ、2段階認証ページではないと判断して止める
const MAX_MISSING_ATTEMPTS = 2;

let attempts = 0;
let missingCount = 0;
let timer = null;

function stop() {
  if (timer !== null) {
    clearInterval(timer);
    timer = null;
  }
}

function fillCode(input, code) {
  input.focus();
  input.value = code;
  input.dispatchEvent(new Event("input", { bubbles: true }));
  input.dispatchEvent(new Event("change", { bubbles: true }));
  console.log(LOG_PREFIX, "コードを入力しました");
}

async function tryFillOnce() {
  if (typeof FieldDetector === "undefined" || typeof self.FIELD_RULES === "undefined") {
    console.warn(LOG_PREFIX, "ディテクタが読み込まれていません");
    stop();
    return;
  }

  const hit = FieldDetector.findCodeInput(document, self.FIELD_RULES);
  if (!hit) {
    missingCount += 1;
    if (missingCount >= MAX_MISSING_ATTEMPTS) {
      console.log(LOG_PREFIX, "認証コード欄が見つからないため、このページでは何もしません");
      stop();
    }
    return;
  }
  missingCount = 0;

  console.log(LOG_PREFIX, "認証コード欄を推定 (score=" + hit.score + "):", hit.reasons.join(", "));

  try {
    const response = await browser.runtime.sendMessage({
      type: "getCode",
      url: location.href
    });
    if (response && response.success && response.code) {
      fillCode(hit.element, response.code);
      stop();
    } else {
      console.log(LOG_PREFIX, "コード未取得:", response && response.error);
    }
  } catch (error) {
    console.error(LOG_PREFIX, "コードの問い合わせに失敗:", error);
  }
}

(function main() {
  // 2段階認証ページらしさが無いページでは監視すら始めない
  const hasCandidate = document.querySelector(
    'input[type="password"], input[autocomplete="one-time-code"], input[inputmode="numeric"]'
  );
  if (!hasCandidate) return;

  timer = setInterval(() => {
    attempts += 1;
    tryFillOnce();
    if (attempts >= MAX_FILL_ATTEMPTS) stop();
  }, FILL_INTERVAL_MS);
})();
