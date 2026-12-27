# Sable — Flask ログイン認証アプリ

シンプルなログイン・ログアウト機能を持つ Flask Webアプリです。

## 機能
- ログインページ（メール＋パスワード）
- ログイン済みユーザー専用ダッシュボード
- ログアウト（セッションクリア）
- 未ログイン時のリダイレクト保護

## セットアップ

```bash
# 依存パッケージをインストール
pip install -r requirements.txt

# アプリを起動
python app.py
```

ブラウザで http://localhost:5000 を開いてください。

## Dockerで起動

```bash
docker compose up -d
```

Dockerfileを変更した場合は `docker compose up -d --build` を使用してください。

必要に応じて `.env.example` を `.env` にコピーし、Gmailの設定を記入してください。`.env` がなくてもコンテナは起動しますが、OTPメール送信は利用できません。停止する場合は `docker compose down` を実行します。

## テスト用アカウント

| メールアドレス        | パスワード    |
|---------------------|------------|
| user@example.com    | password123 |
| admin@example.com   | admin456    |

## ファイル構成

```
flask_auth/
├── app.py                  # メインアプリ（ルーティング・認証）
├── requirements.txt
└── templates/
    ├── login.html          # ログインページ
    └── dashboard.html      # ダッシュボード（要ログイン）
```

## 本番環境への注意点

- `app.secret_key` を安全なランダム値に変更してください
- パスワードは必ずハッシュ化（`werkzeug.security` の `generate_password_hash` など）
- ダミーの `USERS` 辞書の代わりにデータベースを使用してください
