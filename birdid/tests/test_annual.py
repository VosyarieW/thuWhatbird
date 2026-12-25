from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from birdid import annual
from birdid.knowledge import load_species

NAMES = annual.catalog(load_species())
ROOT = Path(__file__).resolve().parents[2]


def parse(text, encoding="utf8"):
    return annual.analyze(text.encode(encoding), NAMES)


@pytest.mark.parametrize("place", ["清华大学附中", "清华大学深圳研究生院", "北京大学", "清华大学东门外",
                                    "清华大学附属小学", "台湾新竹清华大学", "颐和园荷塘", "清华东路"])
def test_exclude(place):
    assert annual.location(place)[0] == "out"


@pytest.mark.parametrize("place", ["荷塘", "主楼", "牡丹园", "清华大学附近", "清华大学-未确认地点"])
def test_review(place):
    assert annual.location(place)[0] == "review"


def test_example():
    data = annual.analyze((ROOT / "web/annual-sample.csv").read_bytes(), NAMES)
    assert data["stats"] == {"total": 17, "duplicates": 1, "outside": 2}
    rows = [r for r in data["rows"] if r[5] == "in" and r[0][:4] == "2026"]
    assert len(rows) == 12 and len({r[2] for r in rows}) == 7
    assert len({r[0] for r in rows}) == 9 and sum(r[3] or 0 for r in rows) == 47


def test_export():
    data = parse('Submission ID,Common Name,Scientific Name,Count,Location,Date,Observer\n'
                 'S123,Unknown,Aix galericulata,X,"Tsinghua University, Beijing",03/14/2025,Private\n')
    assert data['rows'] == [["2025-03-14","清华大学","AIX_GALERICULATA",None,0,"in"]]
    assert "Private" not in str(data) and "S123" not in str(data)


def test_gbk_and_failures():
    data = parse('明细\n观测时间,地点,鸟种,数量\n2025年3月1日,近春园,鸳鸯,2\n'
                 '2025/2/29,近春园,鸳鸯,2\n2025/4/2,水木清华,未知,1\n'
                 '2025-03-01,近春园,鸳鸯,2\n', 'gbk')
    assert data["stats"] == dict(total=4, unknown=1, invalid=1, duplicates=1)
    assert data["rows"][0][1] == "近春园"


def test_html_export():
    data = parse('<table><tr><th>日期</th><th>地址</th><th>鸟名</th></tr>'
                 '<tr><td>2026-01-01</td><td>北京市海淀区清华大学-荷塘</td><td>鸳鸯</td></tr></table>')
    assert data["rows"][0][1] == '近春园荷塘'


def test_endpoint(monkeypatch, tmp_path):
    from importlib.util import find_spec, module_from_spec
    monkeypatch.setenv("BIRDID_DB", str(tmp_path / "annual.db"))
    spec = find_spec("birdid.api.main")
    main = module_from_spec(spec)
    spec.loader.exec_module(main)
    client = TestClient(main.app)
    assert client.get('/annual.html').status_code == 200
    for bad in (b'PKxx', b'junk', b'\xd0\xcf\x11\xe0'):
        assert client.post('/annual/import', content=bad).status_code == 422
    r = client.post('/annual/import', content=(ROOT/'web/annual-sample.csv').read_bytes())
    assert r.headers['cache-control'] == 'no-store' and r.json()['stats']['total'] == 17
    monkeypatch.setattr(annual,'MAX_BYTES', 3)
    assert client.post('/annual/import', content=b'1234').status_code == 413


def test_cover():
    images = ROOT/'web/images'
    assert (images/'EMBERIZA_CIOIDES.jpg').read_bytes() == (images/'gallery/770461271.jpg').read_bytes()
