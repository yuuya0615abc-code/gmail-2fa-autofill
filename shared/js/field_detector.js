// field_detector.js
//
// 「この入力欄は認証コード欄か?」を判定する。
// Chrome/Edge拡張 と iOSのSafari Web Extension で共有する。
//
// 設計方針: 採点はDOMに依存しない純関数 (scoreDescriptor) にして、
// DOMに触るのは薄いアダプタ (describeInput / findCodeInput) だけにする。
// こうすると、ブラウザなしで shared/field-testcases.json を回して検証できる。
//
// 辞書は shared/field-rules.default.json。パターンを足すときは
// 必ず shared/field-testcases.json にケースを足してから直すこと。

(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.FieldDetector = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  /**
   * 辞書の正規表現は先頭に `(?i)` が付くことがある(Python/Swift/Kotlinと共通の書き方)。
   * JSはインラインフラグに対応しないため、剥がして i フラグに変換する。
   * shared/README.md の「移植時のルール」4 に対応。
   */
  function compile(pattern) {
    if (pattern.indexOf("(?i)") === 0) {
      return new RegExp(pattern.slice(4), "i");
    }
    return new RegExp(pattern);
  }

  function compileRules(rulesJson) {
    var field = rulesJson.field;
    return {
      minScore: field.minScore,
      strongPositiveWeight: field.strongPositiveWeight,
      excludeTypes: field.excludeTypes,
      signals: field.signals,
      positive: field.positive.map(function (p) {
        return { id: p.id, regex: compile(p.regex), weight: p.weight };
      }),
      negative: field.negative.map(function (n) {
        return { id: n.id, regex: compile(n.regex), weight: n.weight, group: n.group };
      })
    };
  }

  // ------------------------------------------------------------------
  // 採点 (純関数)
  // ------------------------------------------------------------------

  /**
   * @param descriptor 入力欄の特徴。DOMを持たないただのオブジェクト:
   *   { type, name, id, placeholder, ariaLabel, label, className,
   *     autocomplete, inputMode, pattern, maxLength, value, disabled, readOnly, visible }
   * @param context ページ全体の状況:
   *   { fillableFieldCount, hasIdentityField }
   * @param rules compileRules() の戻り値
   * @returns { isCodeField, score, reasons }
   */
  function scoreDescriptor(descriptor, context, rules) {
    var d = descriptor || {};
    var ctx = context || {};
    var reasons = [];

    // --- 足切り ---------------------------------------------------
    var type = (d.type || "text").toLowerCase();
    if (rules.excludeTypes.indexOf(type) !== -1) {
      return reject("type=" + type + " は対象外");
    }
    if (d.disabled || d.readOnly) {
      return reject("無効または読み取り専用");
    }
    if (d.visible === false) {
      return reject("画面に見えていない");
    }
    if (d.value) {
      return reject("すでに入力済み");
    }

    var autocomplete = (d.autocomplete || "").toLowerCase();
    if (autocomplete === "current-password" || autocomplete === "new-password") {
      return reject('autocomplete="' + autocomplete + '" はパスワード欄');
    }

    // --- 採点 -----------------------------------------------------
    var score = 0;
    var signals = rules.signals;

    if (autocomplete === "one-time-code") {
      score += signals.autocompleteOneTimeCode;
      reasons.push('autocomplete="one-time-code" (+' + signals.autocompleteOneTimeCode + ")");
    }

    var typeWeight = signals.typeWeights[type];
    if (typeof typeWeight === "number") {
      score += typeWeight;
      reasons.push("type=" + type + " (+" + typeWeight + ")");
    }

    if ((d.inputMode || "").toLowerCase() === "numeric") {
      score += signals.inputModeNumeric;
      reasons.push('inputmode="numeric" (+' + signals.inputModeNumeric + ")");
    }

    // pattern="\d{6}" / "[0-9]*" のように数字だけを受け付ける指定かどうか
    var pattern = (d.pattern || "").replace(/[\^$]/g, "");
    if (pattern && /^(\\d|\[0-9\])([*+]|\{[0-9]+(,[0-9]*)?\})?$/.test(pattern)) {
      score += signals.patternDigitsOnly;
      reasons.push("pattern が数字のみ (+" + signals.patternDigitsOnly + ")");
    }

    var maxLength = d.maxLength;
    if (typeof maxLength === "number" && maxLength > 0) {
      if (maxLength < signals.maxLengthTooShortBelow) {
        // 1桁ずつ複数の欄に分ける入力UI。コードを丸ごと入れる相手ではない
        score += signals.maxLengthTooShort;
        reasons.push("maxlength=" + maxLength + " は短すぎる (" + signals.maxLengthTooShort + ")");
      } else if (maxLength >= signals.maxLengthRange[0] && maxLength <= signals.maxLengthRange[1]) {
        score += signals.maxLengthInRange;
        reasons.push("maxlength=" + maxLength + " (+" + signals.maxLengthInRange + ")");
      }
    }

    // 語句による加点。name/id/placeholder/ラベル等をつなげて探す
    var haystack = buildHaystack(d);
    var strongestPositive = 0;
    for (var i = 0; i < rules.positive.length; i++) {
      var p = rules.positive[i];
      if (p.regex.test(haystack)) {
        score += p.weight;
        reasons.push(p.id + " (+" + p.weight + ")");
        if (p.weight > strongestPositive) strongestPositive = p.weight;
      }
    }

    // 「入力欄がこれ1つだけで、ユーザー名欄が無い画面」= 2段階目の確認画面とみなす。
    // 認証コード欄が type="password" で name にも手がかりが無いサイトを拾うための保険。
    var isSingleFieldStep = ctx.fillableFieldCount === 1 && !ctx.hasIdentityField;
    if (isSingleFieldStep) {
      score += signals.singleFieldStep;
      reasons.push("入力欄が1つだけの確認画面 (+" + signals.singleFieldStep + ")");
    }

    var hasStrongPositive = strongestPositive >= rules.strongPositiveWeight;

    for (var j = 0; j < rules.negative.length; j++) {
      var n = rules.negative[j];
      if (!n.regex.test(haystack)) continue;

      // 強い正の手がかりがあれば password/identity の減点は無視する。
      // 「認証コード」と書いてあるのに name が password の欄が実在するため。
      if (hasStrongPositive && (n.group === "password" || n.group === "identity")) {
        reasons.push(n.id + " は強い手がかりがあるため無視");
        continue;
      }
      // 1項目だけの画面なら password の減点も無視する。
      // ただし identity は打ち消さない(「ユーザー名だけ入力する画面」がありうる)。
      if (isSingleFieldStep && n.group === "password") {
        reasons.push(n.id + " は1項目だけの画面のため無視");
        continue;
      }
      score += n.weight;
      reasons.push(n.id + " (" + n.weight + ")");
    }

    return {
      isCodeField: score >= rules.minScore,
      score: score,
      reasons: reasons
    };

    function reject(why) {
      return { isCodeField: false, score: -Infinity, reasons: [why] };
    }
  }

  function buildHaystack(d) {
    return [
      d.name, d.id, d.placeholder, d.ariaLabel, d.label, d.className, d.title
    ].filter(Boolean).join(" ");
  }

  // ------------------------------------------------------------------
  // DOMアダプタ
  // ------------------------------------------------------------------

  var FILLABLE_SELECTOR =
    'input:not([type="hidden"]):not([type="submit"]):not([type="button"]):not([type="image"]):not([type="reset"]):not([type="checkbox"]):not([type="radio"])';

  function isVisible(el) {
    if (!el) return false;
    if (el.hidden) return false;
    if (typeof el.getClientRects === "function" && el.getClientRects().length === 0) return false;
    if (typeof getComputedStyle === "function") {
      var style = getComputedStyle(el);
      if (style && (style.visibility === "hidden" || style.display === "none")) return false;
    }
    return true;
  }

  /** input要素から採点用の記述子を作る */
  function describeInput(el) {
    return {
      type: (el.getAttribute("type") || "text").toLowerCase(),
      name: el.getAttribute("name") || "",
      id: el.getAttribute("id") || "",
      placeholder: el.getAttribute("placeholder") || "",
      ariaLabel: el.getAttribute("aria-label") || "",
      title: el.getAttribute("title") || "",
      label: findLabelText(el),
      className: el.getAttribute("class") || "",
      autocomplete: el.getAttribute("autocomplete") || "",
      inputMode: el.getAttribute("inputmode") || "",
      pattern: el.getAttribute("pattern") || "",
      maxLength: el.maxLength > 0 ? el.maxLength : null,
      value: el.value || "",
      disabled: !!el.disabled,
      readOnly: !!el.readOnly,
      visible: isVisible(el)
    };
  }

  /** <label for=...> / 親の<label> / 直前のテキストから、その欄の説明文を拾う */
  function findLabelText(el) {
    var doc = el.ownerDocument;
    var texts = [];

    if (el.id && doc) {
      var explicit = doc.querySelector('label[for="' + cssEscape(el.id) + '"]');
      if (explicit) texts.push(explicit.textContent);
    }
    if (typeof el.closest === "function") {
      var wrapping = el.closest("label");
      if (wrapping) texts.push(wrapping.textContent);
    }
    var previous = el.previousElementSibling;
    if (previous && /^(label|span|div|td|th|p)$/i.test(previous.tagName)) {
      texts.push(previous.textContent);
    }

    return texts.join(" ").replace(/\s+/g, " ").trim().slice(0, 200);
  }

  function cssEscape(value) {
    if (typeof CSS !== "undefined" && CSS.escape) return CSS.escape(value);
    return value.replace(/["\\]/g, "\\$&");
  }

  /** ページ全体の状況を調べる(1項目だけの確認画面かどうかの判定に使う) */
  function describeContext(root, rules) {
    var inputs = Array.prototype.slice.call(root.querySelectorAll(FILLABLE_SELECTOR));
    var fillable = inputs.filter(function (el) {
      var type = (el.getAttribute("type") || "text").toLowerCase();
      return isVisible(el) && !el.disabled && !el.readOnly &&
             rules.excludeTypes.indexOf(type) === -1;
    });

    var identityPatterns = rules.negative.filter(function (n) { return n.group === "identity"; });
    var hasIdentityField = fillable.some(function (el) {
      var type = (el.getAttribute("type") || "text").toLowerCase();
      if (type === "email") return true;
      var haystack = buildHaystack(describeInput(el));
      return identityPatterns.some(function (n) { return n.regex.test(haystack); });
    });

    return {
      fillableFieldCount: fillable.length,
      hasIdentityField: hasIdentityField,
      fields: fillable
    };
  }

  /**
   * ページから認証コード欄を1つ選ぶ。
   * @returns { element, score, reasons } または null
   */
  function findCodeInput(root, rulesJson) {
    var rules = compileRules(rulesJson);
    var doc = root || document;
    var context = describeContext(doc, rules);

    var best = null;
    for (var i = 0; i < context.fields.length; i++) {
      var el = context.fields[i];
      var result = scoreDescriptor(describeInput(el), context, rules);
      if (!result.isCodeField) continue;
      if (!best || result.score > best.score) {
        best = { element: el, score: result.score, reasons: result.reasons };
      }
    }
    return best;
  }

  return {
    compile: compile,
    compileRules: compileRules,
    scoreDescriptor: scoreDescriptor,
    describeInput: describeInput,
    describeContext: describeContext,
    findCodeInput: findCodeInput,
    FILLABLE_SELECTOR: FILLABLE_SELECTOR
  };
});
