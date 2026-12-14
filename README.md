# Xiva Taxi

Android MVP uchun alohida HTTPS staging sozlamalari [ishga tushirish qo‘llanmasida](docs/DEPLOYMENT_GUIDE.md#https-staging-for-the-android-mvp).

Mahalliy sinovda yo‘lovchi Flutter ilovasida ikkita bekat tanlaydi. Django tarifni hisoblab, ikki daqiqa amal qiladigan narx taklifini beradi. Tasdiqlangan buyurtma PostgreSQL/PostGIS bazasiga yoziladi va onlayn sinov haydovchisiga taklif qilinadi. Ilova qayta ochilganda faol buyurtma ko‘rinadi. Yo‘lovchi safar boshlanguncha buyurtmani bekor qilishi mumkin.

## Windows’da ishga tushirish

Docker Desktop ishlayotganida loyiha papkasidan PowerShell orqali:

```powershell
py scripts/start_dev.py
Set-Location mobile
flutter run -d chrome --web-hostname=127.0.0.1 --web-port=8080 --dart-define-from-file=.local-booking.json
```

Skript OSRM uchun Xiva yo‘l tarmog‘ini tayyorlaydi, PostgreSQL, Redis va Django xizmatlarini ishga tushiradi, migratsiyalarni bajaradi va Flutter konfiguratsiyasini tayyorlaydi. Tayyor marshrut qiymatlari bilan alohida sinov uchun `py scripts/start_dev.py --fixture-routing` ishlating. [Flutter SDK yo‘riqnomasi](docs/LOCAL_TOOLCHAIN.md)

Android emulyatori uchun loyiha ildizidan `py scripts/start_dev.py --android-emulator`, so‘ng `mobile` papkasida `flutter run -d <qurilma-id> --dart-define-from-file=.local-booking.json` buyrug‘ini ishlating. USB qurilmada `adb reverse tcp:8000 tcp:8000` bilan standart `127.0.0.1` konfiguratsiyasi ishlatiladi. Sinov konfiguratsiyasi va kalitlari Git’dan chiqarilgan. Sinov tokenlari ilovaga qo‘shiladi va faqat shu mahalliy demo uchun mo‘ljallangan.

## Haydovchiga taklif yuborish

1. **Haydovchi** bo‘limiga o‘ting va **Onlayn bo‘lish** tugmasini bosing.
2. **Yo‘lovchi** bo‘limida bekatlar, narx va buyurtmani tasdiqlang.
3. **Haydovchi** bo‘limida kelgan taklifni 20 soniya ichida qabul qiling yoki rad eting.
4. **Yo‘lovchi** bo‘limida qabul qilingan buyurtma, haydovchi ismi, mashina va sinov raqamini ko‘ring.

`py scripts/start_dev.py --driver demo-driver-2` Flutter’ni ikkinchi sinov haydovchisiga ulaydi. O‘zgargan konfiguratsiya bilan Flutter’ni qayta ishga tushiring. Bir haydovchi rad etsa, onlayn va bo‘sh bo‘lgan keyingi haydovchiga taklif yuboriladi. Qidiruv 120 soniyadan oshmaydi. Qabul qilish va bekor qilish bir vaqtda bajarilsa, DB tranzaksiyasi versiya bo‘yicha faqat bittasini tasdiqlaydi.

## Safarni yakunlash

1. Haydovchi **Yo‘lga chiqdim**, so‘ng **Yetib keldim** tugmalarini bosadi.
2. Yo‘lovchi ekranida to‘rt raqamli PIN chiqadi. Haydovchi PINni kiritib, **Safarni boshlash** tugmasini bosadi.
3. Haydovchi **Safarni yakunlash** tugmasini bosadi. Ikkala tomonda tasdiqlangan narx ko‘rinadi. Soat belgisi **Safar tarixi**ni ochadi.

PIN faqat tegishli yo‘lovchining safar tafsilotlarida ko‘rinadi va safar boshlangan zahoti yashiriladi. Besh marta xato PIN yuborilganda boshlash bloklanadi. Demo rejimida yo‘lovchi boshlanmagan buyurtmani bekor qilib, yangi buyurtma berishi mumkin.

## Tekshiruvlar

```powershell
docker compose exec -T backend python manage.py check
docker compose exec -T backend python manage.py makemigrations --check --dry-run
docker compose exec -T backend python manage.py test booking
Set-Location mobile
flutter analyze
flutter test
```

`POST /api/v1/fare-quotes/`, `POST /api/v1/rides/` va bekor qilish amali UUID `Idempotency-Key` sarlavhasini qabul qiladi. Narx faqat backendda hisoblanadi. Buyurtma narx taklifiga bir marta bog‘lanadi. Bazadagi cheklov hamda tranzaksiya bir yo‘lovchiga ikki faol buyurtma yaratilishiga yo‘l qo‘ymaydi.

## Naqd to‘lov va daromad

Safar yakunlangach haydovchi **Naqd to‘lov qaydi**ni ochadi va **Naqd pulni oldim** yoki **Naqd pul olinmadi**ni tanlaydi. Qayd yo‘lovchining safar hisobida ko‘rinadi. Yon paneldagi **Daromad** tugmasi so‘nggi 30 kunning safar haqi, komissiyasi, komissiyadan keyingi daromadi va naqd to‘lov holatlarini ko‘rsatadi.

Yangi demo narx taklifida komissiya 10% qilib saqlanadi. 6 600 so‘mlik safar uchun komissiya 660 so‘m va sof daromad 5 940 so‘m. Shu versiyagacha berilgan takliflarda komissiya 0% bo‘lib qoladi. Avval yakunlangan safarlar tarixda saqlanadi, ularning to‘lov holati va daromadi orqaga qarab hisoblanmaydi.

Haydovchining qaydi safar hisobida tasdiqlanmagan naqd ma’lumot sifatida ko‘rsatiladi. Fiskal chek, komissiyani o‘tkazish va moliyaviy nizoni hal qilish uchun alohida jarayonlar rejalashtirilgan.

Chrome orqali alohida PostgreSQL/PostGIS bazasida buyurtmadan naqd to‘lov qaydigacha bo‘lgan oqim tekshirildi. Yo‘lovchi safar hisobida 6 600 so‘mni ko‘rdi. Haydovchi daromadi ekranida 660 so‘m komissiya va 5 940 so‘m sof daromad chiqdi.

## GPS va safar xaritasi

Android’da **Haydovchi** ekranidan **Onlayn bo‘lish** tugmasini bosing va joylashuvga ruxsat bering. Ilova birinchi aniq GPS nuqtasini 45 soniyagacha kutadi. GPS aniqligi 100 metr ichida va koordinata Xiva sinov hududida bo‘lishi kerak. Haydovchi ekrani old planda ochiq turganda ilova taxminan har 5 soniyada oxirgi nuqtani yuboradi. Chrome odatda demo koordinatalarini ishlatadi. Brauzer joylashuvini sinash uchun ishga tushirish buyrug‘iga `--dart-define=KHIVA_LOCATION_MODE=gps` qo‘shing va brauzerda joylashuvga ruxsat bering.

Buyurtma qidiruvi GPS koordinatasini oladi. 30 soniyadan eski nuqta qidiruv va kelganlikni tekshirishda ishlatilmaydi. GPS rejimida **Yetib keldim** uchun jo‘nash bekatidan 150 metr ichida, **Safarni yakunlash** uchun manzildan 300 metr ichida bo‘lish kerak. Safar tayinlangach, yo‘lovchi xaritada oxirgi koordinata va uning yangiligini ko‘radi. Aniq nuqta 5 daqiqadan keyin bazadan tozalanadi. Oflayn bo‘lish uni darhol o‘chiradi.

Xarita Xiva yo‘llarining ilovaga qo‘shilgan nusxasini chizadi. **Ichan qal’a · Ota darvoza** bekati darvozaning g‘arb tomonidagi avtomobil yo‘li yonida. Yangi narx takliflari uchun mahalliy OSRM shu yo‘l tarmog‘idan masofa va taxminiy vaqtni hisoblaydi. Tarif stavkalari sinov uchun mo‘ljallangan. Tasdiqlangan safarning narxi taklifdan olinadi. [Marshrut ma’lumotlari va litsenziya](routing/README.md)

## Jonli safar yangilanishlari

Yo‘lovchi ekrani ochiq turganda ilova WebSocket orqali safar holati va GPS o‘zgarishi haqida signal oladi va safar tafsilotlarini REST orqali yangilaydi. Signal kelmasa, ilova ulanishda har 6 soniyada, uzilishda har 2 soniyada tekshiradi. Ulanish uchun 30 soniyalik bir martalik chipta ishlatiladi. Xizmat Docker’dagi Redis orqali yangilanish yuboradi. [WebSocket shartnomasi](docs/WEBSOCKET_SPECIFICATION.md)
