from flask import Flask, send_from_directory, jsonify, request, session
import sqlite3
import bcrypt
import os

app = Flask(__name__, static_folder='static', static_url_path='')
app.secret_key = 'your-secret-key-please-change-this'
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

DB_PATH = 'portfolio.db'


# ==================== 数据库初始化 ====================
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # 作品集表（增加 category 字段）
    c.execute('''CREATE TABLE IF NOT EXISTS projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        cover_image TEXT,
        description TEXT,
        category TEXT DEFAULT 'other',
        sort_order INTEGER DEFAULT 0
    )''')

    # 图片表
    c.execute('''CREATE TABLE IF NOT EXISTS images (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        image_url TEXT NOT NULL,
        title TEXT,
        sort_order INTEGER DEFAULT 0,
        FOREIGN KEY (project_id) REFERENCES projects (id) ON DELETE CASCADE
    )''')

    # 管理员表
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL
    )''')

    # 检查并添加 category 字段（如果不存在）
    c.execute("PRAGMA table_info(projects)")
    columns = [col[1] for col in c.fetchall()]
    if 'category' not in columns:
        c.execute("ALTER TABLE projects ADD COLUMN category TEXT DEFAULT 'other'")
        print("✅ 已添加 category 字段")

    # 默认管理员
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        password_hash = bcrypt.hashpw('123456'.encode(), bcrypt.gensalt()).decode()
        c.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)", ('admin', password_hash))
        print("✅ 默认账号: admin / 123456")

    # 示例数据
    c.execute("SELECT COUNT(*) FROM projects")
    if c.fetchone()[0] == 0:
        sample_projects = [
            ('淘宝主视觉', 'https://picsum.photos/id/20/400/300', '淘宝主视觉系列', 'ecommerce', 1),
            ('品宣海报', 'https://picsum.photos/id/21/400/300', '品牌宣传海报设计', 'graphic', 2),
            ('包装设计', 'https://picsum.photos/id/22/400/300', '电商包装、礼盒设计', 'packaging', 3),
            ('展会物料', 'https://picsum.photos/id/23/400/300', 'KT板、展架设计', 'other', 4),
        ]
        for name, cover, desc, cat, order in sample_projects:
            c.execute(
                "INSERT INTO projects (name, cover_image, description, category, sort_order) VALUES (?, ?, ?, ?, ?)",
                (name, cover, desc, cat, order))
        conn.commit()

        # 为淘宝主视觉添加示例图片
        c.execute("SELECT id FROM projects WHERE name='淘宝主视觉'")
        pid = c.fetchone()[0]
        for i, (url, title) in enumerate([
            ('https://picsum.photos/id/10/800/600', '主视觉图1'),
            ('https://picsum.photos/id/11/800/600', '详情页设计'),
            ('https://picsum.photos/id/12/800/600', '促销banner'),
        ]):
            c.execute("INSERT INTO images (project_id, image_url, title, sort_order) VALUES (?, ?, ?, ?)",
                      (pid, url, title, i))
        conn.commit()
        print("✅ 示例数据已创建")

    conn.close()


# ==================== 统一响应头 ====================
@app.after_request
def after_request(response):
    response.headers.add('Access-Control-Allow-Origin', 'http://localhost:5000')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
    response.headers.add('Access-Control-Allow-Credentials', 'true')
    return response


# ==================== 前台 API ====================
@app.route('/api/projects', methods=['GET'])
def get_projects():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, name, cover_image, description, category FROM projects ORDER BY sort_order")
    projects = [{'id': row[0], 'name': row[1], 'cover_image': row[2], 'description': row[3], 'category': row[4]} for row
                in c.fetchall()]
    conn.close()
    return jsonify(projects)


@app.route('/api/projects/<int:project_id>', methods=['GET'])
def get_project_detail(project_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, name, cover_image, description, category FROM projects WHERE id=?", (project_id,))
    project = c.fetchone()
    if not project:
        conn.close()
        return jsonify({'error': 'Project not found'}), 404
    c.execute("SELECT id, image_url, title FROM images WHERE project_id=? ORDER BY sort_order", (project_id,))
    images = [{'id': row[0], 'image_url': row[1], 'title': row[2]} for row in c.fetchall()]
    conn.close()
    return jsonify({
        'id': project[0],
        'name': project[1],
        'cover_image': project[2],
        'description': project[3],
        'category': project[4],
        'images': images
    })


# ==================== 后台管理 API ====================
def login_required(f):
    def wrapper(*args, **kwargs):
        if not session.get('logged_in'):
            return jsonify({'error': '请先登录'}), 401
        return f(*args, **kwargs)

    wrapper.__name__ = f.__name__
    return wrapper


@app.route('/api/admin/login', methods=['POST', 'OPTIONS'])
def admin_login():
    if request.method == 'OPTIONS':
        return '', 200
    data = request.json
    username = data.get('username')
    password = data.get('password')

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT password_hash FROM users WHERE username=?", (username,))
    row = c.fetchone()
    conn.close()

    if row and bcrypt.checkpw(password.encode(), row[0].encode()):
        session['logged_in'] = True
        session['username'] = username
        return jsonify({'success': True, 'message': '登录成功'})
    return jsonify({'success': False, 'message': '用户名或密码错误'}), 401


@app.route('/api/admin/logout', methods=['POST'])
def admin_logout():
    session.clear()
    return jsonify({'success': True})


@app.route('/api/admin/check', methods=['GET'])
def admin_check():
    return jsonify({'logged_in': session.get('logged_in', False)})


# 获取所有作品集（含分类）
@app.route('/api/admin/projects', methods=['GET'])
@login_required
def admin_get_projects():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, name, cover_image, description, category, sort_order FROM projects ORDER BY sort_order")
    projects = [{'id': row[0], 'name': row[1], 'cover_image': row[2], 'description': row[3], 'category': row[4],
                 'sort_order': row[5]} for row in c.fetchall()]
    conn.close()
    return jsonify(projects)


# 添加作品集（支持分类）
@app.route('/api/admin/projects', methods=['POST'])
@login_required
def admin_add_project():
    data = request.json
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO projects (name, cover_image, description, category) VALUES (?, ?, ?, ?)",
              (data['name'], data.get('cover_image', ''), data.get('description', ''), data.get('category', 'other')))
    conn.commit()
    new_id = c.lastrowid
    conn.close()
    return jsonify({'id': new_id, 'message': '添加成功'})


# 更新作品集
@app.route('/api/admin/projects/<int:project_id>', methods=['PUT'])
@login_required
def admin_update_project(project_id):
    data = request.json
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE projects SET name=?, cover_image=?, description=?, category=?, sort_order=? WHERE id=?",
              (data['name'], data.get('cover_image', ''), data.get('description', ''), data.get('category', 'other'),
               data.get('sort_order', 0), project_id))
    conn.commit()
    conn.close()
    return jsonify({'message': '更新成功'})


# 删除作品集
@app.route('/api/admin/projects/<int:project_id>', methods=['DELETE'])
@login_required
def admin_delete_project(project_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM projects WHERE id=?", (project_id,))
    conn.commit()
    conn.close()
    return jsonify({'message': '删除成功'})


# 添加图片
@app.route('/api/admin/projects/<int:project_id>/images', methods=['POST'])
@login_required
def admin_add_image(project_id):
    data = request.json
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO images (project_id, image_url, title) VALUES (?, ?, ?)",
              (project_id, data['image_url'], data.get('title', '')))
    conn.commit()
    new_id = c.lastrowid
    conn.close()
    return jsonify({'id': new_id, 'message': '图片添加成功'})


# 更新图片
@app.route('/api/admin/images/<int:image_id>', methods=['PUT'])
@login_required
def admin_update_image(image_id):
    data = request.json
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE images SET image_url=?, title=?, sort_order=? WHERE id=?",
              (data['image_url'], data.get('title', ''), data.get('sort_order', 0), image_id))
    conn.commit()
    conn.close()
    return jsonify({'message': '更新成功'})


# 删除图片
@app.route('/api/admin/images/<int:image_id>', methods=['DELETE'])
@login_required
def admin_delete_image(image_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM images WHERE id=?", (image_id,))
    conn.commit()
    conn.close()
    return jsonify({'message': '删除成功'})


# ==================== 静态页面 ====================
@app.route('/')
def index():
    return send_from_directory('static', 'index.html')


@app.route('/admin')
def admin_page():
    return send_from_directory('static', 'admin.html')


if __name__ == '__main__':
    init_db()
    os.makedirs('static', exist_ok=True)
    print("=" * 50)
    print("✨ 作品集系统已启动")
    print("📌 前台访问: http://localhost:5000")
    print("🔐 后台管理: http://localhost:5000/admin")
    print("   默认账号: admin / 123456")
    print("=" * 50)
    app.run(debug=True, host='0.0.0.0', port=5000)