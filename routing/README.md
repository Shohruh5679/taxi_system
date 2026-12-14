# Xiva avtomobil marshrutlari

`khiva-261120.osm.pbf` Xiva va uning atrofidagi OpenStreetMap ma’lumotlarini o‘z ichiga oladi. Nusxa Geofabrik’ning 2026-yil 20-noyabrdagi O‘zbekiston OSM faylidan ajratilgan. Ma’lumotlar © OpenStreetMap contributors va ODbL 1.0 litsenziyasi bo‘yicha tarqatiladi. [Geofabrik manbasi](https://download.geofabrik.de/asia/uzbekistan/uzbekistan-261120.osm.pbf) · [OpenStreetMap litsenziyasi](https://www.openstreetmap.org/copyright)

`py scripts/prepare_routing.py` paketdagi nusxaning SHA-256 qiymatini tekshiradi va OSRM 6.0.0 avtomobil profili bilan mahalliy tarmoqni tayyorlaydi. Asl fayl mavjud bo‘lsa, `py scripts/prepare_routing.py --pbf uzbekistan-261120.osm.pbf` yo‘l tarmog‘ini o‘sha fayldan tayyorlay oladi. Skript yangi tarmoq kerak bo‘lganda tayyorlashni bajaradi. [OSRM qo‘llanmasi](https://github.com/Project-OSRM/osrm-backend#quick-start)

Marshrut hisoblash Docker ichida bajariladi. OSRM tanlangan bekatlarni 180 metrgacha yaqin avtomobil yo‘liga moslaydi. Taxminiy vaqt yo‘lning OSM ma’lumotlariga tayanadi. Jonli tirbandlik ma’lumoti ishlatilmaydi. Marshrut topilmasa yoki OSRM ishlamasa, yangi narx taklifi berilmaydi.
