// content_common.js
//
// システム①・②共通の「認証コード自動入力 → ログインボタン自動クリック」ロジック。
//
// ログイン後のポータル画面など、認証コード欄がないページでは
// 2回(約6秒)確認して見つからなければ監視を終了し、ログを出し続けない。
//
// ログインボタンの自動クリックは、コードが誤っていた場合にアカウントロックを
// 招くおそれがある。そのためページを再読み込みしても回数がリセットされない
// sessionStorage で自動送信の回数を管理し、上限(既定3回)に達したら
// それ以降は自動クリックを止めて手動操作に切り替えさせる。

window.__twoFaAutoFill = function (config) {
  const {
    serviceName,
    // 省略可。指定すればそちらを優先し、無ければ汎用ディテクタ
    // (field_detector.js) が認証コード欄を推定する。
    codeInputSelector = "",
    loginButtonSelectors = [],
    loginButtonTextPattern = /ログイン|送信|認証|次へ|確定|OK/i,
    maxFillAttempts = 10,
    fillIntervalMs = 3000,
    clickDelayMs = 500,
    maxSubmitAttempts = 3,
    // 認証コード欄が連続でこの回数見つからなければ、2段階認証ページではないと
    // 判断して監視を終了する(ログイン後のポータル画面などでログが出続けるのを防ぐ)
    maxMissingInputAttempts = 2,
  } = config;

  const LOG_PREFIX = "[2段階認証自動入力]";
  const STORAGE_KEY = "twoFaAutoSubmitCount:" + serviceName;

  function getSubmitCount() {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    return raw ? parseInt(raw, 10) || 0 : 0;
  }

  function incrementSubmitCount() {
    const next = getSubmitCount() + 1;
    sessionStorage.setItem(STORAGE_KEY, String(next));
    return next;
  }

  // 認証コード欄を探す。
  // 1. サイト固有のセレクタが指定されていればそれを最優先する(従来どおりの動作)
  // 2. 見つからなければ汎用ディテクタに推定させる
  //    (shared/js/field_detector.js。辞書は field_rules.js が self.FIELD_RULES に入れる)
  function findCodeInput() {
    if (codeInputSelector) {
      const explicit = document.querySelector(codeInputSelector);
      if (explicit) return explicit;
    }

    if (typeof FieldDetector === "undefined" || !self.FIELD_RULES) {
      if (!codeInputSelector) {
        console.warn(
          LOG_PREFIX +
            " codeInputSelector も汎用ディテクタも使えません。" +
            "manifest.json の js に field_rules.js と field_detector.js を含めてください。"
        );
      }
      return null;
    }

    const hit = FieldDetector.findCodeInput(document, self.FIELD_RULES);
    if (!hit) return null;

    console.log(
      LOG_PREFIX + " 汎用ディテクタが認証コード欄を推定しました (score=" + hit.score + "): " +
        hit.reasons.join(", ")
    );
    return hit.element;
  }

  // 認証コード欄と同じ <form> 内から、それらしいログインボタンを探す。
  // 明示的なセレクタが当たらない場合は、ボタン文言(「ログイン」等)で推測する。
  function findLoginButton(codeInput) {
    const scope = (codeInput && codeInput.closest("form")) || document;

    for (const selector of loginButtonSelectors) {
      const el = scope.querySelector(selector);
      if (el && !el.disabled) return el;
    }

    const candidates = scope.querySelectorAll(
      'button, input[type="submit"], input[type="button"], a[role="button"]'
    );
    for (const el of candidates) {
      if (el.disabled) continue;
      const label = (el.value || el.textContent || "").trim();
      if (loginButtonTextPattern.test(label)) return el;
    }

    return null;
  }

  function fillCode(input, code) {
    input.focus();
    input.value = code;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
    console.log(
      "%c" + LOG_PREFIX + " ✅ コードを入力しました: " + code,
      "color: green; font-weight: bold;"
    );
  }

  function clickLoginButton(codeInput) {
    const submitCount = getSubmitCount();
    if (submitCount >= maxSubmitAttempts) {
      console.warn(
        LOG_PREFIX +
          " ⚠️ 自動ログイン試行が上限(" +
          maxSubmitAttempts +
          "回)に達しました。ロック防止のため自動クリックを停止します。以降は手動でログインボタンを押してください。"
      );
      return;
    }

    const button = findLoginButton(codeInput);
    if (!button) {
      console.warn(LOG_PREFIX + " ログインボタンが見つからず、自動クリックできません。手動で押してください。");
      return;
    }

    const count = incrementSubmitCount();
    console.log(
      "%c" +
        LOG_PREFIX +
        " 🖱 ログインボタンを自動クリックします (" +
        count +
        "/" +
        maxSubmitAttempts +
        "回目)",
      "color: blue; font-weight: bold;"
    );
    button.click();
  }

  function tryFillOnce(attemptNo, stop) {
    const input = findCodeInput();
    if (!input) {
      missingInputCount += 1;
      if (missingInputCount >= maxMissingInputAttempts) {
        console.log(
          LOG_PREFIX +
            " 認証コード欄が見つからないため、このページでは何もしません(2段階認証ページではないと判断)。"
        );
        stop();
      }
      return;
    }
    missingInputCount = 0;

    if (input.value) {
      console.log(LOG_PREFIX + " 既に入力済みのため監視を終了します。");
      stop();
      return;
    }

    console.log(LOG_PREFIX + " 試行 #" + attemptNo + ": サーバーに問い合わせます...");
    try {
      chrome.runtime.sendMessage(
        { type: "GET_CODE", service: serviceName },
        (response) => {
          if (chrome.runtime.lastError) {
            console.warn(
              LOG_PREFIX + " 試行 #" + attemptNo + ": 通信エラー:",
              chrome.runtime.lastError.message
            );
            return;
          }
          if (response && response.success && response.code) {
            fillCode(input, response.code);
            stop();
            setTimeout(() => clickLoginButton(input), clickDelayMs);
          } else {
            console.log(
              LOG_PREFIX + " 試行 #" + attemptNo + ": コード未取得:",
              response && response.error
            );
          }
        }
      );
    } catch (e) {
      console.error(LOG_PREFIX + " 試行 #" + attemptNo + ": 例外:", e);
    }
  }

  console.log(
    "%c" +
      LOG_PREFIX +
      " " +
      serviceName +
      " 用スクリプトを起動しました(ログインボタン自動クリック対応、上限" +
      maxSubmitAttempts +
      "回)",
    "color: green; font-weight: bold;"
  );

  let attempts = 0;
  let missingInputCount = 0;
  const timer = setInterval(() => {
    attempts += 1;
    tryFillOnce(attempts, () => clearInterval(timer));
    if (attempts >= maxFillAttempts) {
      clearInterval(timer);
    }
  }, fillIntervalMs);
};
