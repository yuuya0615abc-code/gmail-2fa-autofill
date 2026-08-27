// content_site2.js
//
// 対象サイト2つめの設定。編集方法は content_site1.js のコメントを参照。
// 対象サイトが1つだけの場合は、このファイルと manifest.json の
// 2つめの content_scripts / host_permissions エントリを削除してよい。
// 3つ以上に増やす場合は、このファイルをコピーして
// content_site3.js を作り、manifest.json にエントリを追加する。

(function () {
  window.__twoFaAutoFill({
    serviceName: "system2",
    // 省略可。空にすると汎用ディテクタ(field_detector.js)が推定する
    codeInputSelector: 'input[name="twofactorcode"]',
    loginButtonSelectors: ['button[type="submit"]', 'input[type="submit"]'],
    maxSubmitAttempts: 3,
  });
})();
