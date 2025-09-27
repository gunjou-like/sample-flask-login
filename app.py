import uuid
import sqlite3
# g をインポートし、リクエストコンテキストでデータベース接続を管理
from flask import Flask, redirect, url_for, request, g
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
    current_user,
)

# --- 0. データベース構成 ---
# アプリケーションのルートディレクトリに 'app.db' を作成
# (無料ホスティングで永続化が難しい場合は、外部DBへの移行が必要です)
DATABASE = 'app.db'

# --- 1. アプリケーションと構成の初期化 ---
app = Flask(__name__)
# 開発・デモ用の一時的なシークレットキー。本番環境では必ず安全なキーを使用してください。
app.secret_key = str(uuid.uuid4()) 
app.config['DEBUG'] = True

# Flask-Loginの初期化
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login_page'
login_manager.login_message = "このページにアクセスするにはログインが必要です。"

# --- データベース接続ヘルパー関数 ---

def get_db():
    """リクエストごとにデータベース接続を取得し、gに保存する"""
    db = getattr(g, '_database', None)
    if db is None:
        # DB接続を取得し、行を辞書形式で取得できるように設定
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row # 結果をカラム名でアクセスできるようにする
    return db

def close_db(exception):
    """リクエスト終了時にデータベース接続を閉じる"""
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def init_db():
    """データベーススキーマを初期化する"""
    with app.app_context():
        db = get_db()
        # user_dataテーブルを作成 (user_idは認証マップと紐づく)
        db.execute('''
            CREATE TABLE IF NOT EXISTS user_data (
                user_id INTEGER PRIMARY KEY,
                score INTEGER NOT NULL,
                level INTEGER NOT NULL
            );
        ''')
        db.commit()

# アプリケーションの終了時にデータベース接続を閉じるように登録
app.teardown_appcontext(close_db)

# サーバー起動時にデータベースを初期化
init_db()


# --- 2. ユーザーモデルとダミーデータベース (認証用) ---

# UserMixinを継承し、Flask-Loginに必要なプロパティを追加
class User(UserMixin):
    def __init__(self, id, username, password_hash):
        self.id = id
        self.username = username
        self.password_hash = password_hash # 実際はハッシュ化されたパスワード
    
    # UserMixinが要求するメソッド。この場合はIDを文字列で返す。
    def get_id(self):
        return str(self.id)

# ダミーのユーザーデータ (認証の確認のみに使用 - 実際はDBに保存すべき)
USER_ID_MAP = {
    1: User(1, "testuser", "password123"),
    2: User(2, "admin", "adminpass"),
}
# ユーザー名からユーザーオブジェクトを引くためのマップ
USERNAME_MAP = {u.username: u for u in USER_ID_MAP.values()}


# ユーザーIDからユーザーオブジェクトをロードする関数
@login_manager.user_loader
def load_user(user_id):
    """ユーザーIDに基づいてユーザーオブジェクトを返す"""
    try:
        user_id_int = int(user_id)
        return USER_ID_MAP.get(user_id_int)
    except ValueError:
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
                <h1 class="text-2xl font-bold">Flask-Login + SQLite デモ</h1>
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
        return redirect(url_for('dashboard'))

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
            
            # nextパラメータがあれば、そのページにリダイレクトする 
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
    """ログインが必須の保護されたページで、SQLiteからユーザーデータを読み込む"""
    user_id = current_user.id
    username = current_user.username
    db = get_db()
    
    # ユーザーのゲームデータを取得
    cursor = db.execute(
        "SELECT score, level FROM user_data WHERE user_id = ?", 
        (user_id,)
    )
    user_data = cursor.fetchone()

    # データが存在しない場合は、初期データを挿入する
    if user_data is None:
        initial_score = 0
        initial_level = 1
        db.execute(
            "INSERT INTO user_data (user_id, score, level) VALUES (?, ?, ?)",
            (user_id, initial_score, initial_level)
        )
        db.commit()
        # 挿入したデータを表示用に使用
        score = initial_score
        level = initial_level
    else:
        # 既存のデータを表示用に使用
        score = user_data['score']
        level = user_data['level']

    status_tag = f"""
        {username} 様
        <a href="{url_for('logout_page')}" class="bg-red-600 hover:bg-red-700 text-white py-1 px-3 rounded-md transition ml-4">ログアウト</a>
    """
    
    content = f"""
        <h2 class="text-3xl font-semibold mb-4 text-green-700">🎉 ダッシュボードへようこそ！</h2>
        <p class="mb-6 text-lg text-gray-700">
            ここはユーザーIDと紐づいた**SQLiteデータベース**からデータを取得・表示しています。
        </p>
        
        <div class="bg-indigo-50 p-6 rounded-lg border border-indigo-200 shadow-md mb-6">
            <h3 class="text-xl font-bold text-indigo-800 mb-3">🎮 ユーザーゲームデータ</h3>
            <div class="grid grid-cols-2 gap-4">
                <div class="p-3 bg-white rounded-lg border">
                    <p class="text-sm text-gray-500">現在のスコア</p>
                    <p class="text-3xl font-extrabold text-indigo-600">{score}</p>
                </div>
                <div class="p-3 bg-white rounded-lg border">
                    <p class="text-sm text-gray-500">レベル</p>
                    <p class="text-3xl font-extrabold text-indigo-600">{level}</p>
                </div>
            </div>
            <p class="mt-4 text-xs text-gray-600">
                (データが存在しなかった場合、スコア 0、レベル 1 で初期化されます)
            </p>
        </div>

        <div class="bg-green-50 p-6 rounded-lg border border-green-200">
            <p class="font-medium text-green-800">認証情報:</p>
            <ul class="mt-2 text-gray-700 space-y-1">
                <li><strong>ユーザー名:</strong> {username}</li>
                <li><strong>ユーザーID:</strong> {user_id}</li>
            </ul>
        </div>
    """
    return render_html("ダッシュボード (データ連携済み)", content, status_tag)


@app.route('/logout')
@login_required
def logout_page():
    """ログアウト処理"""
    logout_user()
    return redirect(url_for('home'))

@login_manager.unauthorized_handler
def unauthorized():
    """未認証のアクセスがあった場合の処理"""
    return redirect(url_for('login_page', next=request.path))

if __name__ == '__main__':
    # 開発サーバーの実行
    app.run(debug=True)
