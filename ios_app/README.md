# ios_app — iOS版

Windows上で開発し、ビルドと検証は GitHub Actions の macOSランナーで行う構成。
**Mac実機は不要**（ただし実機デバッグはできないので、その分CIのログが頼りになる）。

## なぜこの構成なのか

Android版の作り（Gmail通知の読み取り + AccessibilityServiceでの入力）は
iOSにはどちらも存在しないため、設計を作り直している。

| やりたいこと | iOSでの手段 |
|---|---|
| コードの取得 | アプリ自身が **IMAP** でGmailを読む（通知は読めない） |
| **サイトへの自動入力** | **Safari Web Extension**。認証コード欄が `type="password"` でも DOM を直接触れる |
| 対応サイトでの補助 | AutoFillワンタイムコード（iOS 18+、`autocomplete="one-time-code"` の欄のみ） |
| どこでも使える保険 | 本体アプリでコピー → 貼り付け |

カスタムキーボードは**使えない**。iOSはセキュアフィールド（`type="password"`）で
標準キーボードに強制的に戻すため、対象の欄では表示すらされない。

## 構成

```
ios_app/
├── project.yml          … XcodeGen のプロジェクト定義（.xcodeproj はGit管理しない）
├── Core/                … ロジックだけのSwiftパッケージ。`swift test` 単体で検証できる
│   ├── Sources/TwoFACore/
│   │   ├── CodeExtractor.swift   … shared/python/code_extractor.py のSwift移植
│   │   ├── Normalizer.swift      … HTML除去・NFKC・空白畳み
│   │   ├── Rules.swift           … shared/rules.schema.json に対応するモデル
│   │   └── Resources/            … ★自動生成（scripts/sync_shared.py）
│   └── Tests/TwoFACoreTests/     … shared/testcases.json を回す
├── App/                 … 本体アプリ（現状は抽出テスト画面だけの雛形）
└── SafariExtension/     … Safari Web Extension（現状は疎通確認だけの雛形）
```

`Resources/` 配下のJSONは `shared/` からの複製です。**直接編集しないこと。**
`shared/` を直したら次を実行し、生成された差分もコミットします:

```bash
python scripts/sync_shared.py
```

CI が `--check` で食い違いを検出します。

## ローカルで触るとき（Macがある場合のみ）

```bash
brew install xcodegen
xcodegen generate --spec ios_app/project.yml --project ios_app
open ios_app/TwoFAAutofill.xcodeproj
```

Windowsからは `.swift` / `.yml` / `.json` をテキストとして編集し、
pushしてCIの結果を見る流れになります。

## 費用

| 項目 | 費用 | 発生する条件 |
|---|---|---|
| GitHub Actions（macOSランナー含む） | **無料** | publicリポジトリである限り。**privateにするとmacOSは10倍消費**で課金対象 |
| シミュレータ向けビルド・テスト | **無料** | 署名不要なのでApple Developer Program も不要 |
| Apple Developer Program | **$99/年** | TestFlight配布・App Store申請を始める段階で必要 |
| Gmail接続（IMAP + アプリパスワード） | **無料** | Google の審査自体が不要 |

料金体系は変わります。着手時点で最新の条件を確認してください。

## この先の順番

1. Safari拡張に**汎用コード入力欄ディテクタ**を載せる（PC版 `content_common.js` の移植）
2. IMAP接続とKeychain保存（App Group経由で拡張へ受け渡し）
3. AutoFillワンタイムコード拡張（iOS 18+）
4. Apple Developer Program 加入 → TestFlight配布をCIから自動化
