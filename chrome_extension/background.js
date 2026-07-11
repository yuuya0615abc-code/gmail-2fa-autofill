// background.js
//
// content script (ページ上で動くスクリプト)からのリクエストを受け取り、
// ローカルサーバー(http://127.0.0.1:8765)にGmailの認証コードを問い合わせる。
//
// content scriptから直接ローカルサーバーにアクセスしようとすると
// ページ側のCSP(セキュリティ制限)に引っかかることがあるため、
// バックグラウンド側で代理リクエストを行う設計にしている。

const SERVER_BASE_URL = "http://127.0.0.1:8765";

chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.type !== "GET_CODE") {
    return false;
  }

  const service = request.service; // "system1" or "system2"

  fetch(`${SERVER_BASE_URL}/code/${service}`)
    .then((res) => res.json())
    .then((data) => {
      sendResponse(data);
    })
    .catch((err) => {
      sendResponse({
        success: false,
        error:
          "ローカルサーバーに接続できませんでした。server_app.py が起動しているか確認してください。(" +
          String(err) +
          ")",
      });
    });

  // 非同期でsendResponseを呼ぶことをChromeに伝える
  return true;
});
