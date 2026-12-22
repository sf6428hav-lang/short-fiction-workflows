'''重建两份上传文件与 ZIP。只使用同目录的模板及既有的 263 条梗库。'''
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import re

HERE = Path(__file__).resolve().parent
TEST = HERE.parent / 'Gemini测试'
OUT = TEST / '导语分步工作流_V1.1_修正版'
TROPES = TEST / '对比教学修订候选' / '导语创作梗库_263条_Gemini版.txt'
ARCHIVE = TEST / '导语分步工作流_V1.1_修正版_Gemini版.zip'


def read(path):
    return path.read_text(encoding='utf-8-sig').strip()


def package():
    first = read(HERE / '第一轮主提示词_LangGPT.txt')
    second = read(HERE / '第二轮成稿_LangGPT.txt')
    library = read(HERE / '创意知识库.txt')
    tropes = read(TROPES)
    codes = re.findall(r'^(B?\d+)｜', tropes, re.M)
    factors = re.findall(r'^([^#\s｜]+)｜', library, re.M)
    if len(codes) != 263 or len(set(codes)) != 263:
        raise ValueError('检查梗库条数与编号')
    if len(factors) != 23 or len(set(factors)) != 23:
        raise ValueError('检查因子是否有漏项或重复')
    for marker, body in [('{{创意库}}', library), ('{{梗库}}', tropes)]:
        if first.count(marker) != 1:
            raise ValueError('检查模板插入位置 ' + marker)
        first = first.replace(marker, body)
    if '{{' in first + second or '}}' in first + second:
        raise ValueError('还有未填内容')
    OUT.mkdir(exist_ok=True)
    files = {}
    for name, body in [('1_构思.txt', first), ('2_成稿.txt', second)]:
        data = (body + '\n').replace('\n', '\r\n').encode('utf-8')
        (OUT / name).write_bytes(data)
        files[f'{OUT.name}/{name}'] = data
    files['先读我.md'] = (HERE / '先读我.md').read_bytes()
    with ZipFile(ARCHIVE, 'w', compression=ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    with ZipFile(ARCHIVE) as z:
        if z.testzip() or any(z.read(k) != v for k, v in files.items()):
            raise ValueError('压缩包回读不一致')
    print(f'{len(codes)} 条梗，{len(factors)} 条因子，解压核对无误。')


if __name__ == '__main__':
    package()
