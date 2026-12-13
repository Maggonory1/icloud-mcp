# Xizmat ko‘rsatish va muammolarni hal qilish

[Asosiy sahifa](README.md) · [O‘rnatish](DEPLOYMENT.md) · [Vositalar](TOOLS.md)

## Tezkor tekshiruv

```bash
cd /opt/icloud-mcp
docker compose config -q
docker compose ps
curl -fsS http://127.0.0.1:8765/health
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8765/mcp
docker compose logs --tail=50 mcp
```

`/health` uchun `{"status":"ok"}`, tokensiz `/mcp` uchun `401` kutiladi. Bular Apple hisobini tekshirmaydi. Mijozdan navbat bilan `mail_folders`, `calendar_list`, `contacts_addressbooks`, `drive_list` va `reminders_lists` ni sinang. Loglarni ulashishdan oldin manzillar, ID’lar, tokenlar va shaxsiy matnlarni olib tashlang.

| Alomat | Nima qilish kerak |
|---|---|
| SSH terminalda ishlaydi, MCP ishga tushmaydi | `ssh -T -o BatchMode=yes` bilan parolsiz tekshiring. Docker ruxsati va loyiha yo‘lini tekshiring. SSH ishga tushganda stdout’ga ortiqcha matn chiqmasin. [Windows misoli](DEPLOYMENT.md#ssh) |
| HTTPS’da `401` | Mijoz yuborayotgan `Authorization: Bearer` sarlavhasini va aynan shu ulanish tokenini tekshiring. Duet va asosiy tokenlar farq qiladi |
| `404` yoki `421` | Tashqi yo‘l `/mcp` bo‘lsin. DNS, Caddy sayti, `Host` va `MCP_DOMAIN` yoki `MCP_DUET_HOST` mosligini tekshiring. Duet saytida `/health` uchun `404` kutiladi |
| `502` | Avval hostdagi `127.0.0.1:8765/health` ni tekshiring. Hostdagi Caddy `127.0.0.1:8765` ga, Compose Caddy `mcp:8000` ga ulanadi |
| `Permission denied` | `stat -c '%u %a %n' secrets/*` bilan egasi 10001, rejimi 400 ekanini tekshiring. Fayllarni hammaga o‘qish uchun ochmang |
| Mail ishlamaydi, Calendar ishlaydi | `ICLOUD_MAIL_USERNAME` ni tekshiring. IMAP uchun 993 portga chiquvchi aloqa kerak |
| Drive yoki Reminders login so‘raydi | [Veb-sessiyani yangilang](DEPLOYMENT.md#web). `session` volume’i avvalgi Compose loyihasiga tegishli ekanini tekshiring |
| 12 ta vosita ko‘rinadi | Duet uchun bu doimiy. Asosiy mijozda [yozishga ruxsatni](DEPLOYMENT.md#writes) tekshiring va qayta ulaning |
| `Contact changed` | Joriy vCard va `etag` ni `contacts_get` bilan yana oling |
| Yozish vaqtida aloqa uzildi | Holatni o‘qib, amal bajarilganini tekshiring. Ko‘r-ko‘rona takrorlash dublikat yaratishi mumkin |

## Parollar va tokenlarni yangilash

**Ilova paroli.** [Apple Account](https://account.apple.com/) orqali yangisini yarating. Asosiy Apple paroli o‘zgarsa, [avvalgi ilova parollari bekor qilinadi](https://support.apple.com/en-us/102654). Serverda quyidagi skriptni ishga tushiring.

```bash
cd /opt/icloud-mcp
bash scripts/update-mail-login.sh
```

Pochta manzili o‘zgarmasa Enter bosing. Ilova parolini to‘rtta guruh shaklida kiriting. Skript konteynerni qayta yaratadi. Mail, Calendar va Contacts bitta ilova parolidan foydalanadi. Ularni tekshirib, eski parol hali faol bo‘lsa Apple hisobida bekor qiling.

**MCP tokeni.** Quyidagi misol asosiy tokenni almashtiradi. Duet uchun `token=secrets/duet_mcp_token` qatorini ishlating. Yangi qiymatni himoyalangan kanal bilan tegishli HTTPS mijozlariga yetkazing. SSH bridge qayta ulanganda serverdan yangi qiymatni o‘qiydi.

```bash
cd /opt/icloud-mcp
(
  set -eu
  umask 077
  token=secrets/mcp_token
  test -s "$token"
  tmp=$(mktemp secrets/.rotate.XXXXXX)
  trap 'rm -f -- "$tmp"' EXIT
  openssl rand -hex 32 > "$tmp"
  chmod 0400 "$tmp"
  chown 10001:10001 "$tmp"
  mv -- "$tmp" "$token"
  docker compose up -d --force-recreate --no-deps --wait mcp
)
```

Token oshkor bo‘lsa, darhol almashtiring. Ruxsatsiz kirish gumoni bo‘lsa, avval `docker compose stop mcp` bilan kirishni to‘xtating. Apple sessiyasi oshkor bo‘lsa, Apple hisobidan veb-sessiyalarni bekor qiling. Faqat MCP tokenini almashtirish Apple sessiyasini bekor qilmaydi.

## Zaxira, yangilash va to‘xtatish

- Avval `git rev-parse HEAD` natijasini saqlang. `.env`, `secrets/`, `compose.override.yaml` va Caddy sozlamalarini shifrlangan joyga zaxiralang. Zaxirani Git’ga qo‘shmang.
- Sessiyani zaxiralamasdan, tiklashdan keyin qayta login qilish mumkin. Agar saqlasangiz, `mcp` ni to‘xtating va `session` volume’ini maxfiy ma’lumot sifatida himoyalang. `docker compose down -v` volume’larni ham o‘chiradi. Oddiy yangilashda bu buyruq kerak emas.
- Yangilashdan oldin o‘zgarishlarni ko‘ring. `compose.override.yaml` mahalliy fayl bo‘lgani uchun uni yangi `compose.duet.yaml` bilan solishtiring.

```bash
cd /opt/icloud-mcp
git status --short
git fetch origin
git diff --stat HEAD..origin/main
git merge --ff-only origin/main
docker compose config -q
docker compose up -d --build --wait mcp
curl -fsS http://127.0.0.1:8765/health
```

Compose Caddy ham ishlatilsa, unga tegishli o‘zgarishlardan keyin `docker compose --profile public up -d --force-recreate --no-deps caddy` ni bajaring. Qaytarish kerak bo‘lsa, ishchi papka toza ekanini tekshirib, `git switch --detach <saqlangan-commit>` bilan oldingi kodni tanlang va konteynerni qayta yig‘ing. Keyin `git switch main` orqali asosiy tarmoqqa qaytish mumkin.

Vaqtincha to‘xtatish uchun `docker compose stop mcp`, qayta ishga tushirish uchun `docker compose up -d --wait mcp` ishlating. Ulanishni butunlay bekor qilish uchun mijozdagi MCP sozlamasini va tegishli Caddy saytini olib tashlang, Apple ilova parolini va veb-sessiyani bekor qiling. Boshqa xizmatlar foydalanadigan parollarni bekor qilishdan oldin ularning bog‘liqligini tekshiring.

## Dasturchilar uchun testlar

Python 3.12 yoki yangiroq versiya kerak. Docker obrazi Python 3.13 ishlatadi. Quyidagi buyruqlarni loyiha papkasida bajaring.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest -q
```

Testlar soxta ma’lumotlar bilan ishlaydi. Ular MCP avtorizatsiyasi, Duet va asosiy ulanishning ajratilishi, yozish ruxsatlari, IMAP o‘qish rejimi, kontaktlar, Drive yo‘llari, sana formati va xato matnlarida maxfiy ma’lumotlar chiqmasligini tekshiradi. Haqiqiy Apple hisobi bilan ishlashni alohida tekshiring.
