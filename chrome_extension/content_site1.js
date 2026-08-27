// content_site1.js
//
// 対象サイト1つめの設定。自分の対象サイトに合わせて編集する。
// (manifest.json の1つめの content_scripts / host_permissions のURLも
//  実際のサイトに合わせて変更すること)
//
// 認証コード欄の探し方:
//   対象サイトの2段階認証ページでF12 →「要素」タブ → コード入力欄をクリックし、
//   <input> タグの name や id を確認して codeInputSelector に反映する。
//   type="password" になっているサイトもあるので type では絞らないのが無難。
//
// 自動クリックの回数上限・ロック対策は content_common.js が管理する。

(function () {
  window.__twoFaAutoFill({
    // ローカルサーバー側 config.json の services のキーと一致させる
    serviceName: "system1",

    // 認証コード入力欄を特定するCSSセレクタ。
    // **省略可**: 空にすると汎用ディテクタ(field_detector.js)が推定する。
    // まず空で試し、外すサイトだけここに実際のセレクタを書く。
    codeInputSelector: 'input[name="verification_code"]',

    // ログインボタンのセレクタ。通常はこのままでよい。
    // 自動で見つからない場合のみ、実サイトのセレクタを先頭に追加する。
    loginButtonSelectors: ['button[type="submit"]', 'input[type="submit"]'],

    // 自動ログイン試行の上限(誤コード連打によるアカウントロック防止)
    maxSubmitAttempts: 3,
  });
})();
