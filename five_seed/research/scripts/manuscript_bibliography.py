"""Apply only checked bibliographic corrections, retaining the source unchanged."""
import re

CHECKS={
 'anderson2018ember':dict(url='https://arxiv.org/abs/1804.04637',checked=['title','authors','year'],limit='Original paper describes the original EMBER data, not proof of the 2018 split counts'),
 'joyce2025ember2024':dict(url='https://arxiv.org/abs/2506.05074',checked=['title','authors','year'],limit='KDD pagination/DOI require separate publisher verification'),
 'ke2017lightgbm':dict(url='https://papers.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html',checked=['title','authors','year'],limit='Pagination not independently rechecked'),
 'severi2021explanation':dict(url='https://www.usenix.org/conference/usenixsecurity21/presentation/severi',checked=['title','authors','year'],limit='Pagination not independently rechecked in this pass'),
 'arp2022dos':dict(url='https://www.usenix.org/conference/usenixsecurity22/presentation/arp',checked=['title','authors','year','pages'],limit=None),
 'pendlebury2019tesseract':dict(url='https://www.usenix.org/conference/usenixsecurity19/presentation/pendlebury',checked=['title','authors','year','pages'],limit='Publisher lists an erratum; manuscript does not claim a reproduction of this paper'),
 'yang2021bodmas':dict(url='https://experts.illinois.edu/en/publications/bodmas-an-open-dataset-for-learning-based-temporal-analysis-of-pe/',doi='10.1109/SPW53761.2021.00020',checked=['title','authors','year','pages','doi'],limit=None),
 'yang2023jigsaw':dict(url='https://discovery.ucl.ac.uk/id/eprint/10176633/',doi='10.1109/SP46215.2023.10179347',checked=['title','authors','year','pages','doi'],limit='Author repository repeats an author group in its web metadata; author order checked against the author manuscript'),
 'barbero2022transcending':dict(url='https://discovery.ucl.ac.uk/id/eprint/10142926/',doi='10.1109/SP46214.2022.9833659',checked=['title','authors','year','doi'],limit='Pagination not independently rechecked'),
 'tran2018spectral':dict(url='https://proceedings.neurips.cc/paper/2018/hash/280cf18baf4311c92aa5a042336587d3-Abstract.html',checked=['title','authors','year'],limit='Pagination not independently rechecked'),
 'tramer2020adaptive':dict(url='https://proceedings.neurips.cc/paper/2020/hash/11f38f8ecd71867b42433548d1078e38-Abstract.html',checked=['title','authors','year'],limit='Pagination not independently rechecked'),
 'chen2018detecting':dict(url='https://arxiv.org/abs/1811.03728',doi='10.48550/arXiv.1811.03728',checked=['title','authors','year','arxiv_doi'],limit='Cite the verified 2018 preprint instead of the unverified NeurIPS workshop venue')
}
CHECKS.update({
 'harang2020sorel20m':dict(url='https://arxiv.org/abs/2012.07634',doi='10.48550/arXiv.2012.07634',checked=['title','authors','year','arxiv_doi'],limit=None),
 'saxe2015deep':dict(url='https://arxiv.org/abs/1508.03096',checked=['title','authors','year'],limit='Conference pagination not independently rechecked'),
 'lundberg2017unified':dict(url='https://arxiv.org/abs/1705.07874',checked=['title','authors','year'],limit='Conference pagination not independently rechecked'),
 'raff2018malware':dict(url='https://cdn.aaai.org/ocs/ws/ws0432/16422-75958-1-PB.pdf',checked=['title','authors','year','venue'],limit='Pagination not independently rechecked'),
 'liu2018trojaning':dict(url='https://people.cs.rutgers.edu/~jz798/papers/ndss18.pdf',doi='10.14722/ndss.2018.23291',checked=['title','authors','year','doi'],limit=None),
 'demetrio2021functionality':dict(url='https://ieeexplore.ieee.org/abstract/document/9437194',doi='10.1109/TIFS.2021.3082330',checked=['title','authors','year','pages','doi'],limit='Author order also checked against author manuscript at https://unige.iris.cineca.it/bitstream/11567/1083650/1/demetrio21-tifs-final.pdf')
})
CHECKS.update({
 'turner2019label':dict(url='https://arxiv.org/abs/1912.02771',doi='10.48550/arXiv.1912.02771',checked=['title','authors','year','arxiv_doi'],limit=None),
 'anderson2018learning':dict(url='https://arxiv.org/abs/1801.08917',checked=['title','authors','year'],limit=None),
 'kolosnjaji2018adversarial':dict(url='https://arxiv.org/abs/1803.04173',checked=['title','authors','year'],limit='Conference pagination/DOI still need publisher check'),
 'shafahi2018poison':dict(url='https://proceedings.neurips.cc/paper/2018/hash/22722a343513ed45f14905eb07621686-Abstract.html',checked=['title','authors','year'],limit='Pagination not independently rechecked'),
 'ribeiro2016why':dict(url='https://arxiv.org/abs/1602.04938',checked=['title','authors','year'],limit='ACM publisher returned403; conference pagination/DOI remain unchecked'),
 'gao2019strip':dict(url='https://github.com/garrisongys/STRIP',checked=['title','authors','year','pages'],limit='Author repository citation checked against arXiv:1902.06531; publisher DOI not rechecked'),
 'liu2008isolation':dict(url='https://research.monash.edu/en/publications/isolation-forest/',doi='10.1109/ICDM.2008.17',checked=['title','authors','year','pages','doi'],limit='DOI independently corroborated by IEEE authors page https://ieeexplore.ieee.org/abstract/document/4781136/authors'),
 'liu2018fine':dict(url='https://arxiv.org/abs/1805.12185',checked=['title','authors','year'],limit='RAID pagination not independently rechecked'),
 'chou2020sentinet':dict(url='https://arxiv.org/abs/1812.00292',checked=['title','authors'],limit='Original preprint2018, revised2020; SPW year/pages/DOI still need publisher verification'),
 'li2024backdoor':dict(url='https://arxiv.org/abs/2007.08745',checked=['title','authors'],limit='Published volume35/issue1/pages5-22/year2024 and DOI appear in PubMed, but IEEE primary page requires JavaScript; primary publication metadata check remains'),
 'lundberg2020local':dict(url='https://www.nature.com/articles/s42256-019-0138-9',doi='10.1038/s42256-019-0138-9',checked=['title','first_authors','year','pages','doi'],limit='Publisher search metadata available; full publisher page redirects to inaccessible authentication; full author list still needs primary full-text check'),
 'microsoft2026pe':dict(url='https://learn.microsoft.com/en-us/windows/win32/debug/pe-format',checked=['title','publisher','url'],limit='Accessed29November2026; existing26November access date retained from prior recorded check'),
 'clopper1934use':dict(url='https://dornsife.usc.edu/sergey-lototsky/wp-content/uploads/sites/211/2025/06/Clopper-Pearson-Original.pdf',checked=['title','authors'],limit='Original paper inspected; publisher DOI redirect inaccessible, complete publication metadata not rechecked'),
 'breunig2000lof':dict(url='https://cse.hkust.edu.hk/~raywong/comp5331/References/LOFIdentifyingDensityBasedLocalOutliers.pdf',checked=['title','authors','year'],limit='Original paper inspected; ACM returned403. Conference DOI342009.335388 and SIGMOD Record DOI335191.335388 are different publication containers; existing conference DOI retained pending publisher check'),
 'gu2019badnets':dict(url='https://wireless.engineering.nyu.edu/5g-and-6g-applications/',checked=['title','authors','year','pages'],limit='Author institution lists the article; IEEE full page JavaScript gate prevents primary DOI recheck'),
 'pierazzi2020intriguing':dict(url='https://s2lab.org/projects/intriguing/',doi='10.1109/SP40000.2020.00073',checked=['title','authors','year','doi'],remove_fields=['pages'],limit='Conflicting pagination: retained bibliography1332-1349, author project BibTeX1308-1325. Publisher link redirected to an unrelated record. Omit pages pending publisher verification; preserve original bibliography unchanged')
})

# Supplementary primary-source checks on 3 December 2026.  A checked field
# records only what the linked source establishes, not a full-entry approval.
CHECKS.update({
 'joyce2025ember2024':dict(url='https://arxiv.org/abs/2506.05074',doi='10.1145/3711896.3737431',checked=['title','authors','year','venue','pages','doi'],sources=['https://arxiv.org/abs/2506.05074','https://huggingface.co/datasets/joyce8/EMBER2024-capa/blob/main/README.md'],limit='Related DOI verified on author-deposited arXiv record; KDD volume 2 and pages5516-5526 verified in Robert Joyce dataset citation. ACM page was inaccessible; publisher metadata was not directly inspected'),
 'pierazzi2020intriguing':dict(url='https://pure.royalholloway.ac.uk/en/publications/intriguing-properties-of-adversarial-ml-attacks-in-the-problem-sp/',doi='10.1109/SP40000.2020.00073',fields={'pages':'1332--1349'},checked=['title','authors','year','venue','pages','doi'],sources=['https://pure.royalholloway.ac.uk/en/publications/intriguing-properties-of-adversarial-ml-attacks-in-the-problem-sp/','https://fabio.pierazzi.com/'],limit='Pagination1332-1349 confirmed by current first-author bibliography and author institution. Supersedes conflicting pagination1308-1325 on the older project page; direct IEEE page was not inspected'),
 'ke2017lightgbm':dict(url='https://proceedings.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html',checked=['title','authors','year','venue','volume','pages'],sources=['https://proceedings.neurips.cc/paper/2017/hash/6449f44a102fde848669bdd9eb6b76fa-Abstract.html','https://proceedings.neurips.cc/paper_files/paper/2017/file/6449f44a102fde848669bdd9eb6b76fa-Metadata.json'],limit=None),
 'lundberg2017unified':dict(url='https://proceedings.neurips.cc/paper/2017/hash/8a20a8621978632d76c43dfd28b67767-Abstract.html',checked=['title','authors','year','venue','volume','pages'],sources=['https://proceedings.neurips.cc/paper/2017/hash/8a20a8621978632d76c43dfd28b67767-Abstract.html','https://proceedings.neurips.cc/paper_files/paper/2017/file/8a20a8621978632d76c43dfd28b67767-Metadata.json'],limit=None),
 'tran2018spectral':dict(url='https://proceedings.neurips.cc/paper/2018/hash/280cf18baf4311c92aa5a042336587d3-Abstract.html',checked=['title','authors','year','venue','volume','pages'],sources=['https://proceedings.neurips.cc/paper/2018/hash/280cf18baf4311c92aa5a042336587d3-Abstract.html','https://proceedings.neurips.cc/paper_files/paper/2018/file/280cf18baf4311c92aa5a042336587d3-Metadata.json'],limit=None),
 'chou2020sentinet':dict(url='https://trouge.net/publication/',checked=['title','authors','year','venue'],sources=['https://trouge.net/publication/','https://floriantramer.com/publications/sentinet18/','https://cispa.de/en/research/publications/52621-sentinet-detecting-localized-universal-attack-against-deep-learning-systems'],limit='Authors confirm SPW/DLS2020, distinct from the original2018 preprint; IEEE page still requires JavaScript. Existing published pages48-54/DOI were retained but not independently verified against a primary publication record'),
})

# Publisher-deposited registration metadata was subsequently retrieved directly
# from Crossref.  This resolves the earlier browser-access limitations above.
# These are explicit, title/author-matched records; no DOI is inferred from a
# similar search result.  The separate SIGMOD Record DOI was also inspected and
# is deliberately not substituted for the LOF conference citation.
_PUBLISHER_RECORDS={
 'chou2020sentinet':('10.1109/SPW50608.2020.00025',[]),
 'li2024backdoor':('10.1109/TNNLS.2022.3182979',['volume','number']),
 'breunig2000lof':('10.1145/342009.335388',[]),
 'pierazzi2020intriguing':('10.1109/SP40000.2020.00073',[]),
 'joyce2025ember2024':('10.1145/3711896.3737431',[]),
 'lundberg2020local':('10.1038/s42256-019-0138-9',['volume','number']),
 'gu2019badnets':('10.1109/ACCESS.2019.2909068',['volume']),
 'clopper1934use':('10.1093/biomet/26.4.404',['volume','number']),
 'ribeiro2016why':('10.1145/2939672.2939778',[]),
 'gao2019strip':('10.1145/3359789.3359790',[]),
 'yang2021bodmas':('10.1109/SPW53761.2021.00020',[]),
 'yang2023jigsaw':('10.1109/SP46215.2023.10179347',[]),
 'barbero2022transcending':('10.1109/SP46214.2022.9833659',[]),
 'demetrio2021functionality':('10.1109/TIFS.2021.3082330',['volume']),
 'liu2008isolation':('10.1109/ICDM.2008.17',[]),
 'saxe2015deep':('10.1109/MALWARE.2015.7413680',[]),
 'kolosnjaji2018adversarial':('10.23919/EUSIPCO.2018.8553214',[]),
 'liu2018fine':('10.1007/978-3-030-00470-5_13',[]),
}
for _key,(_doi,_extra_fields) in _PUBLISHER_RECORDS.items():
    _record=CHECKS[_key]
    _registry_url='https://api.crossref.org/works/'+_doi
    _record.update(doi=_doi,checked=['title','authors','year','venue','pages','doi']+_extra_fields,limit=None,
      sources=list(dict.fromkeys(_record.get('sources',[_record['url']])+[_registry_url])),
      publication_metadata_source='Publisher-deposited Crossref registration metadata retrieved 3 December 2026')
CHECKS['joyce2025ember2024']['fields']={'booktitle':'Proc. 31st ACM SIGKDD Conf. Knowl. Discov. Data Min. (KDD), V. 2'}
CHECKS['li2024backdoor']['publication_year_basis']='Final print issue January 2024; DOI contains the early-online year 2022'
CHECKS['breunig2000lof']['container_note']='Conference DOI 342009.335388; SIGMOD Record DOI 335191.335388 is a distinct registered container with the same page range'
CHECKS['shafahi2018poison'].update(checked=['title','authors','year','venue','volume','pages'],limit=None,
  sources=['https://proceedings.neurips.cc/paper/2018/hash/22722a343513ed45f14905eb07621686-Abstract.html','https://proceedings.neurips.cc/paper_files/paper/2018/file/22722a343513ed45f14905eb07621686-Metadata.json'])
CHECKS['tramer2020adaptive'].update(checked=['title','authors','year','venue','volume','pages'],limit=None,
  sources=['https://proceedings.neurips.cc/paper/2020/hash/11f38f8ecd71867b42433548d1078e38-Abstract.html','https://proceedings.neurips.cc/paper_files/paper/9862-/bibtex'])
CHECKS['severi2021explanation'].update(checked=['title','authors','year','venue','pages'],limit=None)
CHECKS['raff2018malware'].update(checked=['title','authors','year','venue','pages'],fields={'pages':'268--276'},limit=None,
  doi_status='No DOI asserted; publisher PDF identifies workshop proceedings and printed pages 268-276')


def corrected_bib(source):
    chunks=re.split(r'(?=@\w+\s*\{)',source);out=[]
    for block in chunks:
        hit=re.match(r'@(\w+)\s*\{\s*([^,]+),',block)
        if not hit or hit[2] not in CHECKS:out.append(block);continue
        key=hit[2];record=CHECKS[key]
        for field in record.get('remove_fields',[]):
            block=re.sub(r'\s*'+field+r'\s*=\s*\{[^\n]+\},?','',block)
        if key=='chen2018detecting':
            block=block.replace('@inproceedings{','@article{',1)
            block=re.sub(r'booktitle\s*=\s*\{[^\n]+\},',r'journal = {arXiv preprint arXiv:1811.03728},',block)
        # Explicit field corrections also restore a field omitted by an older
        # cautious pass.  Merely checked fields are never rewritten implicitly.
        fields=dict(record.get('fields',{}))
        fields.update({field:record[field] for field in ('doi','url') if field in record})
        for field,value in fields.items():
            if re.search(r'\b'+re.escape(field)+r'\s*=',block):
                if field in record.get('fields',{}):
                    block=re.sub(r'\b'+re.escape(field)+r'\s*=\s*\{[^\n]*\}',lambda match:field+' = {'+value+'}',block)
                continue
            pos=block.rfind('}')
            prefix=block[:pos].rstrip()
            if not prefix.endswith(','):prefix+=','
            block=prefix+'\n  '+field+' = {'+value+'}\n'+block[pos:]
        out.append(block)
    result=''.join(out)
    keys=re.findall(r'@\w+\s*\{\s*([^,]+),',result)
    return result,dict(status='PARTIAL_FACTUAL_CHECK',checked_date='2026-12-03',entries=len(keys),
      records_with_primary_checks=len(CHECKS),checks=CHECKS,remaining_keys=sorted(set(keys)-CHECKS.keys()),
      full_bibliography_verified=False,original_source_modified=False)


def word_reference(fields,clean):
    authors=clean(fields.get('author','')).replace(' and ',', ')
    title=clean(fields.get('title','')).replace('``','“').replace("''",'”')
    source=clean(fields.get('journal',fields.get('booktitle',fields.get('howpublished',''))))
    parts=[authors,'“'+title+'”',source]
    for field,label in [('volume','vol. '),('number','no. '),('pages','pp. ')]:
        if fields.get(field):parts.append(label+clean(fields[field]))
    if fields.get('year'):parts.append(fields['year'])
    if fields.get('doi'):parts.append('doi: '+clean(fields['doi']))
    elif fields.get('url'):parts.append(clean(fields['url']))
    if fields.get('urldate'):parts.append('Accessed '+clean(fields['urldate']))
    elif fields.get('note'):parts.append(clean(fields['note']))
    return ', '.join(part for part in parts if part)+'.'
