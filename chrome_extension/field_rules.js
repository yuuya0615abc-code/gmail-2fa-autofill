// このファイルは scripts/sync_shared.py が生成する。直接編集しないこと。
// 元: shared/field-rules.default.json
self.FIELD_RULES = {
  "version": 1,
  "_comment": "認証コード入力欄を見分けるための辞書。shared/js/field_detector.js が読む。正規表現の書き方は shared/README.md の「移植時のルール」に従うこと。",
  "field": {
    "minScore": 12,
    "strongPositiveWeight": 22,
    "excludeTypes": [
      "hidden",
      "checkbox",
      "radio",
      "file",
      "submit",
      "button",
      "image",
      "reset",
      "range",
      "color",
      "date",
      "datetime-local",
      "month",
      "week",
      "time",
      "email",
      "url"
    ],
    "signals": {
      "autocompleteOneTimeCode": 50,
      "autocompletePassword": -50,
      "inputModeNumeric": 8,
      "patternDigitsOnly": 6,
      "maxLengthInRange": 10,
      "maxLengthRange": [
        4,
        10
      ],
      "maxLengthTooShortBelow": 4,
      "maxLengthTooShort": -15,
      "singleFieldStep": 25,
      "typeWeights": {
        "password": 4,
        "tel": 4,
        "number": 4,
        "text": 2
      }
    },
    "positive": [
      {
        "id": "onetime-en",
        "regex": "(?i)one[-_ ]?time",
        "weight": 30
      },
      {
        "id": "otp-en",
        "regex": "(?i)(^|[^a-z])(otp|otc)([^a-z]|$)",
        "weight": 30
      },
      {
        "id": "authcode-en",
        "regex": "(?i)auth[-_ ]?code",
        "weight": 30
      },
      {
        "id": "verify-en",
        "regex": "(?i)verif(?:y|ication)",
        "weight": 25
      },
      {
        "id": "securitycode-en",
        "regex": "(?i)security[-_ ]?code",
        "weight": 25
      },
      {
        "id": "confirmcode-en",
        "regex": "(?i)confirm(?:ation)?[-_ ]?code",
        "weight": 25
      },
      {
        "id": "mfa-en",
        "regex": "(?i)(^|[^a-z0-9])(mfa|2fa|tfa)([^a-z0-9]|$)",
        "weight": 25
      },
      {
        "id": "twofactor-en",
        "regex": "(?i)two[-_ ]?factor",
        "weight": 25
      },
      {
        "id": "code-en",
        "regex": "(?i)(^|[^a-z])code([^a-z]|$)",
        "weight": 8
      },
      {
        "id": "token-en",
        "regex": "(?i)(^|[^a-z])token([^a-z]|$)",
        "weight": 12
      },
      {
        "id": "pin-en",
        "regex": "(?i)(^|[^a-z])pin([^a-z]|$)",
        "weight": 12
      },
      {
        "id": "onetime-ja",
        "regex": "ワンタイム",
        "weight": 30
      },
      {
        "id": "authcode-ja",
        "regex": "認証コード",
        "weight": 30
      },
      {
        "id": "confirmcode-ja",
        "regex": "確認コード",
        "weight": 30
      },
      {
        "id": "authnumber-ja",
        "regex": "認証番号",
        "weight": 28
      },
      {
        "id": "securitycode-ja",
        "regex": "セキュリティコード",
        "weight": 28
      },
      {
        "id": "passcode-ja",
        "regex": "パスコード",
        "weight": 25
      },
      {
        "id": "passcode-en",
        "regex": "(?i)(^|[^a-z])pass[-_ ]?code([^a-z]|$)",
        "weight": 25
      },
      {
        "id": "confirmnum-ja",
        "regex": "確認番号",
        "weight": 22
      },
      {
        "id": "authkey-ja",
        "regex": "認証キー",
        "weight": 22
      },
      {
        "id": "pin-ja",
        "regex": "暗証番号",
        "weight": 15
      },
      {
        "id": "code-ja",
        "regex": "コード",
        "weight": 6
      }
    ],
    "negative": [
      {
        "id": "password-en",
        "regex": "(?i)(^|[^a-z])(password|passwd|pwd|pass)([^a-z]|$)",
        "weight": -25,
        "group": "password"
      },
      {
        "id": "password-ja",
        "regex": "パスワード",
        "weight": -25,
        "group": "password"
      },
      {
        "id": "secret-ja",
        "regex": "秘密の(?:質問|answer)",
        "weight": -20,
        "group": "password"
      },
      {
        "id": "user-en",
        "regex": "(?i)(^|[^a-z])(user(?:name|id)?|login[-_ ]?id|account|mail|email|address)([^a-z]|$)",
        "weight": -25,
        "group": "identity"
      },
      {
        "id": "user-ja",
        "regex": "ユーザー|ユーザ名|メール|アドレス|氏名|お名前",
        "weight": -25,
        "group": "identity"
      },
      {
        "id": "search",
        "regex": "(?i)(^|[^a-z])(search|query|filter)([^a-z]|$)|検索",
        "weight": -20,
        "group": "other"
      },
      {
        "id": "postal",
        "regex": "(?i)(^|[^a-z])(zip|postal)([^a-z]|$)|郵便番号",
        "weight": -20,
        "group": "other"
      },
      {
        "id": "phone",
        "regex": "(?i)(^|[^a-z])(phone|tel|mobile)([^a-z]|$)|電話",
        "weight": -20,
        "group": "other"
      },
      {
        "id": "birth",
        "regex": "(?i)(^|[^a-z])(birth|dob)([^a-z]|$)|生年月日",
        "weight": -20,
        "group": "other"
      },
      {
        "id": "payment",
        "regex": "(?i)(^|[^a-z])(card|cvv|cvc|expiry|iban)([^a-z]|$)|カード番号",
        "weight": -45,
        "group": "other"
      },
      {
        "id": "amount",
        "regex": "(?i)(^|[^a-z])(amount|price|qty|quantity)([^a-z]|$)|金額|数量",
        "weight": -20,
        "group": "other"
      },
      {
        "id": "captcha",
        "regex": "(?i)captcha|画像認証",
        "weight": -45,
        "group": "other"
      },
      {
        "id": "coupon",
        "regex": "(?i)(^|[^a-z])(coupon|promo|referral|invite|discount|tracking)([^a-z]|$)|クーポン|プロモ|紹介コード|招待コード|割引|追跡番号",
        "weight": -30,
        "group": "other"
      }
    ]
  }
};
