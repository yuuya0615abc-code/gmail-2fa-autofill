// ページに差し込まれるコンテンツスクリプト。
//
// いまは疎通確認だけ。次の段階でここに「汎用コード入力欄ディテクタ」を載せる:
//   - autocomplete="one-time-code" / inputmode="numeric"
//   - name/id/placeholder に otp|otc|authcode|verif|token|認証|確認|ワンタイム
//   - maxlength 4〜8
// PC版 chrome_extension/content_common.js のロジック(自動入力 + ログインボタン
// 自動クリック + 送信回数上限)を移植し、Chrome拡張と共有する。

const LOG_PREFIX = "[2段階認証自動入力]";

(function main() {
  // 2段階認証ページらしさが無いページでは何もしない(常時走らせない)
  const hasPasswordField = document.querySelector('input[type="password"]') !== null;
  const hasOneTimeCodeField =
    document.querySelector('input[autocomplete="one-time-code"]') !== null;

  if (!hasPasswordField && !hasOneTimeCodeField) {
    return;
  }

  console.log(LOG_PREFIX, "認証コード欄の可能性がある画面を検出しました", location.hostname);
})();
