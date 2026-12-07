# -*- coding: utf-8 -*-
"""把 .lceda_symbols.json 里的引脚表按人读格式打印出来。"""
import json
import sys

D = json.load(open('.lceda_symbols.json', encoding='utf-8'))['parts']

want = sys.argv[1:] or list(D)
for key in want:
    v = D[key]
    print('===', key, v.get('name'), 'body', v.get('bodyBBox'), 'full', v.get('fullBBox'))
    print('    pins:', len(v.get('pins') or []))
    for p in v.get('pins') or []:
        print('   {num:>4}  {name:<10} @({x:>6},{y:>6})  {side:<6} len={ln}  {dr}'.format(
            num=p['num'], name=p['name'], x=p['x'], y=p['y'],
            side=p['side'], ln=p['len'], dr=p['dir']))
    print()
