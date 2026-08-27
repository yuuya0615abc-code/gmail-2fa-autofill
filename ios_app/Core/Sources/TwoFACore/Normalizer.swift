import Foundation

/// 抽出前の正規化。Python版 (shared/python/code_extractor.py の normalize) と
/// 同じ結果になること。順番も同じにしてある。
///   1. HTMLタグを除去
///   2. NFKC正規化 (全角「１２３４５６」→「123456」、全角コロン「：」→「:」)
///   3. 連続する空白・改行を半角スペース1個に畳む
public enum Normalizer {

    public static func normalize(_ text: String) -> String {
        guard !text.isEmpty else { return "" }
        var s = stripHTML(text)
        // 実体参照はタグが無くても戻す。Gmail APIの snippet は
        // タグを含まないのに `&nbsp;` などが残っている形式のため。
        s = unescapeEntities(s)
        // precomposedStringWithCompatibilityMapping == NFKC
        // (ここで NBSP も半角スペースに変換される)
        s = s.precomposedStringWithCompatibilityMapping
        s = Self.whitespaceRuns.stringByReplacingMatches(
            in: s,
            range: NSRange(location: 0, length: (s as NSString).length),
            withTemplate: " "
        )
        return s.trimmingCharacters(in: .whitespaces)
    }

    public static func stripHTML(_ text: String) -> String {
        let ns = text as NSString
        let full = NSRange(location: 0, length: ns.length)
        guard Self.anyTag.firstMatch(in: text, range: full) != nil else { return text }

        var s = Self.scriptOrStyle.stringByReplacingMatches(in: text, range: full, withTemplate: " ")
        s = Self.anyTag.stringByReplacingMatches(
            in: s,
            range: NSRange(location: 0, length: (s as NSString).length),
            withTemplate: " "
        )
        return s
    }

    /// HTML実体参照のうち、認証コードメールで実際に見かけるものだけを戻す。
    /// Python の html.unescape は全ての名前付き実体に対応するが、こちらは代表的なものだけ。
    /// コード自体が実体参照になることは無いため、差が出るのは前後の飾り文字に限られる。
    static func unescapeEntities(_ text: String) -> String {
        guard text.contains("&") else { return text }

        var s = text
        let named: [(String, String)] = [
            // Python の html.unescape と揃えて NBSP に戻す (直後のNFKCで半角スペースになる)
            ("&nbsp;", "\u{00A0}"),
            ("&lt;", "<"),
            ("&gt;", ">"),
            ("&quot;", "\""),
            ("&apos;", "'"),
            ("&#39;", "'"),
            ("&#x27;", "'"),
            ("&yen;", "¥"),
            ("&mdash;", "—"),
            ("&ndash;", "–"),
            // &amp; は最後に置く。先に戻すと "&amp;lt;" が "<" になってしまう
            ("&amp;", "&"),
        ]
        for (entity, replacement) in named {
            s = s.replacingOccurrences(of: entity, with: replacement, options: .caseInsensitive)
        }
        return replaceNumericEntities(s)
    }

    private static func replaceNumericEntities(_ text: String) -> String {
        let ns = text as NSString
        let full = NSRange(location: 0, length: ns.length)
        let matches = Self.numericEntity.matches(in: text, range: full)
        guard !matches.isEmpty else { return text }

        var result = ""
        var cursor = 0
        for m in matches {
            result += ns.substring(with: NSRange(location: cursor, length: m.range.location - cursor))

            let isHex = m.range(at: 1).length > 0
            let digits = ns.substring(with: m.range(at: 2))
            if let value = UInt32(digits, radix: isHex ? 16 : 10), let scalar = Unicode.Scalar(value) {
                result.append(Character(scalar))
            } else {
                result += ns.substring(with: m.range)
            }
            cursor = m.range.location + m.range.length
        }
        result += ns.substring(from: cursor)
        return result
    }

    // MARK: - 正規表現 (Python版と同じパターン)

    private static let anyTag = try! NSRegularExpression(pattern: "<[a-zA-Z/!][^>]*>")
    private static let scriptOrStyle = try! NSRegularExpression(
        pattern: "<(script|style)\\b.*?</\\1>",
        options: [.dotMatchesLineSeparators, .caseInsensitive]
    )
    private static let whitespaceRuns = try! NSRegularExpression(pattern: "\\s+")
    private static let numericEntity = try! NSRegularExpression(pattern: "&#(x)?([0-9A-Fa-f]{1,6});")
}
