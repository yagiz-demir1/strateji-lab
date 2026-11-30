"""kota_hf.py testleri: Hugging Face'e yükleme (sahte API ile, ağsız)."""

import kota_hf


class FakeApi:
    def __init__(self, name="kisi", remote=None):
        self.name = name
        self.remote = dict(remote or {})
        self.calls = []

    def whoami(self):
        return {"name": self.name}

    def create_repo(self, repo_id, **kwargs):
        self.calls.append(("create_repo", repo_id, kwargs))

    def create_commit(self, repo_id, operations, **kwargs):
        self.calls.append(("create_commit", repo_id, [op[0] for op in operations], kwargs))
        for path, data in operations:
            self.remote[path] = data


def download_from(api):
    def download(repo_id, filename):
        return api.remote.get(filename)
    return download


def test_publish_creates_private_dataset_and_uploads_only_changed_files():
    api = FakeApi(remote={"README.md": b"ayni"})
    changed = kota_hf.publish(api, {"kota.json": b"{}", "README.md": b"ayni"}, download_from(api),
                              make_op=lambda path, data: (path, data))
    assert changed == ["kota.json"]
    create = api.calls[0]
    assert create[0] == "create_repo" and create[1] == "kisi/ajan-kota"
    assert create[2]["private"] is True and create[2]["repo_type"] == "dataset" and create[2]["exist_ok"] is True
    commit = api.calls[1]
    assert commit[1] == "kisi/ajan-kota" and commit[2] == ["kota.json"] and commit[3]["repo_type"] == "dataset"


def test_publish_does_nothing_when_remote_is_the_same():
    api = FakeApi(remote={"kota.json": b"{}"})
    assert kota_hf.publish(api, {"kota.json": b"{}"}, download_from(api), make_op=lambda p, d: (p, d)) == []
    assert [call[0] for call in api.calls] == ["create_repo"]


def test_readme_wraps_the_table_for_the_hugging_face_page():
    readme = kota_hf.readme("# Ajan kotaları\n\ntablo\n")
    assert readme.startswith("---\n") and "pretty_name" in readme and readme.rstrip().endswith("tablo")
