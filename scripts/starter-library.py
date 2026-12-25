"""Builds public/data/starter.json: bibliographic records only (no abstracts), fetched from Europe PMC by DOI."""
import json,urllib.request,urllib.parse,time,xml.etree.ElementTree as ET
D={"Ion channels and firing":["10.1113/jphysiol.1952.sp004764","10.1523/JNEUROSCI.3919-13.2014","10.1523/JNEUROSCI.0980-23.2023","10.1038/25367","10.1523/JNEUROSCI.4423-14.2015","10.1038/nn1352"],"Synapses and plasticity":["10.1523/JNEUROSCI.10-09-03178.1990","10.1073/pnas.94.2.719","10.1523/JNEUROSCI.18-24-10464.1998"],"Networks and memory":["10.1023/A:1008925309027","10.1073/pnas.79.8.2554"],"Simulation tools":["10.7554/eLife.47314","10.1038/s41592-026-03159-x","10.7554/eLife.95135"],"Reproducible neuroscience":["10.1038/s41586-020-2314-9"],"Brain health in Uzbekistan and Central Asia":["10.1051/bioconf/20236504002","10.1016/j.seizure.2025.07.013","10.1186/s12883-024-03949-w","10.1155/2019/2905739","10.1016/S1474-4422(18)30499-X","10.1212/WNL.0000000000207218"],"Atlas":["10.1002/(SICI)1096-9861(19980216)391:3<335::AID-CNE4>3.0.CO;2-2"]}
def get(u):
    for k in range(4):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'synaptik-build'}),timeout=30).read())
        except Exception as e: err=e; time.sleep(4*(k+1))
    raise err
out=[];missing=[]
for topic,ds in D.items():
    for d in ds:
        q='https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json&resultType=lite&query='+urllib.parse.quote(f'DOI:"{d}"')
        r=[x for x in get(q)['resultList']['result'] if x.get('doi','').lower()==d.lower()]; time.sleep(.5)
        if not r: missing.append(d); print('NOT FOUND',d,flush=True); continue
        x=r[0]; au=[a.strip().rstrip('.') for a in x.get('authorString','').split(',')]
        out.append(dict(id=f"pmid:{x['pmid']}" if x.get('pmid') else f"doi:{d.lower()}",pmid=x.get('pmid'),doi=d,title=x['title'].rstrip('.'),authors=', '.join(au) if len(au)<=6 else ', '.join(au[:3])+f' and {len(au)-3} others',journal=x.get('journalTitle') or 'Preprint',year=int(x['pubYear']),abstract='',source='Europe PMC',topic=topic,volume=x.get('journalVolume'),page=x.get('pageInfo')))
        print(d,'|',out[-1]['authors'][:46],'|',out[-1]['title'][:100],'|',out[-1]['journal'],out[-1]['year'],x.get('journalVolume'),x.get('pageInfo'),flush=True)
json.dump(out,open('public/data/starter.json','w'),ensure_ascii=False,indent=0); print(len(out),'saved; missing',missing)
