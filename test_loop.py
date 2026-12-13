"""Pruebas de la vigilancia del cupo de procesos de loop.py."""

import loop


def _m(usados, tope, procesos=10, zombis=0):
    return {"procesos": procesos, "zombis": zombis, "usados": usados, "tope": tope}


def test_cupo_sano_no_dispara():
    assert not loop._cupo_agotandose(_m(4, 1000))


def test_cupo_trabado_como_en_diciembre_dispara():
    # El estado real observado del 6 al 13-dic-2026.
    assert loop._cupo_agotandose(_m(985, 1000))


def test_justo_en_el_umbral_dispara():
    assert loop._cupo_agotandose(_m(500, 1000))
    assert not loop._cupo_agotandose(_m(499, 1000))


def test_sin_tope_o_sin_medida_no_dispara():
    # Fuera de un contenedor (o con pids.max = "max") no hay cupo que vigilar:
    # nunca hay que matar el proceso a ciegas.
    assert not loop._cupo_agotandose(_m(985, None))
    assert not loop._cupo_agotandose(_m(None, None))
    assert not loop._cupo_agotandose({"procesos": None, "zombis": None,
                                      "usados": None, "tope": None})


def test_descripcion_muestra_zombis_y_cupo():
    texto = loop._describir_procesos(_m(985, 1000, procesos=984, zombis=970))
    assert texto == "984 procesos (970 zombis), PIDs del contenedor 985/1000"


def test_descripcion_sin_proc():
    assert loop._describir_procesos({"procesos": None, "zombis": None,
                                     "usados": None, "tope": None}) == "no medible"


def test_medir_lee_estado_zombi(tmp_path, monkeypatch):
    # Simula /proc con un proceso vivo, uno zombi cuyo nombre trae ") Z" para
    # confundir, y un cgroup con cupo.
    proc = tmp_path / "proc"
    (proc / "1").mkdir(parents=True)
    (proc / "1" / "stat").write_text("1 (python) S 0 1 1")
    (proc / "7").mkdir()
    (proc / "7" / "stat").write_text("7 (chrome) Z 1 7 7")
    (proc / "9").mkdir()
    (proc / "9" / "stat").write_text("9 (raro) Z (x) R 1 9 9")
    (proc / "self").mkdir()
    cg = tmp_path / "cg"
    cg.mkdir()
    (cg / "pids.current").write_text("3\n")
    (cg / "pids.max").write_text("1000\n")

    real_listdir, real_open = loop.os.listdir, open

    def fake_listdir(p):
        return real_listdir(proc) if p == "/proc" else real_listdir(p)

    def fake_open(p, *a, **k):
        p = str(p)
        if p.startswith("/proc/"):
            p = str(proc) + p[len("/proc"):]
        elif p == "/sys/fs/cgroup/pids.current":
            p = str(cg / "pids.current")
        elif p == "/sys/fs/cgroup/pids.max":
            p = str(cg / "pids.max")
        return real_open(p, *a, **k)

    monkeypatch.setattr(loop.os, "listdir", fake_listdir)
    monkeypatch.setattr("builtins.open", fake_open)

    m = loop._medir_procesos()
    assert m == {"procesos": 3, "zombis": 1, "usados": 3, "tope": 1000}
