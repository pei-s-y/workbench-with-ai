"""Publish the standalone user guide without changing the program or short guide."""
from pathlib import Path
import hashlib, html, re

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'delivery/工作台中期测试版-2026-11-18-x64'
SOURCE=ROOT/'docs/工作台使用说明书.md'

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def inline(text):
    tokens=re.split(r'(`[^`]+`|\*\*[^*]+\*\*)',text)
    result=[]
    for token in tokens:
        if token.startswith('`') and token.endswith('`'):result.append('<code>'+html.escape(token[1:-1])+'</code>')
        elif token.startswith('**') and token.endswith('**'):result.append('<strong>'+html.escape(token[2:-2])+'</strong>')
        else:result.append(html.escape(token))
    return ''.join(result)

def main():
    protected=[OUT/'WorkbenchPreview-Setup-x64.exe',OUT/'测试版使用说明.md',*OUT.glob('*.zip')]
    before={path:digest(path) for path in protected}
    source=SOURCE.read_text(encoding='utf-8-sig')
    forbidden=['甲方','乙方','交付','客户','委托','外包','验收','中期','run.bat','setup.bat']
    for word in forbidden:
        if word in source:raise ValueError('Unexpected wording in guide: '+word)
    assert not re.search(r'(?m)^#{1,3} .*安装',source)
    assert source.startswith('# 工作台使用说明书')
    lines=source.splitlines();parts=[];toc=[];index=0
    while index<len(lines):
        line=lines[index].strip()
        if not line:index+=1;continue
        heading=re.match(r'^(#{1,3}) (.+)$',line)
        if heading:
            level=len(heading[1]);text=heading[2];ident=''
            if level==2:
                number=len(toc)+1;ident=f' id="section-{number:02d}"';toc.append((number,text))
            parts.append(f'<h{level}{ident}>{inline(text)}</h{level}>');index+=1;continue
        if line.startswith('|'):
            rows=[]
            while index<len(lines) and lines[index].strip().startswith('|'):
                row=[cell.strip() for cell in lines[index].strip().strip('|').split('|')]
                if not all(re.fullmatch(r':?-{2,}:?',cell) for cell in row):rows.append(row)
                index+=1
            assert rows and all(len(row)==len(rows[0]) for row in rows),'Uneven table columns'
            parts.append('<table><thead><tr>'+''.join('<th>'+inline(cell)+'</th>' for cell in rows[0])+'</tr></thead><tbody>')
            for row in rows[1:]:parts.append('<tr>'+''.join('<td>'+inline(cell)+'</td>' for cell in row)+'</tr>')
            parts.append('</tbody></table>');continue
        ordered=re.match(r'^(\d+)\. (.+)$',line)
        unordered=line.startswith('- ')
        if ordered or unordered:
            tag='ol' if ordered else 'ul';start=f' start="{ordered[1]}"' if ordered and ordered[1]!='1' else ''
            parts.append(f'<{tag}{start}>')
            while index<len(lines):
                item=lines[index].strip();match=re.match(r'^\d+\. (.+)$',item) if ordered else re.match(r'^- (.+)$',item)
                if not match:break
                parts.append('<li>'+inline(match[1])+'</li>');index+=1
            parts.append(f'</{tag}>');continue
        paragraph=[line];index+=1
        while index<len(lines) and lines[index].strip() and not re.match(r'^(#{1,3} |\||\d+\. |- )',lines[index].strip()):
            paragraph.append(lines[index].strip());index+=1
        parts.append('<p>'+inline(' '.join(paragraph))+'</p>')
    assert len(toc)==19
    # Contents follows the introductory paragraphs and precedes the first chapter.
    nav='<nav class="contents" aria-label="目录"><h2>目录</h2><ol>'+''.join(
        f'<li><a href="#section-{number:02d}">{html.escape(text)}</a></li>' for number,text in toc)+'</ol></nav>'
    content='\n'.join(parts)
    content=content.replace('<h2 id="section-01">',nav+'<h2 id="section-01">',1)
    css='''
    :root{color-scheme:light}*{box-sizing:border-box}html{scroll-behavior:smooth}
    body{margin:0;background:#f2f0ec;color:#24211e;font:16px/1.85 "Microsoft YaHei","Noto Sans CJK SC",sans-serif}
    article{max-width:1030px;margin:32px auto;padding:48px 62px 64px;background:#fff}
    h1{font-size:32px;line-height:1.45;color:#111;margin:0 0 16px;font-weight:700}
    h2{font-size:24px;line-height:1.6;margin:42px 0 16px;scroll-margin-top:20px}
    h3{font-size:18px;line-height:1.6;margin:26px 0 10px}p{margin:12px 0}
    ul,ol{padding-left:1.8em;margin:12px 0 18px}li{padding-left:.2em;margin:7px 0}
    table{width:100%;border-collapse:collapse;margin:18px 0 24px;table-layout:auto;font-size:14px;line-height:1.75}
    th,td{border:1px solid #d9d9d9;padding:10px 12px;vertical-align:middle;text-align:left;overflow-wrap:anywhere}
    th{background:#eeeae4;color:#24211e;font-weight:700}tbody tr:nth-child(even){background:#faf9f7}
    th:first-child,td:first-child{min-width:100px}code{font:0.94em Consolas,"Microsoft YaHei",monospace;overflow-wrap:anywhere}
    .contents{margin:32px 0 40px}.contents h2{margin-top:20px}.contents ol{columns:2;column-gap:40px;list-style:none;padding:0}
    .contents li{break-inside:avoid;margin:0 0 10px;padding:0}.contents a{color:#5c4935;text-decoration:none}.contents a:hover{text-decoration:underline}
    .tools{position:fixed;right:22px;bottom:20px}button{background:#5c4935;color:white;border:0;border-radius:5px;padding:11px 18px;font:inherit;cursor:pointer}
    @media(max-width:760px){article{margin:0;padding:26px 22px}h1{font-size:28px}h2{font-size:23px}.contents ol{columns:1}table{font-size:13px}th,td{padding:8px}.tools{right:12px;bottom:12px}}
    @media print{
      @page{size:A4;margin:19mm 18mm 20mm}body{background:#fff;font-size:10.5pt;line-height:1.75}
      article{max-width:none;margin:0;padding:0}h1{font-size:24pt}h2{font-size:16pt;margin:24pt 0 10pt}h3{font-size:12pt;margin:16pt 0 7pt}
      h1,h2,h3{break-after:avoid}p{orphans:3;widows:3}table{font-size:9.5pt;margin:12pt 0 16pt}th,td{padding:7pt 8pt}
      thead{display:table-header-group}tr{break-inside:avoid}.contents{break-after:page;margin-bottom:0}.contents ol{column-gap:22pt}
      .contents li{margin-bottom:7pt}.tools{display:none}a{color:inherit;text-decoration:none}li{margin:5pt 0}
    }'''
    page='<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>工作台使用说明书</title><style>'+css+'</style></head><body><article>'+content+'</article><div class="tools"><button onclick="window.print()">打印或保存为 PDF</button></div></body></html>'
    assert all(word not in page for word in forbidden)
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'工作台使用说明书.md').write_text(source,encoding='utf-8')
    (OUT/'工作台使用说明书.html').write_text(page,encoding='utf-8')
    assert all(digest(path)==previous for path,previous in before.items()),'Existing artifacts changed'
    print('PASS 19 chapters, matching table columns, wording checks, and existing EXE/short guide/Skill ZIP unchanged')
    print('HTML bytes:',len(page.encode('utf-8')),'Markdown characters:',len(source))

if __name__=='__main__':main()
