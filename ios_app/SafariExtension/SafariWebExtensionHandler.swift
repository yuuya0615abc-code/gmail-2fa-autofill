import SafariServices
import os.log

/// Safari Web Extension のネイティブ側の受け口。
///
/// iOSでは認証コード入力欄が `type="password"` のことが多く、カスタムキーボードも
/// iOS 18 のワンタイムコードAutoFillも効かない。DOMを直接触れる Safari拡張だけが
/// 型に関係なく入力できるため、これが自動入力の主力になる。
///
/// 現時点は疎通確認のみ。この先で、本体アプリがGmailから取得したコードを
/// App Group 経由で受け取り、コンテンツスクリプトへ返す役割を持たせる。
final class SafariWebExtensionHandler: NSObject, NSExtensionRequestHandling {

    /// JS側とやり取りするときのキー。SafariServices の同名定数と衝突させないため
    /// ファイル内でのみ使う名前にしている。
    private static let messageKey = "message"

    private static let log = Logger(subsystem: "jp.yuuya.twofa.SafariExtension", category: "handler")

    func beginRequest(with context: NSExtensionContext) {
        let item = context.inputItems.first as? NSExtensionItem
        let message = item?.userInfo?[Self.messageKey]

        Self.log.debug("拡張機能からメッセージを受信: \(String(describing: message), privacy: .public)")

        // TODO: App Group から最新の認証コードを読み、有効期限内なら返す
        let response = NSExtensionItem()
        response.userInfo = [
            Self.messageKey: [
                "ok": true,
                "note": "native handler reachable",
            ] as [String: Any]
        ]

        context.completeRequest(returningItems: [response], completionHandler: nil)
    }
}
