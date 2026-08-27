// Safari Web Extension のバックグラウンド (Service Worker)。
//
// 役割: コンテンツスクリプトからの要求を受け、ネイティブ側
// (SafariWebExtensionHandler.swift) に最新の認証コードを問い合わせて返す。
// PC版の chrome_extension/background.js がローカルサーバーに問い合わせていたのを、
// iOSではネイティブメッセージングに置き換える形。

const LOG_PREFIX = "[2段階認証自動入力]";

browser.runtime.onMessage.addListener(async (request) => {
  if (request?.type !== "getCode") {
    return { success: false, error: "unknown request" };
  }

  try {
    // ネイティブ側(本体アプリ)へ問い合わせる。
    // 本体アプリがGmailから取得したコードを App Group 経由で受け取る想定。
    const response = await browser.runtime.sendNativeMessage("application.id", {
      type: "getCode",
      url: request.url,
    });
    console.log(LOG_PREFIX, "ネイティブ応答:", response);
    return response;
  } catch (error) {
    console.error(LOG_PREFIX, "ネイティブ問い合わせに失敗:", error);
    return { success: false, error: String(error) };
  }
});
