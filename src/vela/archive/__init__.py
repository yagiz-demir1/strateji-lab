"""Zaman damgalı piyasa verisi arşivi (G-054).

Kur, faiz ve emtia serilerini her gün bilinen hâliyle saklar; sonradan
düzeltilen değerlerin geçmişe sızmasını engeller.
"""

from vela.archive.snapshot import ARCHIVE_SERIES, as_known_on, take_snapshot

__all__ = ["ARCHIVE_SERIES", "as_known_on", "take_snapshot"]
