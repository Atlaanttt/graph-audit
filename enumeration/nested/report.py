from pathlib import Path
import json,csv,sys
w=Path(__file__).resolve().parent
def read(name):
    with (w/'results'/(name+'.csv')).open() as fp:return list(csv.DictReader(fp))
d=json.loads((w/'design.json').read_text())
db={}
for r in read('summary'):
    k=r['graph']
    stats=[len(r['paths'].split())]+[int(r[a]) for a in ['retained','revoked','unresolved']]+[r['min_cut']+(' до '+r['max_min_proof'] if r['min_cut']!=r['max_min_proof'] else '')]
    methods=[[int(x[a]) for a in ['supported','unsupported','unresolved','needless']] for x in read('methods') if x['graph']==k]
    pairs=[]
    for x,y in zip(read('two_gaps'),read('interaction'),strict=True):
        if x['graph']!=k:continue
        assert x['hidden']==y['hidden'] and k==y['graph']
        pairs.append([x['hidden']]+[int(x[a]) for a in ['retained','revoked','certified']]+[int(y[a]) for a in ['pivotal_first','pivotal_second','interaction']])
    assert len(pairs)==28
    db[k]=dict(edges=d[k].split(),summary=stats,den=int(r['denied']),p=pairs,methods=methods)
rows=read('summary')[1:]
assert [sum(int(r[a]) for r in rows) for a in ['retained','revoked','unresolved','influential','overcount','overviews']]==[4409,12697,15699,36528,4786,3409]
assert {r[0]:r[1:4] for r in db['series']['p'] if r[0] in ['SA+AC','SA+BC','SA+CD']}=={'SA+AC':[7,36,144],'SA+BC':[0,43,172],'SA+CD':[4,39,156]}
assert any(x['graph']=='series' and x['view']=='111?110?' and x['extra']=='BC' and x['relevant']=='ET' for x in read('views'))
note="""<section><h2>Как отделить важный пропуск от лишнего</h2>
<p>На пяти новых схемах мы проверили <b>32 805 наблюдений</b>. В 4 409 доказано сохранение доступа, в 12 697 доказан отзыв, в 15 699 остаются оба исхода. В последних было 51 406 пропущенных значений. Простое правило «связь входит хотя бы в один возможный путь» выделило 41 314 из них. Попарная проверка полных состояний подтвердила влияние 36 528. Оставшиеся <b>4 786 отметок в 3 409 наблюдениях</b> оказались лишними.</p>
<h3>Пример с двумя разветвлениями</h3><p>Сотрудник уже достигает C через A. Существование связи B → C неизвестно. Дальше путь через D закрыт, а от C до E связь есть. Неизвестно, имеет ли E право на документ. Для решения достаточно проверить E → T. Если оно есть, путь через A работает независимо от B. Если его нет, оба выхода закрыты. Уточнение B → C ничего не меняет.</p>
<p><b>Проверка для каждого пропуска.</b> Выберите возможный простой путь через это ребро. Сохраните все подтверждённые связи и добавьте только неизвестные рёбра выбранного пути. Если удаление проверяемого ребра делает документ недостижимым хотя бы для одного такого пути, ответ зависит от него. Достаточность следует из двух полученных графов. Для необходимости возьмите полное состояние, где удаление меняет ответ. Любой сохранившийся до удаления простой путь использует это ребро. Отключение остальных неизвестных связей не создаст новый обход.</p>
<p class="note">Результат совпал с прямым сравнением пар состояний во всех случаях. Уточнение касается объяснения решения, точность двух крайних состояний не меняется. Данные примера находятся в строке series, 111?110? файла views.csv. Один пропуск в разных наблюдениях считается несколько раз.</p></section>"""
page=(w/'report_template.html').read_text(encoding='utf8').replace('DATA_HERE',json.dumps(db,separators=(',',':'))).replace('<section><h2>Что проверялось',note+'<section><h2>Что проверялось')
page=page.replace('для равновесных комбинаций','при одинаковом весе всех комбинаций').replace('Нажмите на серое ребро, чтобы изменить пару.', 'Нажмите на серое ребро, чтобы заменить второй пропуск. Три кнопки ниже возвращают к сравнению на графе с двумя разветвлениями.')
Path(sys.argv[1]).write_bytes(page.encode('utf8'))

