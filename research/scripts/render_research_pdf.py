"""Rasterize an actual compiled PDF with bundled Poppler; retain provenance."""
import argparse,hashlib,json,sys
from pathlib import Path


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--pdf',required=True);p.add_argument('--output',required=True)
    p.add_argument('--dpi',type=int,default=120)
    a=p.parse_args();pdf=Path(a.pdf).resolve();out=Path(a.output).resolve()
    if not pdf.is_file() or out.exists():raise ValueError('Actual PDF and fresh render directory required')
    from pdf2image import convert_from_path
    from PIL import Image,ImageDraw
    from pypdf import PdfReader
    poppler=Path(sys.executable).resolve().parent.parent/'native/poppler/Library/bin'
    if not (poppler/'pdftoppm.exe').is_file():raise ValueError('Use dependency-loader bundled Python')
    out.mkdir(parents=True)
    pages=convert_from_path(str(pdf),dpi=a.dpi,poppler_path=str(poppler),thread_count=2)
    text_pages=[page.extract_text() or '' for page in PdfReader(pdf).pages]
    if len(pages)!=len(text_pages):raise ValueError('PDF page counts disagree')
    thumbs=[]
    for n,im in enumerate(pages,1):
        im.save(out/f'page-{n}.png');im.thumbnail((330,470))
        tile=Image.new('RGB',(350,500),'#dddddd');tile.paste(im,((350-im.width)//2,22))
        ImageDraw.Draw(tile).text((12,4),f'Page {n}',fill='black');thumbs.append(tile)
    for start in range(0,len(thumbs),9):
        group=thumbs[start:start+9];sheet=Image.new('RGB',(1050,500*((len(group)+2)//3)),'white')
        for i,tile in enumerate(group):sheet.paste(tile,((i%3)*350,(i//3)*500))
        sheet.save(out/f'contact-{start//9+1}.png')
    (out/'text.txt').write_text('\n\f\n'.join(text_pages),encoding='utf8')
    receipt=dict(source_pdf=str(pdf),source_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),
        renderer='Bundled Poppler pdftoppm',dpi=a.dpi,pages=len(pages),
        blank_text_pages=[i+1 for i,t in enumerate(text_pages) if not t.strip()],
        visual_review_complete=False)
    (out/'RENDER.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
    print(json.dumps(receipt))


if __name__=='__main__':main()
