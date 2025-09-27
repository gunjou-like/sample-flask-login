import uuid
from flask import Flask, redirect, url_for, request, session, abort
from flask.helpers import make_response
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
    current_user,
)

# --- 1. アプリケーションと構成の初期化 ---
app = Flask(__name__)
# 開発・デモ用の一時的なシークレットキー。本番環境では必ず安全なキーを使用してください。
app.secret_key = str(uuid.uuid4()) 
app.config['DEBUG'] = True

# Flask-Loginの初期化
login_manager = LoginManager()
login_manager.init_app(app)
# 未ログイン時にリダイレクトする先のビュー関数名を設定
login_manager.login_view = 'login_page'
# 未ログイン時のメッセージを日本語に設定
login_manager.login_message = "このページにアクセスするにはログインが必要です。"

# --- 2. ユーザーモデルとダミーデータベース ---

# UserMixinを継承し、Flask-Loginに必要なプロパティを追加
class User(UserMixin):
    def __init__(self, id, username, password_hash):
        self.id = id
        self.username = username
        self.password_hash = password_hash # 実際はハッシュ化されたパスワード
    
    # UserMixinが要求するメソッド。この場合はIDを文字列で返す。
    def get_id(self):
        return str(self.id)

# ダミーのユーザーデータ (SQLiteの代わりに利用)
# 実際にはここでデータベースとのやり取りが発生します。
USER_ID_MAP = {
    1: User(1, "testuser", "password123"), # パスワードは「password123」
    2: User(2, "admin", "adminpass"),
}
# ユーザー名からユーザーオブジェクトを引くためのマップ
USERNAME_MAP = {u.username: u for u in USER_ID_MAP.values()}


# ユーザーIDからユーザーオブジェクトをロードする関数
# セッションからユーザーIDが取り出されるたびにFlask-Loginがこれを呼び出します。
@login_manager.user_loader
def load_user(user_id):
    """ユーザーIDに基づいてユーザーオブジェクトを返す"""
    # ★修正点: user_id (セッションから来る文字列) をintに変換してUSER_ID_MAP (intキー) を検索する必要があります。
    try:
        user_id_int = int(user_id)
        return USER_ID_MAP.get(user_id_int)
    except ValueError:
        # IDが有効な数値でない場合はNoneを返す
        return None

# --- 3. HTML テンプレート（単一ファイル構成のためPython内で定義） ---

def render_html(title, body_content, current_user_status):
    """共通のHTML構造を生成する関数 (Tailwind CSSを使用)"""
    # Tailwind CSSのCDNを読み込み
    tailwind_cdn = '<script src="https://cdn.tailwindcss.com"></script>'
    
    # ユーザー名を表示するか、ログイン/ログアウトボタンを表示するヘッダー
    header_content = f"""
        <header class="bg-gray-800 text-white p-4 shadow-lg rounded-t-lg">
            <div class="container mx-auto flex justify-between items-center">
                <h1 class="text-2xl font-bold">Flask-Login デモアプリ</h1>
                <div class="space-x-4">
                    <a href="{url_for('home')}" class="hover:text-yellow-400 transition">ホーム</a>
                    <a href="{url_for('dashboard')}" class="hover:text-yellow-400 transition">ダッシュボード</a>
                    {current_user_status}
                </div>
            </div>
        </header>
    """
    
    return f"""
    <!DOCTYPE html>
    <html lang="ja">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{title}</title>
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap" rel="stylesheet">
        {tailwind_cdn}
        <style>
            body {{ font-family: 'Inter', sans-serif; background-color: #f3f4f6; }}
        </style>
    </head>
    <body class="min-h-screen flex items-center justify-center">
        <div class="w-full max-w-2xl bg-white rounded-xl shadow-2xl overflow-hidden">
            {header_content}
            <main class="p-8">
                {body_content}
            </main>
        </div>
    </body>
    </html>
    """

# --- 4. ルーティングの定義 ---

@app.route('/')
def home():
    """公開されているホーム画面"""
    is_authenticated = current_user.is_authenticated
    username = current_user.username if is_authenticated else "ゲスト"
    
    status_tag = f"""
        {username} 様
        <a href="{url_for('logout_page')}" class="bg-red-600 hover:bg-red-700 text-white py-1 px-3 rounded-md transition ml-4">ログアウト</a>
    """ if is_authenticated else f"""
        <a href="{url_for('login_page')}" class="bg-green-600 hover:bg-green-700 text-white py-1 px-3 rounded-md transition">ログイン</a>
    """
    
    content = f"""
        <h2 class="text-3xl font-semibold mb-4 text-gray-800">ようこそ、{username} 様！</h2>
        <p class="mb-4 text-gray-600">
            ここは誰でもアクセスできる公開ページです。
        </p>
        <p class="mb-6 text-gray-600">
            左上の「ダッシュボード」をクリックして、ログイン必須のページを試してみてください。
        </p>
        <div class="p-4 bg-yellow-100 border border-yellow-300 text-yellow-800 rounded-lg">
            <p class="font-bold">テストアカウント:</p>
            <ul class="list-disc ml-5">
                <li>ユーザー名: **testuser** / パスワード: **password123**</li>
                <li>ユーザー名: **admin** / パスワード: **adminpass**</li>
            </ul>
        </div>
    """
    return render_html("ホーム", content, status_tag)


@app.route('/login', methods=['GET', 'POST'])
def login_page():
    """ログイン画面とログイン処理"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard')) # ログイン済みならダッシュボードへ

    message = ""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        remember = bool(request.form.get('remember'))

        user = USERNAME_MAP.get(username)

        # 認証ロジック (ここではパスワードを比較)
        if user and user.password_hash == password:
            # ログイン成功
            login_user(user, remember=remember)
            
            # nextパラメータがあれば、そのページにリダイレクトする (セキュリティ対策としてis_safe_urlチェックが理想的だがデモでは省略)
            next_page = request.args.get('next')
            return redirect(next_page or url_for('dashboard'))
        else:
            # 認証失敗
            message = '<p class="text-red-500 font-medium mb-4">ユーザー名またはパスワードが違います。</p>'

    content = f"""
        <h2 class="text-3xl font-semibold mb-6 text-gray-800">ログイン</h2>
        {message}
        <form method="POST" action="{url_for('login_page')}" class="space-y-4">
            <div>
                <label for="username" class="block text-sm font-medium text-gray-700">ユーザー名</label>
                <input type="text" id="username" name="username" required 
                       class="mt-1 block w-full border border-gray-300 rounded-md shadow-sm p-3 focus:ring-blue-500 focus:border-blue-500"
                       placeholder="testuser または admin">
            </div>
            <div>
                <label for="password" class="block text-sm font-medium text-gray-700">パスワード</label>
                <input type="password" id="password" name="password" required 
                       class="mt-1 block w-full border border-gray-300 rounded-md shadow-sm p-3 focus:ring-blue-500 focus:border-blue-500">
            </div>
            <div class="flex items-center">
                <input id="remember" name="remember" type="checkbox" class="h-4 w-4 text-blue-600 border-gray-300 rounded">
                <label for="remember" class="ml-2 block text-sm text-gray-900">ログイン情報を記憶する</label>
            </div>
            <button type="submit" 
                    class="w-full bg-blue-600 hover:bg-blue-700 text-white font-bold py-3 px-4 rounded-lg transition duration-200 shadow-md">
                ログイン
            </button>
        </form>
    """
    return render_html("ログイン", content, "")


@app.route('/dashboard')
@login_required # ★これが保護のコア機能★
def dashboard():
    """ログインが必須の保護されたページ (ゲームロジックなどが配置される想定)"""
    is_authenticated = current_user.is_authenticated
    username = current_user.username if is_authenticated else "ゲスト"
    user_id = current_user.id if is_authenticated else "N/A"

    status_tag = f"""
        {username} 様
        <a href="{url_for('logout_page')}" class="bg-red-600 hover:bg-red-700 text-white py-1 px-3 rounded-md transition ml-4">ログアウト</a>
    """
    
    content = f"""
        <h2 class="text-3xl font-semibold mb-4 text-green-700">🎉 認証成功！ダッシュボードへようこそ！</h2>
        <p class="mb-6 text-lg text-gray-700">
            あなたは正常にログインしました。このページは <strong>@login_required</strong> デコレーターによって保護されています。
        </p>
        <div class="bg-green-50 p-6 rounded-lg border border-green-200">
            <p class="font-medium text-green-800">現在のユーザー情報:</p>
            <ul class="mt-2 text-gray-700 space-y-1">
                <li><strong>ユーザー名:</strong> {username}</li>
                <li><strong>ユーザーID (セッション識別子):</strong> {user_id}</li>
                <li><strong>is_authenticated:</strong> {current_user.is_authenticated}</li>
            </ul>
        </div>
        <p class="mt-6 text-gray-600">
            この領域に、あなたのゲームのステータスや、ユーザー固有のデータ管理ロジックを実装できます。
        </p>
    """
    return render_html("ダッシュボード (保護)", content, status_tag)


@app.route('/logout')
@login_required
def logout_page():
    """ログアウト処理"""
    logout_user()
    return redirect(url_for('home'))

# エラーハンドリング: 未ログインで保護されたページにアクセスした場合
@login_manager.unauthorized_handler
def unauthorized():
    """未認証のアクセスがあった場合の処理"""
    # ログインページにリダイレクトし、次にアクセスしたかったページ (next) をパラメータとして渡す
    return redirect(url_for('login_page', next=request.path))

if __name__ == '__main__':
    # 開発サーバーの実行
    # 本番環境では WSGI サーバー (Gunicornなど) を使用します
    app.run(debug=True)
