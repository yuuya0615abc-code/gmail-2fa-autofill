import SwiftUI
import TwoFACore

/// 現時点では「抽出テスト」だけの雛形。
/// Gmail(IMAP)接続・Safari拡張への受け渡し・設定画面はこの先で足す。
///
/// この画面の目的は、共通エンジン(TwoFACore)がアプリ本体から
/// 呼べていることをビルドと実機で確認できるようにすること。
/// Android版の「抽出テスト」欄と同じ役割。
struct ContentView: View {

    @State private var input: String = "認証コードは 123456 です。"
    @State private var result: ExtractResult?
    @State private var errorMessage: String?

    private let extractor: CodeExtractor? = try? CodeExtractor.load()

    var body: some View {
        NavigationStack {
            Form {
                Section("メール本文を貼り付け") {
                    TextEditor(text: $input)
                        .frame(minHeight: 140)
                        .font(.body.monospaced())
                }

                Section {
                    Button("コードを抽出") { runExtraction() }
                        .disabled(extractor == nil)
                }

                Section("結果") {
                    if let errorMessage {
                        Text(errorMessage)
                            .foregroundStyle(.red)
                    } else if let result {
                        LabeledContent("コード") {
                            Text(result.code)
                                .font(.title2.monospaced().bold())
                                .textSelection(.enabled)
                        }
                        LabeledContent("方式", value: result.source == .rule ? "サイト別ルール" : "汎用検出")
                        LabeledContent("スコア", value: String(result.score))
                    } else {
                        Text("まだ抽出していません")
                            .foregroundStyle(.secondary)
                    }
                }
            }
            .navigationTitle("2段階認証 自動入力")
        }
    }

    private func runExtraction() {
        guard let extractor else {
            errorMessage = "抽出エンジンを読み込めませんでした"
            return
        }
        errorMessage = nil
        result = extractor.extract(body: input)
        if result == nil {
            errorMessage = "コードを検出できませんでした"
        }
    }
}

#Preview {
    ContentView()
}
