"""Kota tablosunu Hugging Face'e yükler: sahibinin hesabında gizli `ajan-kota` veri deposu (30.11).

Claude'daki kota sayfası veriyi buradan, Hugging Face bağlantısıyla okur (sayfa GitHub'a bağlanamıyor).
Sadece değişen dosyalar yüklenir. Anahtar: GitHub gizli değişkeni HF_TOKEN (kullanıcı ekler; koda yazılmaz).

Kullanım: HF_TOKEN=... python3 kota_hf.py kota.json KOTA.md
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Callable

REPO_NAME = "ajan-kota"


def readme(table: str) -> str:
    """Hugging Face sayfasında görünen açıklama: tablonun kendisi (üst bilgi veri deposu kartı için)."""
    return "---\npretty_name: Ajan kotaları\nconfigs: []\n---\n\n" + table


def publish(api, files: dict[str, bytes], download: Callable[[str, str], bytes | None],
            make_op: Callable[[str, bytes], object]) -> list[str]:
    """Gizli veri deposunu (yoksa) açar ve içeriği farklı olan dosyaları tek kayıtta yükler. Döner: yüklenenler."""
    repo_id = f"{api.whoami()['name']}/{REPO_NAME}"
    api.create_repo(repo_id, repo_type="dataset", private=True, exist_ok=True)
    changed = sorted(name for name, data in files.items() if download(repo_id, name) != data)
    if changed:
        api.create_commit(repo_id, [make_op(name, files[name]) for name in changed], repo_type="dataset",
                          commit_message="Kota tablosu")
    return changed


def main(argv: list[str]) -> int:
    token = os.environ.get("HF_TOKEN", "")
    if not token:
        print("HF_TOKEN yok; Hugging Face'e yüklenmedi.")
        return 0
    from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download

    state, table = Path(argv[0]), Path(argv[1])
    api = HfApi(token=token)

    def download(repo_id: str, filename: str) -> bytes | None:
        try:
            path = hf_hub_download(repo_id, filename, repo_type="dataset", token=token, force_download=True)
        except Exception:  # dosya ya da depo yok: yüklenecek
            return None
        return Path(path).read_bytes()

    files = {"kota.json": state.read_bytes(), "README.md": readme(table.read_text(encoding="utf-8")).encode("utf-8")}
    changed = publish(api, files, download,
                      lambda name, data: CommitOperationAdd(path_in_repo=name, path_or_fileobj=data))
    print("Yüklendi: " + ", ".join(changed) if changed else "Hugging Face'teki tablo güncel.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
