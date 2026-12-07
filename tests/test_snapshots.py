from flowchart_studio2.storage import save_snapshot, list_snapshots, load

def test_snapshot_rotation(tmp_path):
    path = tmp_path / 'recovery.fcs'
    for i in range(14):
        save_snapshot(path, f'print({i})', 'python')
    files = list_snapshots(path)
    assert len(files) == 10
    assert load(files[0])['code'] == 'print(13)'
    assert load(files[-1])['code'] == 'print(4)'
