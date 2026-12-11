"""Vela.exe için pyarrow kancası (G-181): sadece Parquet okuma/yazma için gereken parçalar pakete girer.

PyInstaller'ın hazır kancası pyarrow'un her şeyini alır: Flight (ağ RPC), S3/GCS/Azure/HDFS dosya sistemleri, ORC,
C++ başlık dosyaları ve `.lib` bağlama dosyaları. Vela bunları kullanmaz (fiyat önbelleği CSV; Parquet sadece
`pandas.read_parquet/to_parquet` ile yerel diskte). 11.12 ölçümü (Vela.exe v2026.12.11): pyarrow açılınca 86 MB,
bunun ~35 MB'ı bu parçalar. `araclar/exe_olustur.py` bu klasörü `--additional-hooks-dir` ile verir; aynı adlı kanca
hazır kancanın yerine geçer.

Programın bunlarsız çalıştığını `tests/test_masaustu.py` (modüller engellenince uygulama açılıyor ve Parquet yazıp
okuyor) ve Windows derlemesindeki `Vela.exe --test` (Parquet denemesi) denetler.
"""

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

# Pakete alınmayan modüller (alt modülleriyle). pyarrow bunları "varsa yükle" diye içe aktarır; yoksa sessizce geçer.
LEFT_OUT = (
    "pyarrow.flight", "pyarrow._flight",
    "pyarrow._s3fs", "pyarrow._gcsfs", "pyarrow._azurefs", "pyarrow._hdfs",
    "pyarrow.orc", "pyarrow._orc", "pyarrow._dataset_orc",
    "pyarrow.cuda", "pyarrow._cuda", "pyarrow.gandiva",
    "pyarrow.substrait", "pyarrow._substrait",
    "pyarrow.parquet.encryption", "pyarrow._parquet_encryption", "pyarrow._dataset_parquet_encryption",
    "pyarrow.jvm", "pyarrow.tests", "pyarrow._pyarrow_cpp_tests", "pyarrow.benchmark",
)
# Pakete alınmayan kütüphane dosyaları (dosya adında geçen parça). arrow_substrait.dll kalır: lib.pyd ona bağlı.
LEFT_OUT_LIBRARIES = ("arrow_flight", "arrow_python_flight", "arrow_s3", "parquet_encryption", "cpp_tests")
# Derleme için olan dosyalar (C++ başlıkları, Cython kaynakları, bağlama dosyaları): çalışırken gerekmez.
SOURCE_SUFFIXES = (".h", ".hpp", ".cc", ".pyx", ".pxd", ".pxi", ".lib", ".cmake", ".pc")


def left_out_module(name: str) -> bool:
    # Linux'ta kütüphaneler (libarrow_python_flight.so) modül gibi de listelenir: adları da süzülür.
    return any(name == m or name.startswith(m + ".") for m in LEFT_OUT) or any(w in name for w in LEFT_OUT_LIBRARIES)


def kept_file(path: str) -> bool:
    """Veri/kütüphane dosyası pakete girer mi? (`path`: kaynak dosya yolu)"""
    parts = path.replace("\\", "/").split("/")
    name = parts[-1].lower()
    if "include" in parts or "tests" in parts or name.endswith(SOURCE_SUFFIXES):
        return False
    if any(word in name for word in LEFT_OUT_LIBRARIES):
        return False
    stem = name.split(".", 1)[0]  # _flight.cp312-win_amd64.pyd → _flight
    return not left_out_module(f"pyarrow.{stem}")


hiddenimports = [m for m in collect_submodules("pyarrow") if not left_out_module(m)]
excludedimports = list(LEFT_OUT)
datas = [(src, dst) for src, dst in collect_data_files("pyarrow") if kept_file(src)]
binaries = [(src, dst) for src, dst in collect_dynamic_libs("pyarrow") if kept_file(src)]

try:  # Windows: pyarrow.libs (delvewheel) içindeki msvcp140 vb. (hazır kancadaki gibi)
    from PyInstaller import compat
    from PyInstaller.utils.hooks import collect_delvewheel_libs_directory, is_module_satisfies

    if compat.is_win and is_module_satisfies("pyarrow >= 20.0.0"):
        datas, binaries = collect_delvewheel_libs_directory("pyarrow", datas=datas, binaries=binaries)
except ImportError:
    pass
