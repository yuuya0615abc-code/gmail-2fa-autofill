"""
server_app.py

【目的】
gmail_code_reader.py のロジックを「ローカルの簡易Webサーバー」として
常駐させるスクリプト。Chrome/Edge拡張機能がこのサーバーに問い合わせることで、
Gmail APIのOAuth設定を拡張機能側に持たせずにコードを取得できる。

【アクセス方法】
ブラウザや拡張機能から:
  http://127.0.0.1:8765/code/<サービスキー>

<サービスキー> は config.json の services のキー(例: system1)。

レスポンス例:
  {"success": true, "code": "605812"}
  {"success": false, "error": "該当するメールが見つかりませんでした"}

【事前準備】
gmail_code_reader.py と同じフォルダに以下を置いておくこと:
  - credentials.json (Google CloudのOAuthクライアント情報)
  - config.json      (config.example.json をコピーして編集)

【実行方法】
  python server_app.py

  実行すると「Serving on http://127.0.0.1:8765」のように表示され、
  ウィンドウを閉じるまでサーバーが起動し続ける。

【重要:セキュリティ】
- このサーバーは自分のPC内(127.0.0.1 = localhost)からのみアクセス可能。
  外部のネットワークからはアクセスできない設計。
- Gmailの読み取り専用権限のみを使用し、コードの値以外の情報は一切返さない。
"""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

# gmail_code_reader.py 内の関数・設定をそのまま再利用する
from gmail_code_reader import (
    load_service_configs,
    get_gmail_service,
    find_latest_code,
)

PORT = 8765

# config.json の services キー -> ServiceConfig の辞書
SERVICE_KEY_MAP = load_service_configs()

# Gmail APIサービスオブジェクトはサーバー起動時に一度だけ作成し、使い回す
_gmail_service = None


def get_cached_gmail_service():
    global _gmail_service
    if _gmail_service is None:
        _gmail_service = get_gmail_service()
    return _gmail_service


class CodeRequestHandler(BaseHTTPRequestHandler):
    def _send_json(self, status_code: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        # Chrome拡張機能からの呼び出しを許可
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        parts = parsed.path.strip("/").split("/")

        if len(parts) == 2 and parts[0] == "code":
            service_key = parts[1]
            config = SERVICE_KEY_MAP.get(service_key)

            if not config:
                self._send_json(
                    404,
                    {"success": False, "error": f"不明なサービス: {service_key}"},
                )
                return

            try:
                service = get_cached_gmail_service()
                code = find_latest_code(service, config)
                if code:
                    self._send_json(200, {"success": True, "code": code})
                else:
                    self._send_json(
                        200,
                        {
                            "success": False,
                            "error": "該当するメールが見つかりませんでした",
                        },
                    )
            except Exception as e:
                self._send_json(500, {"success": False, "error": str(e)})
            return

        self._send_json(404, {"success": False, "error": "not found"})

    # アクセスログを簡潔にする(標準の詳細ログを抑制)
    def log_message(self, format, *args):
        print(f"[server] {self.address_string()} - {format % args}")


def main():
    print(f"設定済みサービス: {', '.join(SERVICE_KEY_MAP.keys())}")
    print("Gmail APIに接続中(初回はブラウザでの認証が必要です)...")
    get_cached_gmail_service()
    print("接続成功。ローカルサーバーを起動します。")
    print(f"Serving on http://127.0.0.1:{PORT}")
    print("(このウィンドウを閉じるとサーバーが停止します)")

    server = HTTPServer(("127.0.0.1", PORT), CodeRequestHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nサーバーを停止します。")
        server.server_close()


if __name__ == "__main__":
    main()
