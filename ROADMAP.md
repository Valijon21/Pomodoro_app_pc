# Pomodoro Pro — Rivojlantirish Rejasi (Roadmap)

**Repository:** `https://github.com/Valijon21/Pomodoro_app_pc.git` (`main`)  
**Joriy holat:** Windows 10/11 (64-bit) uchun barqaror ilova, 29 ta avtomatik test (`unittest`), `PyInstaller` orqali `.exe` va `PomodoroPro_Win64.zip` tayyor.

---

## 1-bosqich: Repozitoriy tozaligi va Hujjatlar
- [x] **Task 1.1:** Ildiz papkadagi eski sinov fayllarini (`test_uiautomation.py`, `test_uiautomation2.py`, `test_uiautomation3.py`, `insert_mock_data.py`) olib tashlash yoki `scripts/` papkasiga tartiblash.
- [x] **Task 1.2:** `README.md` ni yangilash — vazifani tahrirlash/o‘chirish, klassik budilnik, `PBKDF2` xavfsizligi, `Windows 10/11 (64-bit)` talabi, `unittest` testlarini ishga tushirish va `PyInstaller` orqali `.exe` yig‘ish yo‘riqnomasini qo‘shish.

## 2-bosqich: Brending va Ikonka
- [x] **Task 2.1:** `assets/icons/app.ico` faylini tayyorlash va joylashtirish.
- [x] **Task 2.2:** `main.py` da oyna ikonkasini (`iconbitmap(...)`) ulash hamda `PomodoroPro.spec` ga `icon='assets/icons/app.ico'` va `datas` qo‘shish.

## 3-bosqich: Foydalanuvchi qulayligi (UX) va Windows integratsiyasi
- [x] **Task 3.1 (Maxsus budilnik tanlash UI):** `views/settings_view.py` ga `custom_alarm_path` uchun fayl tanlash tugmasini qo‘shish va `data/translations.json` (`uz`, `ru`, `en`) ga yangi tarjima kalitlarini kiritish.
- [x] **Task 3.2 (Zamonaviy Toast bildirishnoma):** Eski `win10toast` o‘rniga `winotify` ga o‘tish (`requirements.txt`, `views/timer_view.py`, `PomodoroPro.spec`).
- [x] **Task 3.3 (System Tray rejimi — ixtiyoriy):** `pystray` orqali oyna yopilganda/minimallashtirilganda tray’da qolib, taymer holatini va tezkor boshqaruv menyusini ko‘rsatish.

## 4-bosqich: Sifat nazorati (CI/CD) va Installer
- [x] **Task 4.1 (GitHub Actions CI):** `.github/workflows/ci.yml` yaratib, har `push` va PR da `py_compile` hamda `unittest` testlarini `windows-latest` runner’da avtomatik tekshirish.
- [x] **Task 4.2 (Qayta yig‘ish va Installer):** Yangilangan `PomodoroPro.spec` bilan `PomodoroPro.exe` va `PomodoroPro_Win64.zip` ni qayta yig‘ish; ixtiyoriy ravishda Inno Setup (`.iss`) orqali Desktop/Start Menu yorlig‘i yaratadigan `PomodoroPro_Setup.exe` tayyorlash.
- [x] **Task 4.3 (GitHub’ga chiqarish):** Barcha o‘zgarishlarni toza commitlar bilan `origin/main` ga push qilish (`PomodoroPro_Win64.zip` ni GitHub Releases’ga qo‘lda yuklash uchun tayyor).

