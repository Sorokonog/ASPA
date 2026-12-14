"""Reading copy, independent of the thesis template. Run from repository root.
Requires Pandoc 3, Python lxml, PyMuPDF and LibreOffice. Pass a chapter number.
"""
import re
import subprocess
import sys
import tempfile
import fitz
from pathlib import Path
from lxml import html

n = int(sys.argv[1]) if len(sys.argv)>1 else 1
out = Path('preview').resolve()
out.mkdir(exist_ok=True)
src = Path(f'Dissertation/chapters/ch{n}.tex').read_text()
title = re.search(r'\\chapter\{([^}]+)',src)[1]
body = subprocess.check_output([
    'pandoc','-f','latex','-t','html','--mathml','--wrap=none','--citeproc','--csl=scripts/reading.csl',
    '--bibliography=literature/references.bib','-M','link-citations=true',
    '-M','lang=ru','-M','reference-section-title=Литература',
], input=src,text=True)
css = """
body{max-width:44rem;margin:auto;padding:5vw;color:#192838;font:19px/1.53 'Liberation Serif',serif}
h1,h2,h3,caption,header{font-family:'Liberation Sans',sans-serif;line-height:1.22;color:#183f55;break-after:avoid}
h1{font-size:1.8em}h2{font-size:1.34em;margin-top:1.65em}h3{font-size:1.1em;margin-top:1.5em}
header{font-size:.76em;letter-spacing:.1em;color:#10766c}
a{color:#006d71;text-decoration:none}a:hover{text-decoration:underline}
p,li{orphans:3;widows:3;margin:.65em 0}
math{font-family:'Latin Modern Math',math}
.eq{display:flex;align-items:center;gap:1em;overflow:auto;break-inside:avoid;padding:6px 0}
.eq math{margin:auto}
table{width:100%!important;border-collapse:collapse;font-size:.88em;line-height:1.3}
tr,.csl-entry{break-inside:avoid}tr:first-child{background:#e2eef0;font-weight:bold}
td,th{padding:.5em;border:1px solid #aebdc3}
caption{text-align:left;margin-bottom:.6em}
#refs{font-size:.87em;overflow-wrap:anywhere;line-height:1.35}
.csl-entry{margin-bottom:.8em}
@media print{body{padding:0;font-size:12pt}header{font-size:9pt}.eq{overflow:visible}
#bibliography{break-before:page}table{break-inside:avoid}}
"""
doc = html.document_fromstring(f'<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{title}</title><style>{css}</style><body><header>ASPA · ГЛАВА {n} · ДЛЯ ВЫЧИТКИ</header>{body}</body></html>')
s = t = 0
for h in doc.xpath('//h2|//h3'):
    if h.tag=='h2':
        s += 1
        t = 0
    else:
        t += 1
    h.text = f'{n}.{s}' + (f'.{t}' if t else '') + '  ' + (h.text or '')
for i,c in enumerate(doc.xpath('//caption'),1):
    c.text = f'Таблица {n}.{i} · ' + (c.text or '')
for i,m in enumerate(doc.xpath('//math[@display="block"]'),1):
    label = re.search(r'\\label\{([^}]+)\}',m.findtext('.//annotation',''))
    w = html.Element('span',{'class':'eq'})
    w.tail = m.tail
    m.getparent().replace(m,w)
    w.append(m)
    m.tail = f'({n}.{i})'
    if label:
        w.set('id',label[1])
        for a in doc.xpath('//a[@data-reference=$id]',id=label[1]):
            a.text = m.tail
ids = set(doc.xpath('//@id'))
for link in doc.xpath('//a[starts-with(@href,"#")]/@href'):
    if link[1:] not in ids:
        raise ValueError(link)
(out/f'ch{n}.html').write_bytes(html.tostring(doc,encoding='utf-8',doctype='<!doctype html>'))

# Pandoc's DOCX writer needs explicit equation numbers for LaTeX input.
numbers = {key:f'({n}.{i})' for i,key in enumerate(re.findall(
    r'\\begin\{equation\}\s*\\label\{([^}]+)\}',src),1)}
def number(match):
    return r'\begin{equation}' + match[2].strip() + r'\quad ' + numbers[match[1]] + r'\end{equation}'
src = re.sub(r'\\begin\{equation\}\s*\\label\{([^}]+)\}(.*?)\\end\{equation\}',number,src,flags=re.S)
for key,num in numbers.items():
    src = src.replace(r'\eqref{'+key+'}',num)
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)/f'ch{n}.docx'
    subprocess.run(['pandoc','-f','latex','--citeproc','--csl=scripts/reading.csl','--bibliography=literature/references.bib',
        '-M','lang=ru','-M','reference-section-title=Литература','--number-sections',
        '-o',str(path)],input=src,text=True,check=True)
    subprocess.run(['soffice','-env:UserInstallation='+Path(tmp).as_uri()+'/profile',
        '--headless','--convert-to','pdf','--outdir',str(out),str(path)],check=True)
    with fitz.open(out/f'ch{n}.pdf') as pdf:
        for page in pdf:
            num = str(page.number + 1)
            x = (page.rect.width - fitz.get_text_length(num,fontname='tiro',fontsize=11))/2
            page.insert_text((x,page.rect.height-31),num,fontname='tiro',fontsize=11)
        pdf.save(out/f'ch{n}-numbered.pdf')
