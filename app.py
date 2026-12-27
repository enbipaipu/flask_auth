import os
import random
import smtplib
import time
from email.mime.text import MIMEText
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, jsonify

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'super-secret-key-change-in-production')

# ─── 設定 ───────────────────────────────────────────
# .env で上書き可能
GMAIL_USER     = os.getenv('GMAIL_USER')       # 送信元 Gmail アドレス
GMAIL_PASSWORD = os.getenv('GMAIL_PASSWORD')   # Gmail アプリパスワード
OTP_TO_EMAIL   = os.getenv('OTP_TO_EMAIL')     # OTP送信先メールアドレス
OTP_EXPIRES_SEC = 300                           # OTP有効期限（秒）

# ─── ユーザーDB（本番ではDBを使用）────────────────
USERS = {
    'user@example.com':  {'password': 'password123', 'name': '田中 太郎'},
    'admin@example.com': {'password': 'admin456',    'name': '管理者'},
}

# ─── OTPストア（本番ではRedis等を使用）────────────
# { token: {'otp': '123456', 'expires_at': timestamp} }
otp_store: dict = {}


# ─── ヘルパー ─────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


def generate_otp(length: int = 6) -> str:
    return ''.join(str(random.randint(0, 9)) for _ in range(length))


def send_otp_email(otp: str) -> bool:
    """OTPをGmailで送信する。成功したらTrue、失敗したらFalseを返す。"""
    try:
        body = f"""\
ワンタイムパスワード（OTP）のお知らせ

あなたのOTPコード: {otp}

このコードは{OTP_EXPIRES_SEC // 60}分間有効です。
身に覚えがない場合は無視してください。
"""
        msg = MIMEText(body, 'plain', 'utf-8')
        msg['Subject'] = '【Sable】ワンタイムパスワード'
        msg['From']    = GMAIL_USER
        msg['To']      = OTP_TO_EMAIL

        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(GMAIL_USER, GMAIL_PASSWORD)
            server.sendmail(GMAIL_USER, OTP_TO_EMAIL, msg.as_string())
        return True
    except Exception as e:
        app.logger.error(f'OTP送信エラー: {e}')
        return False


# ─── ルート ────────────────────────────────────────
@app.route('/')
def index():
    return redirect(url_for('dashboard') if 'user' in session else url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user' in session:
        return redirect(url_for('dashboard'))

    error = None
    if request.method == 'POST':
        email    = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        if email in USERS and USERS[email]['password'] == password:
            session['user'] = email
            session['name'] = USERS[email]['name']
            return redirect(url_for('dashboard'))
        else:
            error = 'メールアドレスまたはパスワードが正しくありません。'

    return render_template('login.html', error=error)


@app.route('/dashboard')
@login_required
def dashboard():
    # QRコードに埋め込むURLを渡す（外部からアクセスできるホスト名に変更してください）
    trigger_url = request.host_url.rstrip('/') + url_for('otp_trigger')
    return render_template('dashboard.html',
                           name=session.get('name'),
                           email=session.get('user'),
                           trigger_url=trigger_url)


@app.route('/otp/trigger', methods=['GET', 'POST'])
def otp_trigger():
    """
    GET  → ページ遷移（スマホスキャン用、後方互換）
    POST → JSON レスポンス（Webカメラスキャン用AJAXから呼ばれる）
    OTPを生成してメール送信し、tokenを返す。
    """
    now = time.time()
    # 古いOTPをクリーンアップ
    expired = [k for k, v in otp_store.items() if v['expires_at'] < now]
    for k in expired:
        del otp_store[k]

    otp   = generate_otp()
    token = os.urandom(16).hex()
    otp_store[token] = {'otp': otp, 'expires_at': now + OTP_EXPIRES_SEC}

    success = send_otp_email(otp)

    if request.method == 'POST':
        # Webカメラ用：JSON で返す
        if not success:
            return jsonify({'ok': False, 'error': 'メール送信に失敗しました。'}), 500
        return jsonify({'ok': True, 'token': token})

    # スマホGETアクセス用：ページへリダイレクト
    if not success:
        return render_template('otp_verify.html',
                               token=token,
                               error='メール送信に失敗しました。サーバー設定を確認してください。')
    return render_template('otp_verify.html', token=token, error=None)


@app.route('/otp/verify', methods=['POST'])
def otp_verify():
    """OTPコードを検証する。"""
    token      = request.form.get('token', '')
    entered    = request.form.get('otp', '').strip()
    now        = time.time()

    record = otp_store.get(token)

    if not record:
        return render_template('otp_verify.html', token=token,
                               error='無効なセッションです。QRコードを読み直してください。')

    if record['expires_at'] < now:
        del otp_store[token]
        return render_template('otp_verify.html', token=token,
                               error='OTPの有効期限が切れています。QRコードを読み直してください。')

    if entered != record['otp']:
        return render_template('otp_verify.html', token=token,
                               error='OTPが正しくありません。')

    # 認証成功 — 使用済みOTPを削除
    del otp_store[token]
    return render_template('otp_success.html')


@app.route('/logout', methods=['POST'])
@login_required
def logout():
    session.clear()
    return redirect(url_for('login'))


if __name__ == '__main__':
    app.run(debug=True)
