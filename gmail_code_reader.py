"""
gmail_code_reader.py

【目的】
Gmailに届いた2段階認証コードのメールを検索し、正規表現でコード部分を
抽出するスクリプト。単体で実行すると、設定した全サービスの最新コードを
画面に表示する(動作確認用)。

対象サービス(メールの送信元・コード抽出パターン)は config.json で設定する。
まず config.example.json を config.json にコピーし、自分の環境に合わせて
編集すること。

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

【重要:セキュリティ】
- credentials.json / token.json / config.json は機密情報を含むため、
  Gitリポジトリ等に絶対にコミットしないこと(.gitignore で除外済み)。
- スコープは "gmail.readonly" (読み取り専用)のみを要求している。
  メールの削除・送信は一切行えない設計。
"""

import base64
import json
import os
import re
import sys
from dataclasses import dataclass
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# 読み取り専用スコープのみ。送信・削除権限は要求しない。
SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

CREDENTIALS_FILE = "credentials.json"
TOKEN_FILE = "token.json"
CONFIG_FILE = "config.json"
CONFIG_EXAMPLE_FILE = "config.example.json"


@dataclass
class ServiceConfig:
    """対象サービスごとの検索・抽出設定"""
    key: str                   # URLパスやChrome拡張機能側と対応させるキー(例: "system1")
    name: str                  # 表示用のサービス名
    sender_email: str          # 認証コードメールの送信元アドレス
    code_pattern: str          # コードを抜き出す正規表現(group(1)がコード)


def load_service_configs() -> dict:
    """config.json を読み込み、{キー: ServiceConfig} の辞書を返す"""
    if not os.path.exists(CONFIG_FILE):
        print(
            f"エラー: {CONFIG_FILE} が見つかりません。\n"
            f"{CONFIG_EXAMPLE_FILE} を {CONFIG_FILE} という名前でコピーし、"
            "自分の環境に合わせて編集してください。",
            file=sys.stderr,
        )
        sys.exit(1)

    with open(CONFIG_FILE, encoding="utf-8") as f:
        data = json.load(f)

    configs = {}
    for key, entry in data.get("services", {}).items():
        configs[key] = ServiceConfig(
            key=key,
            name=entry["name"],
            sender_email=entry["sender_email"],
            code_pattern=entry["code_pattern"],
        )

    if not configs:
        print(
            f"エラー: {CONFIG_FILE} に services が1つも定義されていません。",
            file=sys.stderr,
        )
        sys.exit(1)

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


def get_message_body(service, msg_id: str) -> str:
    """メッセージ本文(text/plain優先)をデコードして取得"""
    msg = service.users().messages().get(
        userId="me", id=msg_id, format="full"
    ).execute()

    def extract_text(payload) -> str:
        if "parts" in payload:
            texts = []
            for part in payload["parts"]:
                texts.append(extract_text(part))
            return "\n".join(t for t in texts if t)
        else:
            mime_type = payload.get("mimeType", "")
            body_data = payload.get("body", {}).get("data")
            if body_data and mime_type in ("text/plain", "text/html"):
                decoded = base64.urlsafe_b64decode(body_data).decode(
                    "utf-8", errors="ignore"
                )
                return decoded
            return ""

    return extract_text(msg["payload"])


def find_latest_code(service, config: ServiceConfig) -> Optional[str]:
    """指定サービスからの最新メールを検索し、コードを抽出する"""
    query = f"from:{config.sender_email}"
    results = (
        service.users()
        .messages()
        .list(userId="me", q=query, maxResults=5)
        .execute()
    )
    messages = results.get("messages", [])

    if not messages:
        return None

    # 最新順(Gmail検索結果は新しい順)に本文を確認
    for msg_ref in messages:
        body = get_message_body(service, msg_ref["id"])
        match = re.search(config.code_pattern, body)
        if match:
            return match.group(1).strip()

    return None


def main():
    configs = load_service_configs()

    print("Gmail APIに接続中...")
    service = get_gmail_service()
    print("接続成功。対象サービスのコードを検索します。\n")

    for config in configs.values():
        print(f"--- {config.name} ({config.key}) ---")
        code = find_latest_code(service, config)
        if code:
            print(f"  検出したコード: {code}")
        else:
            print("  該当するメールが見つかりませんでした。")
        print()


if __name__ == "__main__":
    main()
