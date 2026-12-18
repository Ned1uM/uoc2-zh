"""Verify local tutorial references and captions. No game modules are loaded."""
from prepare import *
import re
status=read(W/'translation_status.json')['entries']
index={r['k']:r for r in status}
by={r['n']:r for r in status}
tut=[r for r in status if r['module']=='tutorial']
assert all(r['review'].startswith(('试译已确认','独立复核')) for r in tut)
refs={}
for chapter in ['5','6','7','8','91','92']:
 name='tutorial_'+chapter
 f=P/'base/data/scenarios'/(name+'.usc')/'scenarios'/name/'objectives.yml'
 keys=re.findall(r'(?m)^\s*name_brief:\s*(id_objective_name_brief_\w+)',f.read_text('utf8'))
 assert keys
 refs[name]={k:index[k]['text'] for k in keys}
links={9383:6122,9394:6150,9422:5628,9480:5368,9502:5371,9544:6220,
       9549:5404,9560:5369,9561:5372,9563:5404,9564:5404,9565:5404,9566:5404,
       9609:5982,9619:5535,9629:5535,9655:6332,9660:6157,9663:5390,
       9664:6680,9670:6523,9678:6523,9679:5574,9681:5574,9689:6523}
widgets={9359:8022,9374:5022,9398:8022,9403:7999,9417:5022,9418:7999,
         9421:8010,9443:8008,9484:8222,9499:8052,9509:8018,9511:8019,
         9518:8202,9535:7996,9555:7998,9559:7996,9591:8053,9616:8053,
         9620:8050,9621:8053,9641:8008,9682:8000,9701:8028,9703:8033,9706:403}
for n,m in links.items():
 chapter=re.search('tutorial_[0-9]+',by[n]['k'])[0]
 assert by[m]['k'] in refs[chapter],(chapter,n,m)
for n,m in {**links,**widgets}.items():
 assert by[m]['text'] in by[n]['text'],(n,m,by[n]['text'],by[m]['text'])
result=dict(tutorial=len(tut),objectives=refs,caption_checks=len(links),button_checks=len(widgets),in_game=False)
(W/'reports/tutorial.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
print(len(tut),sum(map(len,refs.values())),len(links),len(widgets))
