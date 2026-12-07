from flowchart_studio2.core import analyze_source
from flowchart_studio2.storage import save,load,recovery_path
from flowchart_studio2.export import export_scene

def test_python_graph():
    prog,scene,mapping=analyze_source('def f(x):\n    if x > 0:\n        print(x)\n    return x\n','python')
    assert scene.w>0 and scene.h>0
    assert len(scene.items)>0
    assert any(x.line==2 for x in mapping)

def test_persistence(tmp_path):
    file=tmp_path/'test.fcs'
    save(file,'print(1)','python',{'1':[5,6]})
    data=load(file)
    assert data['code']=='print(1)' and data['overrides']['1']==[5,6]
    assert recovery_path(file).endswith('.autosave')

def test_svg_pdf(tmp_path):
    _,scene,_=analyze_source('print("hello")','python')
    svg=tmp_path/'out.svg'; pdf=tmp_path/'out.pdf'
    export_scene(scene,svg); export_scene(scene,pdf)
    assert '<svg' in svg.read_text()
    assert pdf.read_bytes().startswith(b'%PDF')

def test_legacy_migration(tmp_path):
    import json
    p=tmp_path/'old.json'
    p.write_text(json.dumps({'teams':[{'code':'print(2)','lang':'Python'}], 'notes':[]}),encoding='utf8')
    assert load(p)['code']=='print(2)'
