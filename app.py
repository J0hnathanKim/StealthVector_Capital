"""
StealthVector Capital - 보안 취약점 실습용 모의 웹사이트
경고: 이 애플리케이션은 보안 교육 목적으로 의도적으로 취약하게 제작되었습니다.
실제 운영 환경에 절대 배포하지 마십시오.
"""
from flask import Flask, render_template, request, redirect, url_for, session, send_file, jsonify
import sqlite3
import os
import subprocess
import platform
from init_db import init_db

app = Flask(__name__)
app.secret_key = 'starbridge_secret_key_do_not_use_in_prod'
DATABASE = 'securities.db'
UPLOAD_FOLDER = 'uploads'

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


# ─────────────────────────────────────────────
# 메인 / 검색
# ─────────────────────────────────────────────
@app.route('/')
def index():
    conn = get_db()
    stocks = conn.execute("SELECT * FROM stocks LIMIT 8").fetchall()
    posts = conn.execute("""
        SELECT p.*, u.name as author
        FROM posts p JOIN users u ON p.user_id=u.id
        ORDER BY p.created_at DESC LIMIT 4
    """).fetchall()
    conn.close()
    return render_template('index.html', stocks=stocks, posts=posts)


@app.route('/search')
def search():
    keyword = request.args.get('q', '')
    results = []
    debug_query = None
    error = None
    if keyword:
        # [취약점 1: SQL 인젝션] GET 파라미터를 직접 쿼리에 삽입
        debug_query = f"SELECT p.*, u.name as author FROM posts p JOIN users u ON p.user_id=u.id WHERE p.title LIKE '%{keyword}%' OR p.content LIKE '%{keyword}%'"
        conn = get_db()
        try:
            results = conn.execute(debug_query).fetchall()
        except Exception as e:
            error = str(e)
        conn.close()
    return render_template('search.html', keyword=keyword, results=results,
                           debug_query=debug_query, error=error)


# ─────────────────────────────────────────────
# 인증
# ─────────────────────────────────────────────
@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))

    error = None
    debug_query = None

    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')

        # [취약점 1: SQL 인젝션] 파라미터화 쿼리 미사용
        # 공격 예시: username에 ' OR '1'='1'-- 입력
        debug_query = f"SELECT * FROM users WHERE username='{username}' AND password='{password}'"

        conn = get_db()
        try:
            user = conn.execute(debug_query).fetchone()
        except Exception as e:
            error = f"데이터베이스 오류: {e}"
            conn.close()
            return render_template('login.html', error=error, debug_query=debug_query)

        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['name'] = user['name']
            session['is_admin'] = user['is_admin']
            conn.close()
            return redirect(url_for('dashboard'))
        else:
            error = "아이디 또는 비밀번호가 올바르지 않습니다."
        conn.close()

    return render_template('login.html', error=error, debug_query=debug_query)


@app.route('/register', methods=['GET', 'POST'])
def register():
    error = None
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()

        if not all([username, password, name, email]):
            error = "모든 필수 항목을 입력해주세요."
        else:
            import random
            acc = f"{random.randint(1000,9999)}-{random.randint(100000,999999)}-{random.randint(10,99)}"
            conn = get_db()
            try:
                conn.execute("""INSERT INTO users
                    (username, password, name, email, phone, account_number, balance, is_admin)
                    VALUES (?,?,?,?,?,?,10000000,0)""",
                    (username, password, name, email, phone, acc))
                conn.commit()
                conn.close()
                return redirect(url_for('login'))
            except sqlite3.IntegrityError:
                error = "이미 사용 중인 아이디입니다."
            conn.close()

    return render_template('register.html', error=error)


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))


# ─────────────────────────────────────────────
# 대시보드
# ─────────────────────────────────────────────
@app.route('/dashboard')
@login_required
def dashboard():
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (session['user_id'],)).fetchone()
    portfolio = conn.execute("""
        SELECT p.stock_code, p.quantity, p.avg_price,
               s.name, s.price AS current_price, s.change_rate,
               (p.quantity * s.price) AS market_value,
               (p.quantity * s.price - p.quantity * p.avg_price) AS profit_loss,
               ROUND((s.price - p.avg_price) / p.avg_price * 100, 2) AS return_rate
        FROM portfolio p JOIN stocks s ON p.stock_code=s.code
        WHERE p.user_id=?
    """, (session['user_id'],)).fetchall()
    txns = conn.execute("""
        SELECT t.*, s.name as stock_name
        FROM transactions t JOIN stocks s ON t.stock_code=s.code
        WHERE t.user_id=? ORDER BY t.created_at DESC LIMIT 10
    """, (session['user_id'],)).fetchall()
    conn.close()

    total_invest = sum(p['quantity'] * p['avg_price'] for p in portfolio)
    total_value = sum(p['market_value'] for p in portfolio)
    total_profit = total_value - total_invest

    return render_template('dashboard.html',
        user=user, portfolio=portfolio, transactions=txns,
        total_invest=total_invest, total_value=total_value, total_profit=total_profit)


# ─────────────────────────────────────────────
# 주식 거래
# ─────────────────────────────────────────────
@app.route('/trading')
@login_required
def trading():
    conn = get_db()
    stocks = conn.execute("SELECT * FROM stocks ORDER BY code").fetchall()
    user = conn.execute("SELECT * FROM users WHERE id=?", (session['user_id'],)).fetchone()
    portfolio = conn.execute("SELECT * FROM portfolio WHERE user_id=?", (session['user_id'],)).fetchall()
    conn.close()
    portfolio_dict = {p['stock_code']: p['quantity'] for p in portfolio}
    return render_template('trading.html', stocks=stocks, user=user, portfolio=portfolio_dict)


@app.route('/api/stock/<code>')
def api_stock(code):
    conn = get_db()
    stock = conn.execute("SELECT * FROM stocks WHERE code=?", (code,)).fetchone()
    conn.close()
    return jsonify(dict(stock)) if stock else (jsonify({'error': '없음'}), 404)


@app.route('/trading/order', methods=['POST'])
@login_required
def trading_order():
    order_type = request.form.get('order_type')
    stock_code = request.form.get('stock_code', '')
    try:
        quantity = int(request.form.get('quantity', 0))
        # [취약점 6: 파라미터 변조] 클라이언트 전송 가격을 그대로 사용 (실제 시세 검증 없음)
        # 공격: price를 1로 바꿔 전송하면 거의 무료로 매수 가능
        price = float(request.form.get('price', 0))
        # [취약점 6: 파라미터 변조] user_id를 폼에서 받아 다른 사용자 명의로 주문 가능
        user_id = int(request.form.get('user_id', session['user_id']))
    except (ValueError, TypeError):
        return jsonify({'success': False, 'message': '잘못된 입력값입니다.'})

    if quantity <= 0 or price <= 0:
        return jsonify({'success': False, 'message': '수량과 가격을 올바르게 입력하세요.'})

    total = price * quantity
    conn = get_db()

    if order_type == 'buy':
        user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        if not user or user['balance'] < total:
            conn.close()
            return jsonify({'success': False, 'message': '잔액이 부족합니다.'})
        conn.execute("UPDATE users SET balance=balance-? WHERE id=?", (total, user_id))
        existing = conn.execute("SELECT * FROM portfolio WHERE user_id=? AND stock_code=?",
                                (user_id, stock_code)).fetchone()
        if existing:
            new_qty = existing['quantity'] + quantity
            new_avg = (existing['avg_price'] * existing['quantity'] + price * quantity) / new_qty
            conn.execute("UPDATE portfolio SET quantity=?,avg_price=? WHERE user_id=? AND stock_code=?",
                         (new_qty, new_avg, user_id, stock_code))
        else:
            conn.execute("INSERT INTO portfolio (user_id,stock_code,quantity,avg_price) VALUES (?,?,?,?)",
                         (user_id, stock_code, quantity, price))
        conn.execute("INSERT INTO transactions (user_id,stock_code,type,quantity,price) VALUES (?,?,?,?,?)",
                     (user_id, stock_code, 'buy', quantity, price))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': f'{quantity}주 매수 완료 (총 {total:,.0f}원)'})

    elif order_type == 'sell':
        existing = conn.execute("SELECT * FROM portfolio WHERE user_id=? AND stock_code=?",
                                (user_id, stock_code)).fetchone()
        if not existing or existing['quantity'] < quantity:
            conn.close()
            return jsonify({'success': False, 'message': '보유 수량이 부족합니다.'})
        conn.execute("UPDATE users SET balance=balance+? WHERE id=?", (total, user_id))
        if existing['quantity'] == quantity:
            conn.execute("DELETE FROM portfolio WHERE user_id=? AND stock_code=?", (user_id, stock_code))
        else:
            conn.execute("UPDATE portfolio SET quantity=quantity-? WHERE user_id=? AND stock_code=?",
                         (quantity, user_id, stock_code))
        conn.execute("INSERT INTO transactions (user_id,stock_code,type,quantity,price) VALUES (?,?,?,?,?)",
                     (user_id, stock_code, 'sell', quantity, price))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': f'{quantity}주 매도 완료 (총 {total:,.0f}원)'})

    conn.close()
    return jsonify({'success': False, 'message': '잘못된 주문 유형입니다.'})


# ─────────────────────────────────────────────
# 공지사항 / 게시판 (XSS)
# ─────────────────────────────────────────────
@app.route('/board')
def board():
    conn = get_db()
    category = request.args.get('category', 'all')
    if category == 'all':
        posts = conn.execute("""
            SELECT p.*, u.name as author_name
            FROM posts p JOIN users u ON p.user_id=u.id
            ORDER BY p.created_at DESC
        """).fetchall()
    else:
        posts = conn.execute("""
            SELECT p.*, u.name as author_name
            FROM posts p JOIN users u ON p.user_id=u.id
            WHERE p.category=? ORDER BY p.created_at DESC
        """, (category,)).fetchall()
    conn.close()
    return render_template('board.html', posts=posts, category=category)


@app.route('/board/write', methods=['GET', 'POST'])
@login_required
def board_write():
    if request.method == 'POST':
        title = request.form.get('title', '')
        # [취약점 3: XSS] 입력값을 HTML 인코딩 없이 DB에 저장
        # 공격 예시: content에 <script>alert(document.cookie)</script> 삽입
        content = request.form.get('content', '')
        category = request.form.get('category', 'general')
        conn = get_db()
        conn.execute("INSERT INTO posts (user_id,title,content,category) VALUES (?,?,?,?)",
                     (session['user_id'], title, content, category))
        conn.commit()
        conn.close()
        return redirect(url_for('board'))
    return render_template('board_write.html')


@app.route('/board/<int:post_id>')
def board_view(post_id):
    conn = get_db()
    conn.execute("UPDATE posts SET views=views+1 WHERE id=?", (post_id,))
    conn.commit()
    post = conn.execute("""
        SELECT p.*, u.name as author_name
        FROM posts p JOIN users u ON p.user_id=u.id WHERE p.id=?
    """, (post_id,)).fetchone()
    if not post:
        conn.close()
        return render_template('404.html'), 404
    comments = conn.execute("""
        SELECT c.*, u.name as author_name
        FROM comments c JOIN users u ON c.user_id=u.id
        WHERE c.post_id=? ORDER BY c.created_at
    """, (post_id,)).fetchall()
    conn.close()
    # [취약점 3: XSS] 템플릿에서 |safe 필터로 HTML 이스케이프 없이 출력
    return render_template('board_view.html', post=post, comments=comments)


@app.route('/board/<int:post_id>/comment', methods=['POST'])
@login_required
def add_comment(post_id):
    # [취약점 3: XSS] 댓글도 동일하게 검증 없이 저장/출력
    content = request.form.get('content', '')
    conn = get_db()
    conn.execute("INSERT INTO comments (post_id,user_id,content) VALUES (?,?,?)",
                 (post_id, session['user_id'], content))
    conn.commit()
    conn.close()
    return redirect(url_for('board_view', post_id=post_id))


# ─────────────────────────────────────────────
# 자료실 (파일 업로드/다운로드)
# ─────────────────────────────────────────────
@app.route('/files')
@login_required
def files():
    conn = get_db()
    file_list = conn.execute("""
        SELECT f.*, u.name as uploader_name
        FROM files f JOIN users u ON f.user_id=u.id
        ORDER BY f.created_at DESC
    """).fetchall()
    conn.close()
    return render_template('files.html', files=file_list)


@app.route('/files/upload', methods=['POST'])
@login_required
def upload_file():
    if 'file' not in request.files:
        return redirect(url_for('files'))
    file = request.files['file']
    description = request.form.get('description', '')
    if file and file.filename:
        # [취약점 5: 파일 업로드]
        # - 확장자/MIME 검증 없음 → .php, .py, .exe 등 실행 파일 업로드 가능
        # - 원본 파일명 그대로 저장 → 경로 조작(../../) 가능
        filename = file.filename
        save_path = os.path.join(UPLOAD_FOLDER, filename)
        file.save(save_path)
        conn = get_db()
        conn.execute("INSERT INTO files (user_id,filename,description) VALUES (?,?,?)",
                     (session['user_id'], filename, description))
        conn.commit()
        conn.close()
    return redirect(url_for('files'))


@app.route('/files/download')
@login_required
def download_file():
    # [취약점 5: 파일 다운로드 - Path Traversal]
    # 경로 검증 없이 파일명을 그대로 사용
    # 공격 예시: /files/download?file=../securities.db
    #            /files/download?file=../app.py
    filename = request.args.get('file', '')
    if not filename:
        return "파일명이 지정되지 않았습니다.", 400
    file_path = os.path.normpath(os.path.join(os.getcwd(), UPLOAD_FOLDER, filename))
    try:
        return send_file(file_path, as_attachment=True,
                         download_name=os.path.basename(filename))
    except Exception:
        return "파일을 찾을 수 없습니다.", 404


# ─────────────────────────────────────────────
# 계좌 이체 (CSRF)
# ─────────────────────────────────────────────
@app.route('/transfer', methods=['GET', 'POST'])
@login_required
def transfer():
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (session['user_id'],)).fetchone()
    message = None

    if request.method == 'POST':
        # [취약점 4: CSRF] CSRF 토큰 없이 상태 변경 처리
        # 공격자가 별도 웹페이지에서 이 POST 요청을 위조 가능
        # /csrf_attack 페이지에서 시연 가능
        to_account = request.form.get('to_account', '').strip()
        memo = request.form.get('memo', '')
        try:
            amount = float(request.form.get('amount', 0))
        except ValueError:
            amount = 0

        if amount <= 0:
            message = {'type': 'danger', 'text': '이체 금액을 올바르게 입력해주세요.'}
        elif user['balance'] < amount:
            message = {'type': 'danger', 'text': '잔액이 부족합니다.'}
        else:
            target = conn.execute("SELECT * FROM users WHERE account_number=?",
                                  (to_account,)).fetchone()
            if not target:
                message = {'type': 'danger', 'text': '존재하지 않는 계좌번호입니다.'}
            elif target['id'] == session['user_id']:
                message = {'type': 'danger', 'text': '자신의 계좌로는 이체할 수 없습니다.'}
            else:
                conn.execute("UPDATE users SET balance=balance-? WHERE id=?",
                             (amount, session['user_id']))
                conn.execute("UPDATE users SET balance=balance+? WHERE id=?",
                             (amount, target['id']))
                conn.execute("""INSERT INTO transfer_history
                    (from_user_id,to_user_id,amount,memo) VALUES (?,?,?,?)""",
                    (session['user_id'], target['id'], amount, memo))
                conn.commit()
                user = conn.execute("SELECT * FROM users WHERE id=?",
                                    (session['user_id'],)).fetchone()
                message = {'type': 'success',
                           'text': f"{target['name']}님께 {amount:,.0f}원 이체 완료"}

    history = conn.execute("""
        SELECT th.*, u1.name as from_name, u1.account_number as from_acc,
               u2.name as to_name, u2.account_number as to_acc
        FROM transfer_history th
        JOIN users u1 ON th.from_user_id=u1.id
        JOIN users u2 ON th.to_user_id=u2.id
        WHERE th.from_user_id=? OR th.to_user_id=?
        ORDER BY th.created_at DESC LIMIT 10
    """, (session['user_id'], session['user_id'])).fetchall()

    conn.close()
    return render_template('transfer.html', user=user, message=message, history=history)


@app.route('/csrf_attack')
def csrf_attack():
    # CSRF 공격 시연 페이지 (공격자 관점)
    target_account = request.args.get('target_account', '')
    amount = request.args.get('amount', '1000000')
    return render_template('csrf_demo.html', target_account=target_account, amount=amount)


# ─────────────────────────────────────────────
# 네트워크 진단 (OS 커맨드 인젝션)
# ─────────────────────────────────────────────
@app.route('/tools', methods=['GET', 'POST'])
@login_required
def tools():
    result = None
    command_used = None
    is_windows = platform.system() == 'Windows'

    if request.method == 'POST':
        tool = request.form.get('tool', 'ping')
        # [취약점 2: OS 커맨드 인젝션] 사용자 입력을 셸 명령에 직접 삽입
        # 공격 예시 (Windows): 8.8.8.8 & whoami
        #                      8.8.8.8 & type C:\Windows\win.ini
        # 공격 예시 (Linux):   8.8.8.8; id
        #                      8.8.8.8 | cat /etc/passwd
        target = request.form.get('target', '').strip()
        if not target:
            result = "대상 주소를 입력해주세요."
        else:
            if tool == 'ping':
                cmd = f"ping -n 4 {target}" if is_windows else f"ping -c 4 {target}"
            elif tool == 'nslookup':
                cmd = f"nslookup {target}"
            elif tool == 'tracert':
                cmd = f"tracert -h 10 {target}" if is_windows else f"traceroute -m 10 {target}"
            else:
                result = "지원하지 않는 도구입니다."
                return render_template('tools.html', result=result)

            command_used = cmd
            try:
                output = subprocess.check_output(
                    cmd, shell=True, stderr=subprocess.STDOUT,
                    timeout=20,
                    encoding='cp949' if is_windows else 'utf-8',
                    errors='replace'
                )
                result = output
            except subprocess.TimeoutExpired:
                result = "명령 실행 시간 초과 (20초)"
            except subprocess.CalledProcessError as e:
                result = e.output or str(e)
            except Exception as e:
                result = f"오류: {e}"

    return render_template('tools.html', result=result, command_used=command_used)


# ─────────────────────────────────────────────
# 내 정보 (URL 접근제한 미흡)
# ─────────────────────────────────────────────
@app.route('/profile')
@login_required
def profile():
    # [취약점 7: URL 접근제한 미흡]
    # user_id 파라미터 변조로 타인의 정보 열람 가능
    # 공격 예시: /profile?user_id=1 → 관리자 계정 정보 조회
    user_id = request.args.get('user_id', session['user_id'])
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not user:
        conn.close()
        return "사용자를 찾을 수 없습니다.", 404
    portfolio = conn.execute("""
        SELECT p.*, s.name, s.price
        FROM portfolio p JOIN stocks s ON p.stock_code=s.code
        WHERE p.user_id=?
    """, (user_id,)).fetchall()
    conn.close()
    return render_template('profile.html', user=user, portfolio=portfolio)


# ─────────────────────────────────────────────
# 관리자 (URL 접근제한 미흡)
# ─────────────────────────────────────────────
@app.route('/admin')
@login_required
def admin():
    # [취약점 7: URL 접근제한 미흡]
    # 로그인만 확인하고 is_admin 권한 검증 없음
    # 일반 사용자도 /admin 직접 접근 가능
    conn = get_db()
    users = conn.execute("SELECT * FROM users ORDER BY id").fetchall()
    posts_count = conn.execute("SELECT COUNT(*) as c FROM posts").fetchone()['c']
    transfer_sum = conn.execute("SELECT COALESCE(SUM(amount),0) as s FROM transfer_history").fetchone()['s']
    stats = {
        'total_users': len(users),
        'total_balance': sum(u['balance'] for u in users),
        'posts_count': posts_count,
        'transfer_sum': transfer_sum,
    }
    conn.close()
    return render_template('admin/index.html', users=users, stats=stats)


@app.route('/admin/users')
@login_required
def admin_users():
    # [취약점 7] 권한 확인 없음
    conn = get_db()
    users = conn.execute("SELECT * FROM users ORDER BY id").fetchall()
    conn.close()
    return render_template('admin/users.html', users=users)


@app.route('/admin/edit_user', methods=['POST'])
@login_required
def admin_edit_user():
    uid = request.form.get('user_id')
    balance = request.form.get('balance', 0)
    is_admin = request.form.get('is_admin', 0)
    conn = get_db()
    conn.execute("UPDATE users SET balance=?,is_admin=? WHERE id=?", (balance, is_admin, uid))
    conn.commit()
    conn.close()
    return redirect(url_for('admin_users'))


@app.route('/admin/delete_user', methods=['POST'])
@login_required
def admin_delete_user():
    uid = request.form.get('user_id')
    if uid and int(uid) != session['user_id']:
        conn = get_db()
        conn.execute("DELETE FROM users WHERE id=?", (uid,))
        conn.commit()
        conn.close()
    return redirect(url_for('admin_users'))


# ─────────────────────────────────────────────
# 취약점 힌트 페이지
# ─────────────────────────────────────────────
@app.route('/vuln-hints')
def hints():
    return render_template('hints.html')


if __name__ == '__main__':
    if not os.path.exists(DATABASE):
        print("데이터베이스 초기화 중...")
        init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
