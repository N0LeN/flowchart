import pytest
from flowchart_studio2.storage import save, load, recovery_path

def test_roundtrip_unicode(tmp_path):
    path = tmp_path / 'example.fcs'
    save(path, 'print("Привет")', 'python', {'3': [10, 20]})
    obj = load(path)
    assert obj['code'] == 'print("Привет")'
    assert obj['overrides']['3'] == [10, 20]
    assert recovery_path(path).endswith('.fcs.autosave')

def test_invalid_project(tmp_path):
    path = tmp_path / 'bad.fcs'
    path.write_text('{"format_version":2,"code":17}', encoding='utf8')
    with pytest.raises(ValueError): load(path)
