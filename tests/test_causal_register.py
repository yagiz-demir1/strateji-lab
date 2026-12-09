"""G-151: deneme kaydının sağlamlığı. Yarım kalmış satır yeni kaydı bozmaz; aynı anda yazan iş parçacıkları ve
süreçler numara çakıştırmaz, satır kaybetmez."""

import multiprocessing
import threading

from vela.causal import forward, trials


def test_add_after_a_truncated_last_line_keeps_the_new_row(tmp_path):
    """Program yazarken kapanırsa son satır yarım ve satır sonu olmadan kalır; yeni satır ona yapışmamalı."""
    path = tmp_path / "denemeler.jsonl"
    register = trials.Register(path)
    register.add({"source": "hipotez", "p_discovery": 0.01})
    with open(path, "a", encoding="utf-8") as handle:
        handle.write('{"source": "arama", "p_disc')  # yarım satır, \n yok
    row = register.add({"source": "hipotez", "p_discovery": 0.02})
    fresh = trials.Register(path)
    assert [r["p_discovery"] for r in fresh.all()] == [0.01, 0.02]
    assert fresh.skipped == 1 and row["id"] == 2


def test_threads_adding_at_once_get_unique_ids_and_lose_nothing(tmp_path):
    path = tmp_path / "denemeler.jsonl"
    barrier = threading.Barrier(8)

    def worker(number):
        register = trials.Register(path)  # her iş parçacığının kendi nesnesi (web isteği ve arama gibi)
        barrier.wait()
        for i in range(25):
            register.add({"source": "arama", "who": number, "i": i})

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    rows = trials.Register(path).all()
    assert len(rows) == 200
    assert sorted(r["id"] for r in rows) == list(range(1, 201))


def _process_worker(path, count):
    register = forward.ForwardLog(path)
    for i in range(count):
        register.add({"spec": {}, "i": i})


def test_processes_adding_at_once_get_unique_ids(tmp_path):
    path = tmp_path / "ileri.jsonl"
    context = multiprocessing.get_context("spawn")
    workers = [context.Process(target=_process_worker, args=(str(path), 15)) for _ in range(3)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(60)
        assert worker.exitcode == 0
    ids = [r["id"] for r in trials.Register(path).all()]
    assert sorted(ids) == list(range(1, 46))
