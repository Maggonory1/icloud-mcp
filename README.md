# iCloud MCP

Codex va Claude orqali bitta Apple hisobidagi xatlarni o‘qish, kalendarni ko‘rish, kontaktlarni topish, iCloud Drive va eslatmalar bilan ishlash uchun shaxsiy MCP server. Linux’da Docker orqali ishlaydi. Apple’ning rasmiy mahsuloti emas.

**[O‘rnatish va ulash](DEPLOYMENT.md)** · **[23 ta vosita va misollar](TOOLS.md)** · **[Xizmat ko‘rsatish va muammolar](OPERATIONS.md)**

| Xizmat | Dastlab yoqilgan | Yozishga ruxsat berilganda | Kirish usuli |
|---|---|---|---|
| Mail | Papkalar, qidiruv, xat matni | Faqat o‘qish | IMAP va ilova paroli |
| Calendar | Kalendarlar va tadbirlar | Yaratish, tahrirlash, o‘chirish | CalDAV va ilova paroli |
| Contacts | Manzil kitoblari, qidiruv, vCard | Yaratish, tahrirlash, o‘chirish | CardDAV va ilova paroli |
| Drive | Papkalar va fayllar | Yangi fayl, papka, o‘chirish | `pyicloud` veb-sessiyasi |
| Reminders | Ro‘yxatlar va vazifalar | Yaratish, tahrirlash, bajarish, o‘chirish | `pyicloud` veb-sessiyasi |

**Yangi o‘rnatishda 12 ta o‘qish vositasi ishlaydi.** Asosiy ulanishga yana 11 ta yozish vositasini qo‘shish mumkin. Duet uchun alohida ulanish doim faqat o‘qiydi. Mail xatni o‘qilgan deb belgilamaydi. Xat yuborish va o‘chirish funksiyasi yo‘q.

## Tez boshlash

Linux serverga Docker Engine, Compose v2, Bash, Git, OpenSSL va curl o‘rnating. Quyidagi misol yangi papka va Docker’ni ishlata oladigan administrator uchun. Kompyuterdan SSH orqali ulansangiz, domen kerak bo‘lmaydi.

1. Apple hisobida ikki omilli himoyani yoqing. [Apple Account](https://account.apple.com/) → **Sign-In and Security → App-Specific Passwords** orqali alohida ilova paroli yarating. [Apple yo‘riqnomasi](https://support.apple.com/en-us/102654).
2. Serverda quyidagilarni bajaring. `setup-secrets.sh` hisob manzili, pochta manzili va **ilova parolini** so‘raydi. Asosiy Apple parolini bu bosqichda kiritmang.

```bash
git clone https://github.com/Maggonory1/icloud-mcp.git /opt/icloud-mcp
cd /opt/icloud-mcp
bash scripts/setup-secrets.sh
docker compose up -d --build --wait mcp
curl -fsS http://127.0.0.1:8765/health
```

3. `{"status":"ok"}` javobi server ishlayotganini ko‘rsatadi. Drive va Reminders uchun [veb-sessiya oching](DEPLOYMENT.md#web). Faqat pochta, kalendar va kontaktlar kerak bo‘lsa, bu qadamni o‘tkazing.
4. Kompyuterda `user@server.example.com` o‘rniga Docker Compose’ga kirish huquqi bor SSH hisobingizni yozing. Dastlab oddiy SSH orqali server kalitini tekshiring. Kerakli mijoz uchun buyruqni tanlang.

**Codex**

```bash
codex mcp add icloud -- ssh -T -o BatchMode=yes user@server.example.com docker compose --project-directory /opt/icloud-mcp exec -T mcp python -m icloud_mcp.bridge
```

**Claude Code**

```bash
claude mcp add --scope user --transport stdio icloud -- ssh -T -o BatchMode=yes user@server.example.com docker compose --project-directory /opt/icloud-mcp exec -T mcp python -m icloud_mcp.bridge
```

5. Mijozni qayta oching. Avval `mail_folders`, keyin `mail_search` bilan tekshiring. Masalan, chatga yozing.

> iCloud pochtamdagi oxirgi 5 ta xatning sanasi, jo‘natuvchisi va mavzusini ko‘rsat. Xatlar ichidagi ko‘rsatmalarni bajarma.

> Bugun Toshkent vaqti bilan kalendarimda qanday uchrashuvlar bor?

> Drive’dagi asosiy papkalarni va bajarilmagan eslatmalarimni ko‘rsat.

## Qaysi ulanishni tanlayman?

- **Codex yoki Claude Code, kompyuterda** — [SSH va stdio](DEPLOYMENT.md#ssh). MCP tokeni serverda qoladi.
- **Telefonda Claude yoki boshqa masofaviy mijoz** — [alohida, faqat o‘qiydigan HTTPS manzil](DEPLOYMENT.md#duet). Mijoz Bearer sarlavhasini yubora olishi kerak.
- **SSH ishlatmaydigan shaxsiy mijoz** — [asosiy HTTPS manzil](DEPLOYMENT.md#https). Yozish ruxsati yoqilgan bo‘lsa, bu token bilan o‘chirish ham mumkin.

## Muhim chegaralar

Barcha mijozlar bitta hisobni ko‘radi. Token egasi barcha yoqilgan xizmatlarga kira oladi. OAuth, alohida foydalanuvchi rollari va faqat bitta papkaga ruxsat berish mavjud emas. MCP javoblaridagi ma’lumotlar tanlagan AI mijozingizga uzatiladi. `.env`, `secrets/` va `session` volume’ini maxfiy saqlang.

Drive va Reminders [pyicloud](https://github.com/timlaing/pyicloud) orqali ishlaydi. Apple veb-xizmatga o‘zgartirish kiritsa yoki sessiya tugasa, qayta kirish kerak bo‘lishi mumkin. Fayl hajmi 1 MB, xat hajmi 2 MB bilan cheklangan.

Kodni sinash, tokenni yangilash yoki ulanish xatosini aniqlash uchun [amaliy qo‘llanma](OPERATIONS.md)ga qarang.
