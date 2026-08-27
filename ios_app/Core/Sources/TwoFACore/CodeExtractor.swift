import Foundation

/// 2段階認証コード抽出エンジン (Swift版)
///
/// アルゴリズムの正は shared/python/code_extractor.py。
/// 辞書は shared/rules.default.json (Resources/ の複製を読む)。
/// 両者が食い違っていないことは shared/testcases.json を回すテストで担保する。
///
/// 実装上の注意: NSRegularExpression は UTF-16 単位で位置を数えるため、
/// Python版の「文字数」とは絵文字などサロゲートペアを含む場合にずれる。
/// 距離ペナルティは10文字ごとに1点と粗いので実害は出ない想定だが、
/// コーパスに絵文字入りのケースを足すときはここを疑うこと。
public final class CodeExtractor {

    private let generic: CompiledGeneric
    private let rules: [Rule]

    // MARK: - 生成

    public init(rulesFile: RulesFileData, userRules: [Rule] = []) throws {
        self.generic = try CompiledGeneric(spec: rulesFile.spec)
        self.rules = userRules
    }

    /// 同梱の rules.default.json を読んで組み立てる
    public static func load(userRules: [Rule] = []) throws -> CodeExtractor {
        try CodeExtractor(rulesFile: RulesFileData.bundled(), userRules: userRules)
    }

    // MARK: - 公開API

    /// メールからコードを1つ取り出す。見つからなければ nil。
    ///
    /// 件名にコードが載る形式(「認証コード 552418」等)があるため、件名も本文につなげて走査する。
    public func extract(body: String, subject: String = "", sender: String = "") -> ExtractResult? {
        let combined = subject.isEmpty ? body : subject + "\n" + body
        let text = Normalizer.normalize(combined)
        guard !text.isEmpty else { return nil }

        if let hit = matchRules(text: text, subject: Normalizer.normalize(subject), sender: sender) {
            return hit
        }
        return matchGeneric(text: text)
    }

    // MARK: - 1段目: ユーザー定義ルール

    private func matchRules(text: String, subject: String, sender: String) -> ExtractResult? {
        let ns = text as NSString

        for rule in rules where rule.enabled {
            if !rule.senderMatch.isEmpty, !Self.contains(pattern: rule.senderMatch, in: sender) { continue }
            if !rule.subjectMatch.isEmpty, !Self.contains(pattern: rule.subjectMatch, in: subject) { continue }

            guard let regex = try? NSRegularExpression(pattern: rule.codePattern) else { continue }
            guard let match = regex.firstMatch(in: text, range: NSRange(location: 0, length: ns.length)) else { continue }
            guard rule.codeGroup < match.numberOfRanges else { continue }

            let range = match.range(at: rule.codeGroup)
            guard range.location != NSNotFound else { continue }

            let code = ns.substring(with: range).trimmingCharacters(in: .whitespaces)
            guard !code.isEmpty else { continue }

            return ExtractResult(
                code: code,
                source: .rule,
                score: 100,
                ruleId: rule.id,
                ruleName: rule.name.isEmpty ? rule.id : rule.name
            )
        }
        return nil
    }

    // MARK: - 2段目: 汎用検出

    private func matchGeneric(text: String) -> ExtractResult? {
        let ns = text as NSString
        let full = NSRange(location: 0, length: ns.length)
        let deadZones = self.deadZones(text: text, full: full)

        // (スコア, 出現位置, コード)。同点のときは後に出てきた方を採る
        var best: (score: Int, start: Int, code: String)?

        for keyword in generic.keywords {
            keyword.regex.enumerateMatches(in: text, range: full) { match, _, _ in
                guard let match else { return }
                let keywordStart = match.range.location
                let keywordEnd = match.range.location + match.range.length

                let windows: [(start: Int, end: Int, isAfter: Bool)] = [
                    (keywordEnd, min(ns.length, keywordEnd + generic.windowAfter), true),
                    (max(0, keywordStart - generic.windowBefore), keywordStart, false),
                ]

                for window in windows where window.start < window.end {
                    let windowRange = NSRange(location: window.start, length: window.end - window.start)

                    for candidate in generic.candidates {
                        // 範囲外を後読みで覗かせない (Python版が部分文字列に対して
                        // 正規表現をかけているのと挙動を揃えるため、既定の不透明境界のまま使う)
                        candidate.regex.enumerateMatches(in: text, range: windowRange) { candidateMatch, _, _ in
                            guard let candidateMatch, candidateMatch.numberOfRanges > 1 else { return }
                            let group = candidateMatch.range(at: 1)
                            guard group.location != NSNotFound, group.length > 0 else { return }

                            let code = ns.substring(with: group)
                            guard candidate.satisfies(code) else { return }
                            guard !Self.overlaps(deadZones, group) else { return }

                            let start = group.location
                            let end = group.location + group.length
                            let distance = window.isAfter ? (start - keywordEnd) : (keywordStart - end)

                            var score = keyword.weight + candidate.weight
                            score -= max(0, distance) / generic.distancePenaltyPerChars
                            if !window.isAfter {
                                // コードがキーワードより前にある形式はやや弱い根拠
                                score -= 2
                            }
                            if let previous = Self.lastNonSpaceCharacter(ns, before: start),
                               generic.prefixChars.contains(previous) {
                                score += generic.prefixBonus
                            }

                            if best == nil || (score, start) > (best!.score, best!.start) {
                                best = (score, start, code)
                            }
                        }
                    }
                }
            }
        }

        guard let best, best.score >= generic.minScore else { return nil }
        return ExtractResult(code: best.code, source: .generic, score: best.score)
    }

    // MARK: - 補助

    /// コードとみなしてはいけない範囲(URL・金額・日付・注文番号など)を集めてマージする
    private func deadZones(text: String, full: NSRange) -> [NSRange] {
        var spans: [NSRange] = []
        for reject in generic.rejectSpans {
            for match in reject.regex.matches(in: text, range: full) {
                spans.append(match.range)
            }
        }
        return Self.merge(spans)
    }

    static func merge(_ spans: [NSRange]) -> [NSRange] {
        guard !spans.isEmpty else { return [] }
        let sorted = spans.sorted { $0.location < $1.location }
        var merged: [NSRange] = [sorted[0]]
        for span in sorted.dropFirst() {
            let last = merged[merged.count - 1]
            let lastEnd = last.location + last.length
            if span.location <= lastEnd {
                let newEnd = max(lastEnd, span.location + span.length)
                merged[merged.count - 1] = NSRange(location: last.location, length: newEnd - last.location)
            } else {
                merged.append(span)
            }
        }
        return merged
    }

    static func overlaps(_ spans: [NSRange], _ range: NSRange) -> Bool {
        let start = range.location
        let end = range.location + range.length
        for span in spans {
            let spanEnd = span.location + span.length
            if start < spanEnd && span.location < end { return true }
        }
        return false
    }

    /// Python版の `text[:start].rstrip()[-1]` に相当
    static func lastNonSpaceCharacter(_ ns: NSString, before index: Int) -> String? {
        var i = index - 1
        while i >= 0 {
            let ch = ns.substring(with: NSRange(location: i, length: 1))
            if ch.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                i -= 1
                continue
            }
            return ch
        }
        return nil
    }

    private static func contains(pattern: String, in text: String) -> Bool {
        guard let regex = try? NSRegularExpression(pattern: pattern) else { return false }
        let ns = text as NSString
        return regex.firstMatch(in: text, range: NSRange(location: 0, length: ns.length)) != nil
    }
}

// MARK: - 辞書の読み込みとコンパイル

/// rules.default.json の中身
public struct RulesFileData {
    let spec: GenericSpec

    public init(data: Data) throws {
        self.spec = try JSONDecoder().decode(RulesFile.self, from: data).generic
    }

    /// パッケージに同梱された rules.default.json
    public static func bundled() throws -> RulesFileData {
        guard let url = Bundle.module.url(forResource: "rules.default", withExtension: "json") else {
            throw ExtractorError.rulesNotBundled
        }
        return try RulesFileData(data: Data(contentsOf: url))
    }
}

public enum ExtractorError: Error, CustomStringConvertible {
    case rulesNotBundled
    case invalidPattern(String)

    public var description: String {
        switch self {
        case .rulesNotBundled:
            return "rules.default.json がバンドルに含まれていません。"
                + "`python scripts/sync_shared.py` を実行してください。"
        case .invalidPattern(let pattern):
            return "正規表現が不正です: \(pattern)"
        }
    }
}

struct CompiledGeneric {
    struct Keyword {
        let regex: NSRegularExpression
        let weight: Int
    }

    struct Candidate {
        let id: String
        let regex: NSRegularExpression
        let weight: Int
        let requireDigit: Bool
        let requireLetter: Bool
        let requireSymbol: Bool

        func satisfies(_ code: String) -> Bool {
            if requireDigit, !code.contains(where: { $0.isNumber }) { return false }
            if requireLetter, !code.contains(where: { $0.isLetter }) { return false }
            if requireSymbol, code.allSatisfy({ $0.isLetter || $0.isNumber }) { return false }
            return true
        }
    }

    struct Reject {
        let id: String
        let regex: NSRegularExpression
    }

    let windowAfter: Int
    let windowBefore: Int
    let distancePenaltyPerChars: Int
    let minScore: Int
    let prefixBonus: Int
    let prefixChars: Set<String>
    let keywords: [Keyword]
    let candidates: [Candidate]
    let rejectSpans: [Reject]

    init(spec: GenericSpec) throws {
        windowAfter = spec.windowAfter
        windowBefore = spec.windowBefore
        distancePenaltyPerChars = max(1, spec.distancePenaltyPerChars)
        minScore = spec.minScore
        prefixBonus = spec.prefixBonus
        prefixChars = Set(spec.prefixChars)

        keywords = try spec.keywords.map {
            Keyword(regex: try Self.compile($0.regex), weight: $0.weight)
        }
        candidates = try spec.candidates.map {
            Candidate(
                id: $0.id,
                regex: try Self.compile($0.regex),
                weight: $0.weight,
                requireDigit: $0.requireDigit ?? false,
                requireLetter: $0.requireLetter ?? false,
                requireSymbol: $0.requireSymbol ?? false
            )
        }
        rejectSpans = try spec.rejectSpans.map {
            Reject(id: $0.id, regex: try Self.compile($0.regex))
        }
    }

    /// 辞書の正規表現は先頭に `(?i)` が付くことがある。ICU(NSRegularExpression)は
    /// インラインフラグに対応しているのでそのまま渡せる。
    /// (JSへ移植するときだけは剥がして RegExp のフラグに変換する必要がある。
    ///  shared/README.md の「移植時のルール」を参照)
    private static func compile(_ pattern: String) throws -> NSRegularExpression {
        do {
            return try NSRegularExpression(pattern: pattern)
        } catch {
            throw ExtractorError.invalidPattern(pattern)
        }
    }
}
