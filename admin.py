from flask import Blueprint, request, jsonify, session
import sqlite3
import bcrypt
import json

# ========== 重要：必须先设置 secret_key ==========
# 这个设置需要在主 app 中完成，但为了确保 admin 蓝图能用，我们在这里导入 current_app
from flask import current_app

admin_bp = Blueprint('admin', __name__)
DB_PATH = 'portfolio.db'


# 登录验证装饰器
def login_required(f):
    def wrapper(*args, **kwargs):
        if not session.get('logged_in'):
            return jsonify({'error': '请先登录'}), 401
        return f(*args, **kwargs)

    wrapper.__name__ = f.__name__
    return wrapper


# 管理员登录
@admin_bp.route('/login', methods=['POST'])
def login():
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


# 登出
@admin_bp.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'success': True})


# 检查登录状态
@admin_bp.route('/check', methods=['GET'])
def check_login():
    return jsonify({'logged_in': session.get('logged_in', False)})


# ========== 作品集管理 ==========
@admin_bp.route('/projects', methods=['GET'])
@login_required
def get_projects_admin():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, name, cover_image, description, sort_order FROM projects ORDER BY sort_order")
    projects = [{'id': row[0], 'name': row[1], 'cover_image': row[2], 'description': row[3], 'sort_order': row[4]} for
                row in c.fetchall()]
    conn.close()
    return jsonify(projects)


@admin_bp.route('/projects', methods=['POST'])
@login_required
def add_project():
    data = request.json
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO projects (name, cover_image, description) VALUES (?, ?, ?)",
              (data['name'], data.get('cover_image', ''), data.get('description', '')))
    conn.commit()
    new_id = c.lastrowid
    conn.close()
    return jsonify({'id': new_id, 'message': '添加成功'})


@admin_bp.route('/projects/<int:project_id>', methods=['PUT'])
@login_required
def update_project(project_id):
    data = request.json
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE projects SET name=?, cover_image=?, description=?, sort_order=? WHERE id=?",
              (data['name'], data.get('cover_image', ''), data.get('description', ''), data.get('sort_order', 0),
               project_id))
    conn.commit()
    conn.close()
    return jsonify({'message': '更新成功'})


@admin_bp.route('/projects/<int:project_id>', methods=['DELETE'])
@login_required
def delete_project(project_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM projects WHERE id=?", (project_id,))
    conn.commit()
    conn.close()
    return jsonify({'message': '删除成功'})


# ========== 图片管理 ==========
@admin_bp.route('/projects/<int:project_id>/images', methods=['POST'])
@login_required
def add_image(project_id):
    data = request.json
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO images (project_id, image_url, title) VALUES (?, ?, ?)",
              (project_id, data['image_url'], data.get('title', '')))
    conn.commit()
    new_id = c.lastrowid
    conn.close()
    return jsonify({'id': new_id, 'message': '图片添加成功'})


@admin_bp.route('/images/<int:image_id>', methods=['PUT'])
@login_required
def update_image(image_id):
    data = request.json
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE images SET image_url=?, title=?, sort_order=? WHERE id=?",
              (data['image_url'], data.get('title', ''), data.get('sort_order', 0), image_id))
    conn.commit()
    conn.close()
    return jsonify({'message': '更新成功'})


@admin_bp.route('/images/<int:image_id>', methods=['DELETE'])
@login_required
def delete_image(image_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM images WHERE id=?", (image_id,))
    conn.commit()
    conn.close()
    return jsonify({'message': '删除成功'})


# 导出/备份
@admin_bp.route('/export', methods=['GET'])
@login_required
def export_data():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, name, cover_image, description, sort_order FROM projects ORDER BY sort_order")
    projects = [{'id': row[0], 'name': row[1], 'cover_image': row[2], 'description': row[3], 'sort_order': row[4]} for
                row in c.fetchall()]
    for p in projects:
        c.execute("SELECT id, image_url, title, sort_order FROM images WHERE project_id=?", (p['id'],))
        p['images'] = [{'id': row[0], 'image_url': row[1], 'title': row[2], 'sort_order': row[3]} for row in
                       c.fetchall()]
    conn.close()
    return jsonify(projects)