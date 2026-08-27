# gmail-2fa-autofill

Gmailに届く2段階認証(2FA)コードのメールを自動で読み取り、対象サイトの
ログイン画面の「認証コード入力欄」に自動入力するツールです。
毎回メールを開いてコードを手で写す手間をなくします。

**設定を書かなくても動くのが既定です。** 共通の抽出エンジンが
「認証コード」「ワンタイムパスワード」「verification code」などのキーワード周辺を
スコアリングしてコードを拾い、注文番号・金額・日付・電話番号・ポイント残高などは
除外します。汎用検出が外すサイトだけ、`config.json` にルールを1件足します。

## 仕組み

```
[Gmail] --(APIで読み取り)--> [ローカルサーバー(Python)] <--(問い合わせ)-- [ブラウザ拡張機能] --(自動入力)--> [対象サイト]
```

1. **ローカルサーバー (server_app.py)**
   - PCの裏で常駐し、Gmail APIで認証コードメールを読み取る
   - `http://127.0.0.1:8765/code/<サービスキー>` にアクセスするとコードをJSONで返す
2. **ブラウザ拡張機能 (chrome_extension/)**
   - 対象サイトの2段階認証ページを検知し、ローカルサーバーにコードを問い合わせて自動入力
   - 入力後にログインボタンも自動クリック(上限3回。誤コード連打によるロックを防止)
   - Chrome / Microsoft Edge (Chromium) で動作

## セットアップ

### 1. Google Cloud側の準備(初回のみ)

1. https://console.cloud.google.com/ にアクセス(個人のGoogleアカウントでOK)
2. 新規プロジェクトを作成
3. 「APIとサービス」→「ライブラリ」で **Gmail API** を検索し、有効化
4. 「APIとサービス」→「認証情報」→「認証情報を作成」→ **OAuthクライアントID**
   - アプリの種類: **デスクトップアプリ**
   - OAuth同意画面の設定を求められた場合は「外部」「テスト」で自分のアカウントを
     テストユーザーに追加すればOK(公開審査は不要)
5. 作成後にJSONをダウンロードし、`credentials.json` という名前で
   このリポジトリのルートに置く

### 2. Pythonライブラリのインストール

```
pip install google-auth-oauthlib google-api-python-client
```

### 3. 対象サービスの設定(多くの場合は不要)

まずは**何も設定せずに** 次の手順4を実行してください。`auto`(汎用検出)が
直近24時間のメールからコードを探します。これで取れるなら設定は不要です。

汎用検出が外すサイトだけ、`config.example.json` を `config.json` にコピーして
`rules` に1件足します:

```json
{
  "rules": [
    {
      "id": "my-portal",
      "name": "表示用のサービス名",
      "senderMatch": "noreply@example\\.com",
      "codePattern": "認証コードは[「\"](.+?)[」\"]です",
      "codeGroup": 1,
      "ttlSeconds": 300
    }
  ]
}
```

- 全項目の意味は `shared/rules.schema.json` を参照
- `id` は拡張機能側の `serviceName` と対応します
- 旧形式(`services`)の `config.json` もそのまま読み込めます

正規表現を書くときは `shared/README.md` の「移植時のルール」に従ってください
(`\d` を使わない等)。同じパターンを Android/iOS 版でも使うためです。

### 4. 動作確認(コード抽出)

```
python gmail_code_reader.py
```

初回はブラウザが開くので、自分のGoogleアカウントでログイン・許可してください
(`token.json` が自動生成され、以降はブラウザ操作なしで動作します)。
設定した各サービスについて、最新メールからコードが表示されれば成功です。

### 5. ローカルサーバーの起動

```
python server_app.py
```

`Serving on http://127.0.0.1:8765` と表示されれば起動成功。
ブラウザで `http://127.0.0.1:8765/code/auto` を開き、
`{"success": true, "code": "..."}` が返ることを確認してください。

PC起動時に自動起動したい場合は、`start_server_hidden.vbs` のショートカットを
スタートアップフォルダ(Win+R → `shell:startup`)に置きます(Windowsのみ)。

### 6. 拡張機能の設定とインストール

対象サイトに合わせて編集します:

1. `chrome_extension/manifest.json` — `site1.example.com` などのプレースホルダを
   実際の対象サイトのドメインに書き換える(`host_permissions` と `content_scripts` の両方)
2. `chrome_extension/content_site1.js` — **`codeInputSelector` は省略できます。**
   空にすると汎用ディテクタ(`field_detector.js`)が認証コード欄を推定します。
   まず空で試し、外すサイトだけ実サイトのセレクタを書いてください。

汎用ディテクタは `autocomplete="one-time-code"` / `inputmode="numeric"` /
name・id・placeholder・ラベルの語 / `maxlength` などから採点し、
パスワード欄・ユーザー名欄・検索欄・カードのCVV・クーポンコード欄などは
落とします。判定の詳細と既知の制限は `shared/README.md` を参照してください。

その後、ブラウザにインストールします:

1. `chrome://extensions`(Edgeは `edge://extensions`)を開く
2. 「デベロッパーモード」をON
3. 「パッケージ化されていない拡張機能を読み込む」→ `chrome_extension` フォルダを選択
4. 拡張機能の詳細画面で、サイトアクセスの許可(127.0.0.1 と対象サイト)がONであることを確認

## 使い方

サーバーを起動した状態で対象サイトのログインを進めるだけです。
2段階認証ページに着くと、拡張機能が3秒間隔でコードの到着を待ち(最大10回)、
届き次第自動入力してログインボタンをクリックします。

動作の様子は F12 → Console の `[2段階認証自動入力]` ログで確認できます。

## トラブルシューティング

自動入力されないときは、上から順に確認してください:

1. **サーバーが動いているか** — ブラウザで `http://127.0.0.1:8765/code/auto` を開く。
   接続エラーならサーバーが止まっている
2. **拡張機能のサイトアクセス権限がONか** — 拡張機能を入れ直すとOFFにリセットされるので注意
3. **拡張機能の再読み込み + ページのF5リロード** — ファイルを編集したら両方必要
4. **F12コンソールのログ確認** — `認証コード欄が見つかりません` が出る場合は
   `codeInputSelector` が実サイトと合っていない。`ログインボタンが見つからず` が出る場合は
   `loginButtonSelectors` に実サイトのセレクタを追加する

## リポジトリ構成

```
shared/                 … 全実装(PC/Android/iOS/ブラウザ拡張)で共有する部分
  rules.default.json    … コード抽出の辞書。ここを直せば全プラットフォームに効く
  rules.schema.json     … config.json に書くサイト別ルールの形式
  testcases.json        … コード抽出のテストコーパス(言語非依存)
  python/               … コード抽出の参照実装とテスト
  field-rules.default.json … 認証コード入力欄を見分ける辞書
  field-testcases.json  … 入力欄判定のテストコーパス
  js/                   … 入力欄判定の実装とテスト(Chrome拡張とSafari拡張で共有)
scripts/sync_shared.py  … shared/ を各プラットフォームの置き場へ配る
gmail_code_reader.py    … Gmail接続 + 抽出エンジンの呼び出し
server_app.py           … ローカルサーバー(拡張機能への受け渡し)
chrome_extension/       … Chrome / Edge 拡張機能
ios_app/                … iOS版(詳細は ios_app/README.md)
```

パターンを直すときは、先に `shared/` のテストコーパスにケースを足してから
実装を直し、両方のテストを通すこと:

```bash
python shared/python/test_code_extractor.py
node shared/js/test_field_detector.js
python scripts/sync_shared.py
```

`chrome_extension/field_detector.js` と `field_rules.js` は `shared/` からの
**自動生成物**です。直接編集せず、`shared/` を直して同期してください。

## 費用について

**このツール自体は無料で、有料サービスを必須としません。** ただし、
使い方を広げる場合に課金が発生しうる箇所があります:

| 項目 | 費用 | 補足 |
|---|---|---|
| Gmail API(個人利用) | **無料** | 個人規模なら無料の割当量で足ります |
| Gmail API を**一般公開アプリ**で使う | **年額 $540 程度〜** | `gmail.readonly` は Google の「制限付きスコープ」で、公開アプリは年次のセキュリティ評価(CASA)が必要。**自分だけ/身内だけで使う分は審査免除**で無料 |
| IMAP + アプリパスワード方式 | **無料** | Google の審査自体が不要。ただし受信箱への権限が読み取り専用より広くなる点に注意 |
| ローカルサーバー | **無料** | 自分のPC内で動作。クラウド不要 |
| iOS版をApp Storeで配布する場合 | **$99/年** | Apple Developer Program。ビルドに macOS 環境も必要 |

料金体系は変わります。着手時点で各サービスの最新の条件を確認してください。

## セキュリティ設計と注意事項

- Gmailへの権限は**読み取り専用**(`gmail.readonly`)のみ。メールの削除・送信はできません
- ローカルサーバーは `127.0.0.1`(自分のPC内)からのみアクセス可能
- 拡張機能はパスワード欄には触れず、認証コード欄のみ自動入力します
- ログインボタンの自動クリックは**タブごとに3回まで**。誤ったコードの連打による
  アカウントロックを防ぎます(上限到達後は手動操作に切り替わります)
- `credentials.json` / `token.json` / `config.json` は機密情報です。
  `.gitignore` で除外済みですが、共有・アップロードしないでください

## 免責事項

- 本ツールの利用は自己責任でお願いします。対象サイトの利用規約で自動化が
  禁止されていないか、事前に確認してください
- 2段階認証の自動化は、その分セキュリティ上の保護を弱める行為でもあります。
  リスクを理解した上で、自分が管理するアカウントに対してのみ使用してください

## ライセンス

MIT License
