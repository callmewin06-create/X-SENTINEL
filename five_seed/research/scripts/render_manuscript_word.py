"""Rasterize a real native Word PDF using the bundled DOCX renderer."""
import argparse, importlib.util, json, os
from pathlib import Path


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--docx',required=True);p.add_argument('--pdf',required=True)
    p.add_argument('--output',required=True);p.add_argument('--dpi',type=int,default=120)
    a=p.parse_args()
    bundle=Path(os.__file__).resolve().parents[1]
    # The interpreter must be the dependency-loader's bundled Python.
    if not (bundle/'python.exe').exists():
        import sys
        bundle=Path(sys.executable).resolve().parent
    dependencies=bundle.parent
    skill=Path('C:/Users/anonymous/.codex/plugins/cache/openai-primary-runtime/documents/26.1201.11735/skills/documents/render_docx.py')
    spec=importlib.util.spec_from_file_location('bundled_render_docx',skill)
    renderer=importlib.util.module_from_spec(spec);spec.loader.exec_module(renderer)
    docx=Path(a.docx).resolve();pdf=Path(a.pdf).resolve();out=Path(a.output).resolve()
    if not docx.is_file() or not pdf.is_file():raise ValueError('Both actual Word source and exported PDF are required')
    os.environ['PATH']=str(dependencies/'native/poppler/Library/bin')+os.pathsep+os.environ['PATH']
    renderer.convert_to_pdf=lambda *args,**kwargs:(str(pdf),'Native Microsoft Word ExportAsFixedFormat')
    pages=renderer.rasterize(str(docx),str(out),a.dpi,False,False)
    from PIL import Image,ImageOps,ImageDraw
    thumbnails=[]
    for n,path in enumerate(pages,1):
        im=Image.open(path).convert('RGB');im.thumbnail((330,470))
        tile=Image.new('RGB',(350,500),'#dddddd');tile.paste(im,((350-im.width)//2,22))
        ImageDraw.Draw(tile).text((12,4),f'Page {n}',fill='black');thumbnails.append(tile)
    for start in range(0,len(thumbnails),9):
        group=thumbnails[start:start+9];sheet=Image.new('RGB',(1050,500*((len(group)+2)//3)),'white')
        for i,tile in enumerate(group):sheet.paste(tile,((i%3)*350,(i//3)*500))
        sheet.save(out/f'contact-{start//9+1}.png')
    report=dict(pages=len(pages),dpi=a.dpi,source_docx=str(docx),native_pdf=str(pdf),renderer=str(skill),visual_review_complete=False)
    (out/'RENDER.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report))


if __name__=='__main__':main()
