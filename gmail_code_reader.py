"""
gmail_code_reader.py

【目的】
Gmailに届いた2段階認証コードのメールを検索し、コード部分を抽出するスクリプト。
単体で実行すると、設定した全サービスの最新コードを画面に表示する(動作確認用)。

抽出ロジックは shared/python/code_extractor.py の共通エンジンに委ねている。
PC版・Androidアプリ・iOSアプリ・ブラウザ拡張で同じ挙動になるようにするため、
このファイルには正規表現を書かないこと(辞書は shared/rules.default.json)。

【対象サービスの設定】
config.example.json を config.json にコピーして編集する。
サイト固有の設定を書かなくても、"auto" サービス(汎用検出)が最近のメールから
コードを探すので、まずはそちらで足りるか試すとよい。

【事前準備(初回のみ)】
1. Google Cloud Console (https://console.cloud.google.com/) にアクセス
2. 新しいプロジェクトを作成(例: "gmail-2fa-helper")
3. 左メニュー「APIとサービス」→「ライブラリ」→ "Gmail API" を検索して有効化
4. 「APIとサービス」→「認証情報」→「認証情報を作成」→「OAuthクライアントID」
   - アプリケーションの種類: 「デスクトップアプリ」を選択
   - 作成後、JSONをダウンロードし、このファイルと同じフォルダに
     "credentials.json" という名前で保存する
5. 必要なライブラリをインストール:
   pip install google-auth-oauthlib google-api-python-client

【実行方法】
   python gmail_code_reader.py

   初回実行時はブラウザが開き、Googleアカウントでログイン・権限許可を求められる。
   許可すると token.json が自動生成され、以降はブラウザ操作なしで動作する。

【費用について】
   Gmail API の利用自体は無料(個人利用の規模なら無料の割当量で足りる)。
   ただし gmail.readonly は Google の「制限付きスコープ」であり、
   アプリを一般公開する場合は年次のセキュリティ評価(CASA)が必要になり
   費用が発生する。自分だけ/身内だけで使う分は審査免除の対象。
   条件は変わるため、着手時点で Google の最新のポリシーを確認すること。

【重要:セキュリティ】
- credentials.json / token.json / config.json は機密情報を含むため、
  Gitリポジトリ等に絶対にコミットしないこと(.gitignore で除外済み)。
- スコープは "gmail.readonly" (読み取り専用)のみを要求している。
  メールの削除・送信は一切行えない設計。
"""

import base64
import json
import os
import sys
from dataclasses import dataclass
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "shared", "python"))
from code_extractor import CodeExtractor, Rule  # noqa: E402

# 読み取り専用スコープのみ。送信・削除権限は要求しない。
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

CREDENTIALS_FILE = "credentials.json"
TOKEN_FILE = "token.json"
CONFIG_FILE = "config.json"
CONFIG_EXAMPLE_FILE = "config.example.json"

# サイト固有の設定なしで最近のメールから探す、常に使えるサービスキー
AUTO_KEY = "auto"
AUTO_QUERY = "newer_than:1d"

# 1回の問い合わせで本文を確認するメール数(新しい順)
MAX_MESSAGES = 5


@dataclass
class ServiceConfig:
    """対象サービスごとの検索・抽出設定"""
    key: str                    # 拡張機能側のURLパスと対応させるキー(例: system1)
    name: str                   # 表示用のサービス名
    sender_email: str = ""      # 認証コードメールの送信元。空ならすべてのメールが対象
    code_pattern: str = ""      # コードを抜き出す正規表現。空なら汎用検出に任せる
    subject_match: str = ""     # 件名の絞り込み(正規表現)。省略可
    code_group: int = 1         # code_pattern のどのグループがコードか
    query: str = ""             # Gmail検索クエリを直接指定したい場合

    def gmail_query(self) -> str:
        if self.query:
            return self.query
        if self.sender_email:
            return f"from:{self.sender_email}"
        return AUTO_QUERY

    def as_rule(self) -> Optional[Rule]:
        """このサービス設定を共通エンジンのルールに変換する。
        code_pattern がなければ None (= 汎用検出に任せる)。"""
        if not self.code_pattern:
            return None
        return Rule(
            id=self.key,
            name=self.name,
            code_pattern=self.code_pattern,
            subject_match=self.subject_match,
            code_group=self.code_group,
            # 送信元での絞り込みはGmail検索クエリ側で済ませているため、
            # ルール側では再チェックしない(From ヘッダの表記ゆれで取りこぼすのを避ける)
            sender_match="",
        )


def load_service_configs() -> dict:
    """config.json を読み込み、{キー: ServiceConfig} の辞書を返す。

    新形式(rules)と旧形式(services)の両方を受け付ける。
    どちらも無くても、汎用検出の "auto" は必ず使える。
    """
    configs = {
        AUTO_KEY: ServiceConfig(
            key=AUTO_KEY,
            name="汎用検出(直近のメールから自動判別)",
            query=AUTO_QUERY,
        )
    }

    if not os.path.exists(CONFIG_FILE):
        print(
            f"注意: {CONFIG_FILE} が見つかりません。汎用検出のみで動作します。\n"
            f"サイト固有の設定を追加したい場合は {CONFIG_EXAMPLE_FILE} を "
            f"{CONFIG_FILE} という名前でコピーして編集してください。",
            file=sys.stderr,
        )
        return configs

    with open(CONFIG_FILE, encoding="utf-8") as f:
        data = json.load(f)

    # 新形式: rules 配列 (shared/rules.schema.json に準拠)
    for entry in data.get("rules", []):
        if not entry.get("enabled", True):
            continue
        key = entry["id"]
        configs[key] = ServiceConfig(
            key=key,
            name=entry.get("name", key),
            sender_email=entry.get("senderMatch", ""),
            code_pattern=entry.get("codePattern", ""),
            subject_match=entry.get("subjectMatch", ""),
            code_group=int(entry.get("codeGroup", 1)),
            query=entry.get("gmailQuery", ""),
        )

    # 旧形式: services オブジェクト (既存の config.json をそのまま使えるように残す)
    for key, entry in data.get("services", {}).items():
        configs[key] = ServiceConfig(
            key=key,
            name=entry["name"],
            sender_email=entry.get("sender_email", ""),
            code_pattern=entry.get("code_pattern", ""),
        )

    return configs


def get_gmail_service():
    """Gmail APIサービスオブジェクトを取得(OAuth認証込み)"""
    creds: Optional[Credentials] = None

    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_FILE):
                print(
                    f"エラー: {CREDENTIALS_FILE} が見つかりません。"
                    "スクリプト冒頭のコメントを参照して準備してください。",
                    file=sys.stderr,
                )
                sys.exit(1)
            flow = InstalledAppFlow.from_client_secrets_file(
                CREDENTIALS_FILE, SCOPES
            )
            creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    return build("gmail", "v1", credentials=creds)


def get_message(service, msg_id: str):
    """メッセージの (件名, 送信元, 本文) を取得する。

    本文は text/plain を優先し、無ければ text/html を使う
    (HTMLタグは共通エンジンの normalize が落とす)。
    """
    msg = service.users().messages().get(
        userId="me", id=msg_id, format="full"
    ).execute()

    payload = msg["payload"]

    headers = {
        h.get("name", "").lower(): h.get("value", "")
        for h in payload.get("headers", [])
    }
    subject = headers.get("subject", "")
    sender = headers.get("from", "")

    plain_parts = []
    html_parts = []

    def walk(part):
        if "parts" in part:
            for child in part["parts"]:
                walk(child)
            return
        mime_type = part.get("mimeType", "")
        body_data = part.get("body", {}).get("data")
        if not body_data:
            return
        decoded = base64.urlsafe_b64decode(body_data).decode("utf-8", errors="ignore")
        if mime_type == "text/plain":
            plain_parts.append(decoded)
        elif mime_type == "text/html":
            html_parts.append(decoded)

    walk(payload)

    body = "\n".join(plain_parts) if plain_parts else "\n".join(html_parts)
    return subject, sender, body


def find_latest_code(service, config: ServiceConfig) -> Optional[str]:
    """指定サービスからの最新メールを検索し、コードを抽出する"""
    result = find_latest_result(service, config)
    return result.code if result else None


def find_latest_result(service, config: ServiceConfig):
    """find_latest_code の詳細版。どの方式で当たったか(rule/generic)も返す。"""
    rule = config.as_rule()
    extractor = CodeExtractor.load([rule] if rule else None)

    results = (
        service.users()
        .messages()
        .list(userId="me", q=config.gmail_query(), maxResults=MAX_MESSAGES)
        .execute()
    )
    messages = results.get("messages", [])
    if not messages:
        return None

    # Gmail検索結果は新しい順
    for msg_ref in messages:
        subject, sender, body = get_message(service, msg_ref["id"])
        hit = extractor.extract(body, subject=subject, sender=sender)
        if hit is not None:
            return hit

    return None


def main():
    configs = load_service_configs()

    print("Gmail APIに接続中...")
    service = get_gmail_service()
    print("接続成功。対象サービスのコードを検索します。\n")

    for config in configs.values():
        print(f"--- {config.name} ({config.key}) ---")
        print(f"  検索クエリ: {config.gmail_query()}")
        result = find_latest_result(service, config)
        if result:
            method = "サイト別ルール" if result.source == "rule" else "汎用検出"
            print(f"  検出したコード: {result.code}  (方式: {method}, スコア: {result.score})")
        else:
            print("  該当するメールが見つかりませんでした。")
        print()


if __name__ == "__main__":
    main()
