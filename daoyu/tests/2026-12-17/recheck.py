"""复算本次归档。只检查可观察的文本和文件，不给文学性或原创性打分。"""
from pathlib import Path
import hashlib
import re
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]  # daoyu
FEEDBACK = HERE / '回稿'
LIVE = HERE / 'V6.13'
EARLIER = HERE / '历史提示词'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return path.read_text(encoding='utf-8-sig')


def one(path, pattern):
    matches = list(path.glob(pattern))
    require(len(matches) == 1, f'{pattern} 匹配到 {len(matches)} 个文件')
    return matches[0]


def size(line):
    return len(''.join(line.split()))


def blocks(doc):
    """只读【版本】后正文，过滤 Markdown 标注、分隔行和手估数字。"""
    items = []
    for item in re.split(r'(?m)^(?:###\s*)?【版本(?=\d+】)', doc)[1:]:
        header, body = item.split('\n', 1)
        title = header.split('】', 1)[1].strip()
        lines = []
        for raw in body.splitlines():
            s = raw.strip()
            if not s or s.startswith('**导语正文'):
                continue
            if s.startswith(('---', '（本版字数', '```', '## ', '（注：')):
                break
            lines.append(s)
        require(lines and '×' in title, f'标题或正文异常 {title}')
        items.append((title, lines))
    return items


def grams(lines):
    # 只做汉字窗口提示，跨标点、跨行可能命中，不作语义判定。
    t = re.sub(r'[^\u4e00-\u9fff]', '', ''.join(lines))
    return {t[i:i+4] for i in range(len(t)-3)}


def audit_data():
    runs = {'A': blocks(read(ROOT / 'tests' / '旧版Gemini五版_未加创意库.txt'))}
    bcd = read(ROOT / 'research' / '交接附录_出售记忆_BCD三轮成稿.md')
    for part in re.split(r'(?m)^## (?=[BCD] 轮)', bcd)[1:]:
        runs[part[0]] = blocks(part)
    for key in 'EFGHX':
        runs[key] = blocks(read(one(FEEDBACK, key + '_*.txt')))
    require(''.join(runs) == 'ABCDEFGHX', '缺少一轮')
    # 这六处由人工阅读上下文判定。只对本批原稿成立。
    written = {('A1', 7), ('A1', 8), ('A1', 18), ('A1', 19),
               ('X2', 14), ('X2', 15)}
    excluded = set()
    source = grams(read(ROOT / 'tests' / '出售记忆_对标导语.txt'))
    total_quotes = no_quotes = long_lines = too_long = 0
    positions = []
    for k, drafts in runs.items():
        require(len(drafts) == 5, f'{k} 未识别出五篇')
        pos, lengths, longest, excess, tropes = [], [], [], 0, []
        for i, (title, lines) in enumerate(drafts, 1):
            q = []
            for j, line in enumerate(lines, 1):
                if re.search('“[^”]+”', line):
                    mark = (k+str(i), j)
                    if mark in written:
                        excluded.add(mark)
                    else:
                        q.append(j)
            pos.append(q)
            lengths.append(sum(map(size, lines)))
            longest.append(max(map(size, lines)))
            excess += sum(size(s)>40 for s in lines)
            if '预约亲情' in title:
                tropes.append(i)
        print(k, '字数', lengths, '最长行', longest, '超长行数', excess,
              '台词行', pos, '合计', sum(map(len, pos)), '预约亲情', tropes)
        if k == 'H':
            require(pos == [[8, 10]] * 5, 'H 台词位置有变化')
            require(lengths == [421,425,437,439,415] and longest == [40,34,35,32,34],
                    'H 轮转录校验不符')
            print('H 各篇非空正文行数', [len(ls) for _,ls in drafts])
            print('H 对原稿汉字四字窗口', [sorted(grams(ls) & source) for _,ls in drafts])
        if k in 'ABCDEFGH':
            require(len(tropes)==1, f'{k} 标题已变')
            positions.extend(tropes)
            total_quotes += sum(map(len, pos))
            no_quotes += pos.count([])
            long_lines += excess
            too_long += sum(n > 500 for n in lengths)
        if k == 'X':
            require(list(map(len, pos)) == [7,2,5,3,5], 'X 轮台词位置需复核')
    require((total_quotes,no_quotes,long_lines,too_long)==(46,14,12,8), 'A–H 统计有变化')
    print('A–H 台词行、无台词篇数、超长行、超长篇数', total_quotes,no_quotes,long_lines,too_long)
    print('A–H 预约亲情所在版次', positions)
    require(excluded == written, '书面引号位置有变，请重读原文')
    excerpts = re.findall(r'【([GHX]) · 保留】\n(.*?)\n本篇问题', read(
            FEEDBACK/'GHX_拆解节选.txt'), re.S)
    require([tag for tag,_ in excerpts]==list('GHX'), '拆解节选未正确解析')
    for tag, text in excerpts:
        print(tag, '带跨块箭头条数', sum('→' in s for s in text.splitlines()),
              '带亲口条数', sum('亲口' in s for s in text.splitlines()))
    for k in ['G','H']:
        print(k, '五篇末行', [s[-1] for _,s in runs[k]])


def audit_files():
    latest = sorted(LIVE.iterdir())
    require(len(latest)==3 and all(p.suffix=='.txt' for p in latest), '最新三件套不符')
    packs = sorted((HERE / '原始测试包').glob('*.zip'))
    require(len(packs)==4, '预期四个实存压缩包')
    lib = one(LIVE, '*263条*')
    require(lib.read_bytes()==(ROOT/'current'/lib.name).read_bytes(), '与归档时正式梗库不同')
    require(len(re.findall(r'(?m)^B?\d+｜',read(lib)))==263,'梗库条数异常')
    for z in packs:
        with zipfile.ZipFile(z) as f:
            require(f.testzip() is None and len(f.namelist())==3, z.name)
            names = f.namelist()
            require(len(set(names))==3 and all(Path(n).name==n and n.endswith('.txt')
                    for n in names), '包内路径或文件名异常')
            require(all(n in names for n in [p.name for p in latest if p.name.startswith('导语')]),
                    '附件缺失')
            for n in names:
                p = (LIVE/n) if (LIVE/n).exists() else (EARLIER/n)
                require(f.read(n)==p.read_bytes(), f'{z.name} 内容不符 {n}')
        print(z.name, hashlib.sha256(z.read_bytes()).hexdigest())
    texts = [read(one(EARLIER,'*6.10*')),read(one(EARLIER,'*6.11_Lang*')),
             read(one(EARLIER,'*校正*')),read(one(EARLIER,'*6.12*')),
             read(one(LIVE,'*6.13*'))]
    print('主提示词去空白字符数', list(map(size,texts)))
    versions = [doc.splitlines() for doc in texts]
    e,f = versions[1:3]
    diffs = [i for i,(u,v) in enumerate(zip(e,f),1) if u != v]
    require(len(e)==len(f) and diffs==[17,43,51,60,88,89,107], '两版 V6.11 变化异常')
    require(e[2:14]==f[2:14], 'V6.11 两版的防火墙不同')
    require(len({v[52] for v in versions[:4]})==1, '早期第 53 行有变化')
    require(len({v[59] for v in versions[2:]})==1, 'F–H 第 60 行有变化')
    print('V6.11 原版与校正版不同行号',diffs,'防火墙相同。V6.10 至 V6.12 第 53 行相同。F–H 第 60 行相同。')
    a,b = texts[-2:]
    require(a.split('## Examples',1)[1]==b.split('## Examples',1)[1], '手写示范有变化')
    x,y=a.splitlines(),b.splitlines()
    require(len(x)==len(y)==169, '行结构有变，请重查')
    changes=[i for i,(left,right) in enumerate(zip(x,y),1) if left!=right]
    print('V6.12 → V6.13 不同行数',len(changes),'行号',changes)
    for i in [39,40,47,53,88,107,126]:
        require(i in changes, f'变更行异常 {i}')


if __name__=='__main__':
    audit_files()
    audit_data()

