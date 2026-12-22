# Salvatore canli akis yardimcilari (saf siniflandirma + dosya hazirlik).
#
# Canli gozlemlerden cikan kurallar:
# - KO dogrudan acilista NullParam dialogu gosterir; kapatilmasi KO
#   pencere akisini sonlandirir, bu yuzden akista dialoglara dokunulmaz.
# - Salvatore dialogu #32770 sinifi, basligi Loader.exe yolu olan
#   penceredir.
# - Salvatore BOT kimligini Settings.ini'den okur; dosya KO dizininde
#   yoksa gecici kopya birakilir ve is bitince silinir.

import contextlib
import pathlib


def classify_dialog(window_class, title, child_texts):
    """Diyalog turunu doner: 'salvatore', 'ko_nullparam' veya None."""
    if window_class != "#32770":
        return None
    joined = " ".join(child_texts or [])
    if "Loader.exe" in (title or ""):
        return "salvatore"
    if "NullParam" in joined:
        return "ko_nullparam"
    return None


def should_dismiss(window_class, title, child_texts):
    """Yalniz Salvatore dialogu kapatilir; KO NullParam'a dokunulmaz."""
    return classify_dialog(window_class, title, child_texts) == "salvatore"


def next_actions(windows):
    """Pencere listesinde kapatilacak Salvatore diyaloglarinin indislerini doner.

    windows: (window_class, title, child_texts) uclulerinin listesi.
    """
    return [i for i, (cls, title, texts) in enumerate(windows)
            if should_dismiss(cls, title, texts)]


@contextlib.contextmanager
def settings_ini_copy(source_path, target_dir):
    """Settings.ini'yi hedef dizine gecici kopyalar; bitince siler.

    Hedefte dosya zaten varsa hicbir sey yapmaz (kullanicinin dosyasi
    korunur). Donen deger: kopya olusturuldu mu (bool).
    """
    target = pathlib.Path(target_dir) / "Settings.ini"
    created = False
    if not target.exists():
        target.write_bytes(pathlib.Path(source_path).read_bytes())
        created = True
    try:
        yield created
    finally:
        if created:
            try:
                target.unlink()
            except OSError:
                pass
