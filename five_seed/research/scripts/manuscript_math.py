"""Small, strict native-Word inline math converter for the article's subset.

Display equations are retained from the canonical OMML source. Unsupported
inline commands fail visibly rather than flattening subscripts into prose.
"""
import re
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

SYMBOLS={'tau':'τ','theta':'θ','alpha':'α','delta':'δ','phi':'φ',
         'le':'≤','leq':'≤','ge':'≥','geq':'≥','pm':'±'}


def element(name,*children):
    el=OxmlElement('m:'+name)
    for child in children:el.append(child)
    return el


def run(text,plain=False,script=False):
    r=element('r');pr=element('rPr')
    if plain:
        st=element('sty');st.set(qn('m:val'),'p');pr.append(st)
    if script:
        scr=element('scr');scr.set(qn('m:val'),'script');pr.append(scr)
    if len(pr):r.append(pr)
    t=element('t');t.text=text;r.append(t);return r


class Parser:
    def __init__(self,source):
        self.tokens=re.findall(r'\\[A-Za-z]+|[0-9]+(?:\.[0-9]+)?|[^\s]',source);self.i=0

    def atom(self):
        if self.i>=len(self.tokens):raise ValueError('Incomplete inline math')
        t=self.tokens[self.i];self.i+=1
        if t=='{':
            items=self.sequence('}');return element('e',*items)
        if t.startswith('\\'):
            key=t[1:]
            if key in SYMBOLS:return run(SYMBOLS[key])
            if key in ('mathrm','operatorname','mathcal'):
                a=self.atom()
                if key=='mathcal':
                    for r in ([a] if a.tag==qn('m:r') else a.findall(qn('m:r'))):
                        pr=r.find(qn('m:rPr'))
                        if pr is None:pr=element('rPr');r.insert(0,pr)
                        s=element('scr');s.set(qn('m:val'),'script');pr.append(s)
                else:
                    for r in ([a] if a.tag==qn('m:r') else a.findall(qn('m:r'))):
                        pr=r.find(qn('m:rPr'))
                        if pr is None:pr=element('rPr');r.insert(0,pr)
                        s=element('sty');s.set(qn('m:val'),'p');pr.append(s)
                return a
            raise ValueError('Unsupported inline math command: '+t)
        if t in ('}','_','^'):raise ValueError('Unexpected math token: '+t)
        return run(t)

    def sequence(self,until=None):
        result=[]
        while self.i<len(self.tokens):
            if self.tokens[self.i]==until:self.i+=1;return result
            base=self.atom();sub=sup=None
            while self.i<len(self.tokens) and self.tokens[self.i] in ('_','^'):
                op=self.tokens[self.i];self.i+=1;value=self.atom()
                if op=='_':sub=value
                else:sup=value
            def content(node):
                return list(node) if node.tag==qn('m:e') else [node]
            if sub is not None and sup is not None:
                base=element('sSubSup',element('e',*content(base)),element('sub',*content(sub)),element('sup',*content(sup)))
            elif sub is not None:base=element('sSub',element('e',*content(base)),element('sub',*content(sub)))
            elif sup is not None:base=element('sSup',element('e',*content(base)),element('sup',*content(sup)))
            elif base.tag==qn('m:e'):
                result.extend(list(base));continue
            result.append(base)
        if until:raise ValueError('Unclosed inline math group')
        return result


def inline_omml(source):
    return element('oMath',*Parser(source).sequence())


def add_inline_math(paragraph,source,clean):
    for i,part in enumerate(re.split(r'\$([^$]*)\$',source)):
        if i%2:paragraph._p.append(inline_omml(part))
        elif part:
            text=clean(part)
            if not text:continue
            paragraph.add_run((' ' if part[0].isspace() else '')+text+(' ' if part[-1].isspace() else ''))
