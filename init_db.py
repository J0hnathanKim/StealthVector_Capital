import sqlite3
import os
import random

DATABASE = 'securities.db'

def init_db():
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()

    c.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            account_number TEXT UNIQUE,
            balance REAL DEFAULT 10000000,
            is_admin INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS stocks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            price REAL NOT NULL,
            change_rate REAL DEFAULT 0,
            market_cap TEXT,
            sector TEXT,
            description TEXT
        );

        CREATE TABLE IF NOT EXISTS portfolio (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            stock_code TEXT,
            quantity INTEGER,
            avg_price REAL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            stock_code TEXT,
            type TEXT,
            quantity INTEGER,
            price REAL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            category TEXT DEFAULT 'notice',
            views INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER,
            user_id INTEGER,
            content TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            filename TEXT NOT NULL,
            description TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS transfer_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            from_user_id INTEGER,
            to_user_id INTEGER,
            amount REAL,
            memo TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
    ''')

    # Admin
    admin_acc = f"9999-{random.randint(100000,999999)}-{random.randint(10,99)}"
    c.execute("INSERT OR IGNORE INTO users (username,password,name,email,phone,account_number,balance,is_admin) VALUES (?,?,?,?,?,?,?,?)",
              ('admin','admin1234','관리자','admin@zerodaycapital.com','02-1234-5678',admin_acc,999999999,1))

    # Sample users
    sample_users = [
        ('kim_invest','pass1234','김투자','kim@example.com','010-1234-5678',f"1234-{random.randint(100000,999999)}-{random.randint(10,99)}",52000000,0),
        ('lee_trader','pass1234','이트레이더','lee@example.com','010-2345-6789',f"5678-{random.randint(100000,999999)}-{random.randint(10,99)}",31500000,0),
        ('park_stock','pass1234','박주식','park@example.com','010-3456-7890',f"9012-{random.randint(100000,999999)}-{random.randint(10,99)}",18700000,0),
    ]
    for u in sample_users:
        c.execute("INSERT OR IGNORE INTO users (username,password,name,email,phone,account_number,balance,is_admin) VALUES (?,?,?,?,?,?,?,?)", u)

    # Stocks
    stocks = [
        ('SBR001','Zeroday Holdings',85400,2.34,'12.3조','IT/금융','Zeroday 그룹의 지주회사'),
        ('SBR002','StealthVector Capital',42800,-0.93,'8.7조','금융','국내 TOP5 증권사'),
        ('TEC001','제로데이테크',156700,4.12,'23.1조','IT','AI/클라우드 전문기업'),
        ('TEC002','제로데이반도체',78900,1.56,'45.2조','반도체','파운드리 전문업체'),
        ('BIO001','제로데이바이오',234500,-2.18,'5.6조','바이오','신약개발 전문기업'),
        ('ENE001','제로데이에너지',45600,0.88,'9.8조','에너지','재생에너지 전문기업'),
        ('FIN001','제로데이파이낸스',67800,1.23,'15.4조','금융','종합금융그룹'),
        ('MFG001','제로데이제조',89100,-0.45,'11.2조','제조','스마트팩토리 선도기업'),
        ('COM001','제로데이커머스',123400,3.67,'18.9조','IT/커머스','이커머스 플랫폼 1위'),
        ('MED001','제로데이헬스케어',56700,0.12,'7.3조','의료','디지털헬스케어 기업'),
        ('CAR001','제로데이자동차',187600,-1.34,'38.5조','자동차','전기차 전환 가속화'),
        ('CHE001','제로데이화학',43200,0.69,'6.1조','화학','친환경소재 전문'),
    ]
    for s in stocks:
        c.execute("INSERT OR IGNORE INTO stocks (code,name,price,change_rate,market_cap,sector,description) VALUES (?,?,?,?,?,?,?)", s)

    # Sample portfolio for kim_invest (user id 2)
    c.execute("SELECT id FROM users WHERE username='kim_invest'")
    kim = c.fetchone()
    if kim:
        portfolio = [('TEC001',50,148000),('SBR001',100,81000),('BIO001',10,250000)]
        for p in portfolio:
            c.execute("INSERT OR IGNORE INTO portfolio (user_id,stock_code,quantity,avg_price) VALUES (?,?,?,?)",
                      (kim[0],)+p)

    # Sample posts
    posts = [
        (1,'notice','2025년 1분기 실적 발표 안내',
         '안녕하세요, StealthVector Capital입니다.<br><br>2025년 1분기 실적 발표 일정을 안내드립니다.<br><br><b>■ 일시:</b> 2025년 4월 30일(수) 오후 2시<br><b>■ 장소:</b> 여의도 본사 2층 대강당<br><b>■ 예상 주요 지표</b><br>- 영업이익: 전년 동기 대비 +23.4% 증가<br>- 순이익: 3,840억원 (잠정)<br>- AUM: 42조원 돌파<br><br>투자자 여러분의 많은 관심 부탁드립니다.'),
        (1,'notice','MTS 앱 v4.1 업데이트 안내',
         'StealthVector Capital MTS 앱이 v4.1로 업데이트되었습니다.<br><br><b>■ 주요 변경사항</b><br>- AI 기반 종목 추천 기능 추가<br>- 실시간 차트 성능 개선 (렌더링 속도 40% 향상)<br>- 다크모드 지원<br>- 생체인증 간편 로그인 개선<br><br>앱스토어 / 플레이스토어에서 업데이트해주세요.'),
        (1,'notice','개인정보 처리방침 개정 안내',
         'StealthVector Capital은 개인정보 처리방침을 2025년 4월 1일부로 개정하였습니다.<br><br>주요 변경사항은 홈페이지 개인정보 처리방침 페이지에서 확인하실 수 있습니다.'),
        (1,'invest','2025년 2분기 IT섹터 전망',
         '<h5>AI 반도체 수요 지속 증가 전망</h5><p>글로벌 AI 투자 확대에 따라 고대역폭 메모리(HBM) 수요가 지속 증가할 것으로 예상됩니다.</p><p>핵심 관심 종목: 제로데이반도체(TEC002), 제로데이테크(TEC001)</p><p>목표주가 상향 조정 예정.</p>'),
        (1,'invest','바이오 섹터 투자 전략 리포트',
         '<h5>신약 임상 3상 진입 종목 집중 모니터링</h5><p>제로데이바이오(BIO001)의 항암제 파이프라인이 FDA 임상 3상 진입에 따라 모멘텀 강화가 예상됩니다.</p>'),
    ]
    for p in posts:
        c.execute("INSERT OR IGNORE INTO posts (user_id,category,title,content) VALUES (?,?,?,?)", p)

    # Sample files in uploads dir
    sample_files = [
        ('투자설명서_2025Q1.pdf', '2025년 1분기 투자설명서'),
        ('약관_전자금융거래.pdf', '전자금융거래 이용약관'),
        ('수수료_안내문.pdf', '거래 수수료 안내'),
    ]
    os.makedirs('uploads', exist_ok=True)

    for fname, desc in sample_files:
        fpath = os.path.join('uploads', fname)
        if not os.path.exists(fpath):
            with open(fpath, 'wb') as f:
                f.write(b'%PDF-1.4\nSample PDF content for ' + fname.encode() + b'\n')
        c.execute("SELECT id FROM users WHERE id=1")
        admin = c.fetchone()
        if admin:
            c.execute("INSERT OR IGNORE INTO files (user_id,filename,description) VALUES (?,?,?)",
                      (1, fname, desc))

    conn.commit()
    conn.close()
    print("DB init complete!")
    print("=" * 40)
    print("Accounts:")
    print("  admin / admin1234  (admin)")
    print("  kim_invest / pass1234")
    print("  lee_trader / pass1234")
    print("=" * 40)

if __name__ == '__main__':
    init_db()
