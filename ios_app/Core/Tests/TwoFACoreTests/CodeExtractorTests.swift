import XCTest
@testable import TwoFACore

/// 共通テストコーパス (shared/testcases.json) を Swift実装で回す。
/// Python版 (shared/python/test_code_extractor.py) と**同じ結果**になることが目的。
/// 片方だけ直して挙動がずれる事故を防ぐため、パターンを足すときは
/// 必ず shared/testcases.json にケースを足してから両実装を直すこと。
final class CodeExtractorTests: XCTestCase {

    // MARK: - コーパスのモデル

    struct Corpus: Decodable {
        struct GenericCases: Decodable {
            let positive: [GenericCase]
            let negative: [GenericCase]
        }

        struct GenericCase: Decodable {
            let id: String
            let subject: String
            let body: String
            let expected: String?
        }

        struct RuleCase: Decodable {
            let id: String
            let rule: Rule
            let sender: String
            let subject: String
            let body: String
            let expected: String
            let expectedSource: String
        }

        let generic: GenericCases
        let rules: [RuleCase]
    }

    private static func loadCorpus() throws -> Corpus {
        guard let url = Bundle.module.url(forResource: "testcases", withExtension: "json") else {
            throw XCTSkip(
                "testcases.json がバンドルされていません。`python scripts/sync_shared.py` を実行してください。"
            )
        }
        return try JSONDecoder().decode(Corpus.self, from: Data(contentsOf: url))
    }

    // MARK: - 汎用検出

    func testGenericPositive() throws {
        let extractor = try CodeExtractor.load()
        let corpus = try Self.loadCorpus()

        XCTAssertFalse(corpus.generic.positive.isEmpty, "コーパスが空。同期に失敗している")

        for testCase in corpus.generic.positive {
            let result = extractor.extract(body: testCase.body, subject: testCase.subject)
            XCTAssertNotNil(result, "\(testCase.id): 検出できなかった")
            XCTAssertEqual(testCase.expected, result?.code, "\(testCase.id)")
            XCTAssertEqual(.generic, result?.source, "\(testCase.id)")
        }
    }

    /// コードではないもの(注文番号・金額・日付・電話番号・ポイント残高等)を拾わない
    func testGenericNegative() throws {
        let extractor = try CodeExtractor.load()
        let corpus = try Self.loadCorpus()

        for testCase in corpus.generic.negative {
            let result = extractor.extract(body: testCase.body, subject: testCase.subject)
            XCTAssertNil(result, "\(testCase.id): 誤検出 -> \(result?.code ?? "")")
        }
    }

    // MARK: - ユーザー定義ルール

    func testUserRules() throws {
        let corpus = try Self.loadCorpus()

        for testCase in corpus.rules {
            let extractor = try CodeExtractor.load(userRules: [testCase.rule])
            let result = extractor.extract(
                body: testCase.body,
                subject: testCase.subject,
                sender: testCase.sender
            )
            XCTAssertNotNil(result, "\(testCase.id)")
            XCTAssertEqual(testCase.expected, result?.code, "\(testCase.id)")
            XCTAssertEqual(testCase.expectedSource, result?.source.rawValue, "\(testCase.id)")
        }
    }

    // MARK: - 正規化

    func testNormalizeStripsHTMLAndFullwidth() {
        XCTAssertEqual(
            "認証コード 123456",
            Normalizer.normalize("<p>認証コード</p>\n<b>１２３４５６</b>")
        )
    }

    func testNormalizeRemovesScript() {
        let normalized = Normalizer.normalize("<script>var x='999999';</script><p>認証コード 111222</p>")
        XCTAssertFalse(normalized.contains("999999"))
        XCTAssertTrue(normalized.contains("111222"))
    }

    func testNormalizeUnescapesEntities() {
        XCTAssertEqual("A&B", Normalizer.normalize("A&amp;B"))
        XCTAssertEqual("認証コード 123456", Normalizer.normalize("認証コード&nbsp;123456"))
    }

    // MARK: - 補助関数

    func testMergeSpans() {
        let merged = CodeExtractor.merge([
            NSRange(location: 10, length: 5),
            NSRange(location: 0, length: 3),
            NSRange(location: 12, length: 6),
        ])
        XCTAssertEqual(2, merged.count)
        XCTAssertEqual(NSRange(location: 0, length: 3), merged[0])
        XCTAssertEqual(NSRange(location: 10, length: 8), merged[1])
    }

    func testOverlaps() {
        let spans = [NSRange(location: 10, length: 5)]
        XCTAssertTrue(CodeExtractor.overlaps(spans, NSRange(location: 12, length: 1)))
        XCTAssertTrue(CodeExtractor.overlaps(spans, NSRange(location: 8, length: 4)))
        XCTAssertFalse(CodeExtractor.overlaps(spans, NSRange(location: 15, length: 3)))
        XCTAssertFalse(CodeExtractor.overlaps(spans, NSRange(location: 5, length: 5)))
    }
}
