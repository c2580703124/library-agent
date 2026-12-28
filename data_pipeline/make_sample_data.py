"""A 的 MySQL 书目联调预览。默认仅生成本地 CSV，不连接数据库。"""
import argparse
import csv
import getpass
from pathlib import Path
from collections import Counter
from shared.constants import BOOK_CATEGORIES

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/intermediate/sample_100.csv'
# 仅限本次 works.csv。缺少可靠初始映射的书不参加这次样例筛选。
TOPICS = {
    '计算机': ['编程'],
    '文学小说': ['中国文学', '外国文学', '经典名著', '推理', '青春文学', '武侠小说'],
    '历史传记': ['历史文化', '传记回忆录'],
    '心理成长': ['心理学', '人际沟通'],
    '经济理财': ['投资', '经济学'],
    '社会科学': ['社会文化'],
    '艺术设计': ['用户体验设计', '绘本漫画'],
    '生活科普': ['生活方式', '家庭教育'],
}
SPECIAL = {
    '科幻奇幻': '三体 三体Ⅱ 三体Ⅲ 地光 海底两万里 时间旅行者的妻子',
    '哲学宗教': '人生的智慧 人论 悲剧的诞生 西方哲学史',
    '自然科学': '发现之旅 国家地理终极观星指南',
    '商业管理': '认识商业（插图修订第10版） 谈判是什么 人人都是产品经理',
    '生活科普': '食物与厨艺：蔬·果·香料·谷物',
    '社会科学': '乌合之众 娱乐至死 自由在高处',
    '历史传记': '光荣与梦想 紫禁城的黄昏 史记（全十册） 明朝那些事儿（1-9）',
    '计算机': '浪潮之巅',
    '文学小说': '乌衣巷',
}


def sample():
    with (ROOT/'data/recommend/works.csv').open(encoding='utf-8-sig', newline='') as f:
        works = list(csv.DictReader(f))
    with (ROOT/'data/recommend/ratings.csv').open(encoding='utf-8-sig', newline='') as f:
        train = [r for r in csv.DictReader(f) if r['split']=='train']
    stars, counts = Counter(), Counter()
    for r in train:
        stars[r['work_id']] += int(r['star'])
        counts[r['work_id']] += 1
    mean = 2 * sum(stars.values()) / len(train)
    m = 20  # 样本训练评分的平滑参数，非全站评价人数阈值
    by_tag = {t:c for c, tags in TOPICS.items() for t in tags}
    by_title = {t:c for c, titles in SPECIAL.items() for t in titles.split()}
    candidates = []
    for x in works:
        wid, title = x['work_id'], x['book_name']
        cat = by_title.get(title, by_tag.get(x['primary_tag']))
        n = counts[wid]
        assert n == int(x['train_count'])
        if not cat or x['item_type']!='book' or not n or not x['author']:
            continue
        candidates.append(dict(raw_id=int(wid), title=title, author=x['author'],
                               publisher=x['publisher'], publish_year=x['pub_year'] or None,
                               rating=round(2*stars[wid]/n, 1), rating_count=n,
                               weighted_score=round((2*stars[wid]+m*mean)/(n+m), 4),
                               category=cat, summary=x['description'], cover_url=x['cover_url']))
    candidates.sort(key=lambda x: (-x['weighted_score'], x['raw_id']))
    # 每类先选至多 5 本，再按加权分补到 100 本。
    chosen = {}
    for cat in BOOK_CATEGORIES:
        for row in [x for x in candidates if x['category']==cat][:5]:
            chosen[row['raw_id']] = row
    for row in candidates:
        if len(chosen)==100:
            break
        chosen[row['raw_id']] = row
    rows = [dict(id=i, **row) for i,row in enumerate(sorted(chosen.values(), key=lambda x:x['raw_id']),1)]
    assert len(rows)==100 and {x['category'] for x in rows}==set(BOOK_CATEGORIES)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open('w',encoding='utf8',newline='') as f:
        w = csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(OUT, len(rows), Counter(x['category'] for x in rows))
    return rows


def import_preview(rows, user):
    import pymysql
    conn = pymysql.connect(host='127.0.0.1', port=3306, user=user,
                           password=getpass.getpass('MySQL password: '), charset='utf8mb4')
    try:
        with conn.cursor() as cur:
            cur.execute('CREATE DATABASE IF NOT EXISTS library_a_demo CHARACTER SET utf8mb4')
            cur.execute('USE library_a_demo')
            # 仅首次创建，表已存在时直接报错，避免覆盖其他人的内容。
            cur.execute("""CREATE TABLE books (
                id INT PRIMARY KEY, raw_id INT UNIQUE NOT NULL, title TEXT NOT NULL,
                author TEXT NOT NULL, publisher TEXT, publish_year INT, price TEXT,
                rating DECIMAL(3,1) NOT NULL, rating_count INT NOT NULL,
                weighted_score DECIMAL(6,4) NOT NULL, category VARCHAR(32) NOT NULL,
                tags JSON NOT NULL, summary TEXT NOT NULL, cover_url TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_rank(weighted_score), INDEX idx_category(category)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
            fields = ','.join(rows[0])
            params = ','.join(['%s']*len(rows[0]))
            cur.executemany(f"INSERT INTO books ({fields},tags) VALUES ({params},JSON_ARRAY())",
                            [tuple(x.values()) for x in rows])
            cur.execute('SELECT COUNT(*), COUNT(DISTINCT category) FROM books')
            if cur.fetchone() != (100,12):
                raise ValueError('写入数量异常')
            cur.execute('SELECT title,weighted_score FROM books ORDER BY weighted_score DESC,id LIMIT 5')
            print(cur.fetchall())
        conn.commit()
    finally:
        conn.close()


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--import-mysql', action='store_true')
    parser.add_argument('--user', default='root')
    args = parser.parse_args()
    data = sample()
    if args.import_mysql:
        import_preview(data,args.user)
