import uuid
from flask import Flask, redirect, url_for, request
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
    current_user,
)
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase # SQLAlchemy 2.0+ 互換性のため

# --- 1. アプリケーションと構成の初期化 ---
app = Flask(__name__)
# 開発・デモ用の一時的なシークレットキー。
app.secret_key = str(uuid.uuid4()) 
app.config['DEBUG'] = True

# --- 2. SQLAlchemy 構成と初期化 ---
# データベース接続URIを設定 (SQLiteを使用)
# 外部データベース (PostgreSQLなど) に移行する際は、この行だけを変更すればOKです
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///app_sqlalchemy.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False # 推奨設定

# SQLAlchemyのベースクラスを定義 (2.0以降の標準的な方法)
class Base(DeclarativeBase):
    pass

db = SQLAlchemy(app, model_class=Base)

# Flask-Loginの初期化
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login_page'
login_manager.login_message = "このページにアクセスするにはログインが必要です。"

# --- 3. データベースモデルの定義 (ORM) ---

class GameData(db.Model):
    """
    ユーザーごとのゲームデータを格納するモデル
    user_idは、認証システムのIDと紐づく
    """
    __tablename__ = 'game_data'
    user_id = db.Column(db.Integer, primary_key=True, comment='認証IDと一致')
    score = db.Column(db.Integer, default=0, nullable=False)
    level = db.Column(db.Integer, default=1, nullable=False)

    def __repr__(self):
        return f'<GameData User {self.user_id}, Score: {self.score}>'

# データベーステーブルの作成
with app.app_context():
    db.create_all()


# --- 4. ユーザーモデルとダミーデータベース (認証用) ---

# UserMixinを継承し、Flask-Loginに必要なプロパティを追加
class User(UserMixin):
    def __init__(self, id, username, password_hash):
        self.id = id
        self.username = username
        self.password_hash = password_hash
    
    # Flask-LoginがセッションIDとして使用するため、必ず文字列で返す
    def get_id(self):
        return str(self.id)

# ダミーのユーザーデータ (認証の確認のみに使用)
USER_ID_MAP = {
    1: User(1, "testuser", "password123"), # ID: 1
    2: User(2, "admin", "adminpass"),     # ID: 2
}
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

# --- 5. HTML テンプレート（単一ファイル構成のためPython内で定義） ---

def render_html(title, body_content, current_user_status):
    """共通のHTML構造を生成する関数 (Tailwind CSSを使用)"""
    tailwind_cdn = '<script src="https://cdn.tailwindcss.com"></script>'
    
    header_content = f"""
        <header class="bg-gray-800 text-white p-4 shadow-lg rounded-t-lg">
            <div class="container mx-auto flex justify-between items-center">
                <h1 class="text-2xl font-bold">SQLAlchemy + Flask-Login デモ</h1>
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

# --- 6. ルーティングの定義 ---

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
        <p class="mb-6 text-gray-600">
            このデモは、**SQLAlchemy**を使ってユーザーデータを管理しています。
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

        # 認証ロジック
        if user and user.password_hash == password:
            login_user(user, remember=remember)
            
            next_page = request.args.get('next')
            return redirect(next_page or url_for('dashboard'))
        else:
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
@login_required 
def dashboard():
    """ログインが必須の保護されたページで、SQLAlchemyからユーザーデータを読み込む"""
    user_id = int(current_user.id) # DB検索のためにint型に変換
    username = current_user.username
    
    # ★SQLAlchemyによるデータ取得/初期化★
    
    # ユーザーのゲームデータを主キー(user_id)で検索
    user_data = db.session.get(GameData, user_id)

    # データが存在しない場合は、初期データを挿入する
    if user_data is None:
        user_data = GameData(user_id=user_id, score=0, level=1)
        db.session.add(user_data)
        db.session.commit()
    
    score = user_data.score
    level = user_data.level
    
    # ★スコアをランダムに更新するデモロジックを追加★
    import random
    if random.random() < 0.2: # 20%の確率でスコアを増やす
        user_data.score += random.randint(10, 50)
        db.session.commit() # 更新をコミット

    status_tag = f"""
        {username} 様
        <a href="{url_for('logout_page')}" class="bg-red-600 hover:bg-red-700 text-white py-1 px-3 rounded-md transition ml-4">ログアウト</a>
    """
    
    content = f"""
        <h2 class="text-3xl font-semibold mb-4 text-green-700">🎉 ダッシュボードへようこそ！</h2>
        <p class="mb-6 text-lg text-gray-700">
            このデータは**SQLAlchemy (ORM)**経由で取得・更新されています。
        </p>
        
        <div class="bg-indigo-50 p-6 rounded-lg border border-indigo-200 shadow-md mb-6">
            <h3 class="text-xl font-bold text-indigo-800 mb-3">🎮 ユーザーゲームデータ (SQLAlchemy)</h3>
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
            <p class="mt-4 text-xs text-red-600 font-medium">
                ページをリロードすると、20%の確率でスコアがランダムに増加します！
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
    return render_html("ダッシュボード (SQLAlchemy連携)", content, status_tag)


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
    app.run(debug=True)