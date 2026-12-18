"""Report terminology drift; never alter translations or count semantic reviews."""
from merge import W, read, csvfile
from collections import Counter
import re

terms = {
    r'\brecon in force\b': '武力侦察',
    r'\bretreat shifts?\b': '撤退偏移',
    r'\bloss shifts?\b': '损失偏移',
    r'\bset[ -]piece attacks?\b': '预备攻击',
    r'\b(?:suppressive|supp\.) fire\b': '火力压制',
    r'\bSHAEF\b': '盟军远征军最高司令部',
    r'\bmotor pools?\b': '车辆调度场',
    r'\bextended move(?:ment)?\b': '扩展移动',
    r'\bemergency supply\b': '应急补给',
    r'\bNatchitoches\b': '纳基托什',
    r'\bZangen\b': '灿根',
    r'\bKotelnikovo\b': '科捷利尼科沃',
    r'\bRoer\b': '罗尔河',
    r'\bHellfire Pass\b': '地狱火隘口',
}
def targets(row):
    en = ' '.join((row['en'] or '').split())
    for pattern, target in terms.items():
        if re.search(pattern, en, re.I):
            yield target
    if 'oversupply' in row['k'] and row['k'] != 'id_super_tooltip_sheet_items_oversupply':
        yield '随行补给'

def scan(rows):
    counts = Counter()
    flags = []
    for row in rows:
        for term in targets(row):
            counts[term] += 1
            if term not in ''.join((row['text'] or '').split()):
                flags.append([row['n'],row['k'],term,row['en'],row['text']])
    return counts,flags

if __name__ == '__main__':
    test = dict(n=0,k='test',en='Set Piece\nAttack',text='有准备的进攻')
    assert len(scan([test])[1]) == 1
    assert not scan([dict(test,text='预备\n攻击')])[1]
    counts, flags = scan(read(W/'translation_status.json')['entries'])
    csvfile('terms.csv',['序号','键','预期用语','原文','候选'],flags)
    print(dict(counts), '命中',sum(counts.values()),'待核',len(flags))
