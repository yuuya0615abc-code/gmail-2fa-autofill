import Foundation

// shared/rules.schema.json / shared/rules.default.json と対応するモデル。
// JSONのキー名は共通仕様なので、勝手に変えないこと。

/// 利用者が定義するサイト別ルール
public struct Rule: Decodable, Equatable, Sendable {
    public let id: String
    public let name: String
    public let enabled: Bool
    public let senderMatch: String
    public let subjectMatch: String
    public let codePattern: String
    public let codeGroup: Int
    public let ttlSeconds: Int
    public let siteUrlMatch: String

    public init(
        id: String,
        codePattern: String,
        name: String = "",
        enabled: Bool = true,
        senderMatch: String = "",
        subjectMatch: String = "",
        codeGroup: Int = 1,
        ttlSeconds: Int = 300,
        siteUrlMatch: String = ""
    ) {
        self.id = id
        self.codePattern = codePattern
        self.name = name
        self.enabled = enabled
        self.senderMatch = senderMatch
        self.subjectMatch = subjectMatch
        self.codeGroup = codeGroup
        self.ttlSeconds = ttlSeconds
        self.siteUrlMatch = siteUrlMatch
    }

    // 省略可能なキーに既定値を入れるため、自動生成のデコードは使わない
    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decode(String.self, forKey: .id)
        codePattern = try c.decode(String.self, forKey: .codePattern)
        name = try c.decodeIfPresent(String.self, forKey: .name) ?? ""
        enabled = try c.decodeIfPresent(Bool.self, forKey: .enabled) ?? true
        senderMatch = try c.decodeIfPresent(String.self, forKey: .senderMatch) ?? ""
        subjectMatch = try c.decodeIfPresent(String.self, forKey: .subjectMatch) ?? ""
        codeGroup = try c.decodeIfPresent(Int.self, forKey: .codeGroup) ?? 1
        ttlSeconds = try c.decodeIfPresent(Int.self, forKey: .ttlSeconds) ?? 300
        siteUrlMatch = try c.decodeIfPresent(String.self, forKey: .siteUrlMatch) ?? ""
    }

    private enum CodingKeys: String, CodingKey {
        case id, name, enabled, senderMatch, subjectMatch, codePattern, codeGroup, ttlSeconds, siteUrlMatch
    }
}

/// 抽出結果
public struct ExtractResult: Equatable, Sendable {
    public enum Source: String, Sendable {
        /// 利用者が定義したサイト別ルールで当たった
        case rule
        /// 辞書ベースの汎用検出で当たった
        case generic
    }

    public let code: String
    public let source: Source
    public let score: Int
    public let ruleId: String
    public let ruleName: String

    public init(code: String, source: Source, score: Int, ruleId: String = "", ruleName: String = "") {
        self.code = code
        self.source = source
        self.score = score
        self.ruleId = ruleId
        self.ruleName = ruleName
    }
}

// MARK: - rules.default.json

struct RulesFile: Decodable {
    let generic: GenericSpec
}

struct GenericSpec: Decodable {
    let windowAfter: Int
    let windowBefore: Int
    let distancePenaltyPerChars: Int
    let minScore: Int
    let prefixBonus: Int
    let prefixChars: [String]
    let keywords: [KeywordSpec]
    let candidates: [CandidateSpec]
    let rejectSpans: [RejectSpec]
}

struct KeywordSpec: Decodable {
    let regex: String
    let weight: Int
}

struct CandidateSpec: Decodable {
    let id: String
    let regex: String
    let weight: Int
    let requireDigit: Bool?
    let requireLetter: Bool?
    let requireSymbol: Bool?
}

struct RejectSpec: Decodable {
    let id: String
    let regex: String
}
