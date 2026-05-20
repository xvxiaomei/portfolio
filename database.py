import sqlite3
import json
from flask import jsonify

DB_PATH = 'portfolio.db'


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # 作品集表
    c.execute('''CREATE TABLE IF NOT EXISTS projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        cover_image TEXT,
        description TEXT,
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

    # 插入默认管理员（密码: 123456）
    import bcrypt
    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        password_hash = bcrypt.hashpw('123456'.encode(), bcrypt.gensalt()).decode()
        c.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)", ('admin', password_hash))

    # 插入示例数据
    c.execute("SELECT COUNT(*) FROM projects")
    if c.fetchone()[0] == 0:
        # 示例作品集
        c.execute("INSERT INTO projects (name, cover_image, description, sort_order) VALUES (?, ?, ?, ?)",
                  ('淘宝主视觉', 'https://picsum.photos/id/20/400/300', '淘宝主视觉系列，包含主图、详情页、套图设计', 1))
        c.execute("INSERT INTO projects (name, cover_image, description, sort_order) VALUES (?, ?, ?, ?)",
                  ('品宣海报', 'https://picsum.photos/id/21/400/300', '品牌宣传海报、活动海报设计', 2))
        c.execute("INSERT INTO projects (name, cover_image, description, sort_order) VALUES (?, ?, ?, ?)",
                  ('包装设计', 'https://picsum.photos/id/22/400/300', '电商包装、礼盒、B端包装袋设计', 3))
        conn.commit()

        # 示例图片
        c.execute("SELECT id FROM projects WHERE name='淘宝主视觉'")
        pid = c.fetchone()[0]
        for i, (url, title) in enumerate([
            ('https://picsum.photos/id/10/800/600', '主视觉图1'),
            ('https://picsum.photos/id/11/800/600', '详情页设计'),
            ('https://picsum.photos/id/12/800/600', '促销banner'),
            ('https://picsum.photos/id/13/800/600', '产品展示'),
        ]):
            c.execute("INSERT INTO images (project_id, image_url, title, sort_order) VALUES (?, ?, ?, ?)",
                      (pid, url, title, i))
        conn.commit()

    conn.close()


def get_all_projects():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, name, cover_image, description FROM projects ORDER BY sort_order")
    projects = [{'id': row[0], 'name': row[1], 'cover_image': row[2], 'description': row[3]} for row in c.fetchall()]
    conn.close()
    return jsonify(projects)


def get_project_by_id(project_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, name, cover_image, description FROM projects WHERE id=?", (project_id,))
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
        'images': images
    })