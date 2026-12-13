# O‘rnatish va mijozlarni ulash

[Asosiy sahifa](README.md) · [Vositalar](TOOLS.md) · [Nosozliklarni tuzatish](OPERATIONS.md)

[Hisob](#account) · [Drive va Reminders](#web) · [SSH](#ssh) · [Duet](#duet) · [Asosiy HTTPS](#https) · [Yozish](#writes)

<a id="account"></a>
## 1. Server va Apple hisobi

Serverda [Docker Engine va Compose](https://docs.docker.com/engine/install/), Git, Bash, OpenSSL va curl bo‘lsin. Ushbu misollar odatiy Linux Docker Engine va ma’mur huquqi uchun yozilgan. Rootless Docker yoki UID almashtiriladigan muhitda fayl egaligini moslang. Apple xizmatlariga chiquvchi HTTPS va IMAP TLS (TCP 443, 993) kerak. SSH varianti uchun kiruvchi 8765 va 8000 portlarini ochmang.

```bash
docker compose version
git clone https://github.com/Maggonory1/icloud-mcp.git /opt/icloud-mcp
cd /opt/icloud-mcp
bash scripts/setup-secrets.sh
```

[Tez boshlash](README.md)dagi o‘rnatishni bajargan bo‘lsangiz, uni takrorlamang. `.env.example` maydonlarni tushuntiradi. Skript `.env` faylini o‘zi yaratadi.

| Terminal so‘rovi | Nima kiritiladi |
|---|---|
| Apple Account email | Apple hisobiga kirish manzili |
| iCloud Mail login email | iCloud Mail manzili. Yuqoridagi bilan bir xil bo‘lsa Enter bosing |
| Apple app-specific password | [Apple Account](https://account.apple.com/) → Sign-In and Security → App-Specific Passwords → Generate orqali yaratilgan maxsus parol |

Rus tilidagi interfeysda **Вход и безопасность → Пароли приложений** bo‘limini oching. [Apple ilova paroli uchun ikki omilli himoyani talab qiladi](https://support.apple.com/en-us/102654). Maxfiy maydonda terilgan belgilar ko‘rinmaydi.

Skript `secrets/icloud_app_password` va `secrets/mcp_token` fayllarini yaratadi. Ularni konteyner ichidagi UID 10001 o‘qiydi. Asosiy MCP tokeni tasodifiy yaratiladi. Parolni ham, tokenni ham chatga yubormang.

```bash
docker compose up -d --build --wait mcp
docker compose ps
curl -fsS http://127.0.0.1:8765/health
```

Natija `{"status":"ok"}` bo‘lsa, MCP ishlayapti. Apple hisobini tekshirish uchun mijoz ulangach `mail_folders`, `calendar_list` va `contacts_addressbooks` ni alohida chaqiring. Xizmatlardan biri xato bersa, qolganlarini mustaqil sinang.

**Hisob egasi keyinroq kirsa.** Bo‘sh o‘rnatishda administrator `bash scripts/bootstrap.sh` bilan Apple ma’lumotlarisiz MCP’ni ishga tushira oladi. Keyin hisob egasi serverdagi shu papkada `bash scripts/connect-account.sh` ni bir marta bajaradi. U dastlabki sozlash va quyidagi veb-loginni birlashtiradi. Oldin sozlangan hisobni yangilash uchun [alohida ko‘rsatma](OPERATIONS.md)dan foydalaning.

<a id="web"></a>
## 2. Drive va Reminders uchun veb-sessiya

Faqat ishonchli serverda, interaktiv terminalda bajaring. Ushbu bosqich vaqtida MCP qisqa muddatga to‘xtaydi. Qavs ichidagi buyruqlar login muvaffaqiyatsiz bo‘lsa ham xizmatni yana ishga tushiradi.

```bash
cd /opt/icloud-mcp
(
  set -e
  docker compose stop mcp
  trap 'docker compose up -d mcp' EXIT
  docker compose run --rm --no-deps mcp python -m icloud_mcp login
)
```

1. Faqat `Apple Account password` so‘rovida asosiy Apple parolini kiriting. Uni `.env` yoki mijoz konfiguratsiyasiga yozmang.
2. Apple tasdiqlash so‘rasa, qurilmadagi so‘rovni tekshiring va tasdiqlash kodini terminalga kiriting.
3. `Login saved` chiqqach, `drive_list` va `reminders_lists` ni mijozdan tekshiring. Sessiya tugasa shu bo‘limni takrorlang.

Sessiya va cookie fayllari `session` nomli Docker volume’ida, konteyner ichida `/data` ostida saqlanadi. Bitta MCP nusxasini ishlating. Login yordamchisi apparat xavfsizlik kaliti yoki eski 2SA oqimini qo‘llamaydi. Bunday holatda Mail, Calendar va Contacts bilan cheklanish mumkin.

<a id="ssh"></a>
## 3. Kompyuterdan SSH orqali

`Codex yoki Claude Code → SSH stdio → icloud_mcp.bridge → http://127.0.0.1:8000/mcp`

Oxirgi manzil konteyner ichida. Linux hostda shu xizmat `127.0.0.1:8765` ga bog‘langan. Bridge serverdagi tokenni o‘qiydi. SSH kalitiga ega hisob Docker’ga kira olishi kerak. Docker boshqaruvi keng huquq beradi, faqat ishonchli hisobdan foydalaning.

Kompyuterda server kalitining izini ishonchli manbadan solishtiring. `user@server.example.com` va kerak bo‘lsa loyiha yo‘lini almashtiring.

```bash
ssh user@server.example.com
# Serverga kirgach
exit
ssh -T -o BatchMode=yes user@server.example.com docker compose --project-directory /opt/icloud-mcp ps
```

Oxirgi buyruq parol so‘ramasdan `mcp` xizmatini ko‘rsatishi kerak. [README’dagi ulash buyrug‘ini](README.md) kompyuterda bajaring. `codex mcp list` yoki `claude mcp list` bilan tekshiring. SSH bridge bilan birga shu nomdagi HTTPS konfiguratsiyasini qo‘shmang.

Windows’da OpenSSH faqat MCP orqali ishga tushmayotgan bo‘lsa, Codex konfiguratsiyasidagi mavjud `[mcp_servers.icloud]` bo‘limiga quyidagi qatorni qo‘shing. Yo‘llarni tizimingizga moslang.

```toml
env = { PROGRAMDATA = 'C:\ProgramData', PROGRAMFILES = 'C:\Program Files', COMSPEC = 'C:\Windows\System32\cmd.exe' }
```

<a id="duet"></a>
## 4. Claude Duet uchun alohida HTTPS ulanishi

Bu usulda asosiy MCP SSH orqali ishlashda davom etadi. Telefonga ajratilgan subdomenni hostdagi Caddy boshqaradi. Alohida token bilan faqat 12 ta o‘qish vositasi mavjud. Asosiy tokenni bu ulanishga bermang.

1. `duet.example.com` o‘rniga o‘z subdomeningizni tanlang. DNS A yozuvini serverga yo‘naltiring. AAAA yozuvi bo‘lsa, IPv6 ham to‘g‘ri ishlashi kerak. [Caddy HTTPS](https://caddyserver.com/docs/automatic-https) uchun 80 va 443 portlarini Caddy qabul qilsin.
2. `/opt/icloud-mcp/.env` fayliga `MCP_DUET_HOST=duet.example.com` qatorini haqiqiy domen bilan kiriting. `https://` va `/mcp` qismlarini yozmang. Asosiy `MCP_DOMAIN=localhost` bo‘lib qoladi.
3. Linux serverda administrator sifatida quyidagi buyruqlarni bajaring. `compose.override.yaml` avvaldan mavjud bo‘lsa, [Duet sozlamalarini](compose.duet.yaml) unga qo‘lda birlashtiring. `cp -n` mavjud faylni almashtirmaydi.

```bash
cd /opt/icloud-mcp
umask 077
if [ ! -s secrets/duet_mcp_token ]; then
  openssl rand -hex 32 > secrets/duet_mcp_token
fi
chown 10001:10001 secrets/duet_mcp_token
chmod 0400 secrets/duet_mcp_token
cp -n compose.duet.yaml compose.override.yaml
docker compose config -q
docker compose up -d --wait mcp
```

4. [examples/duet.caddy](examples/duet.caddy) dagi blokni hostdagi `/etc/caddy/Caddyfile` ga qo‘shing. Birinchi qatordagi domenni `MCP_DUET_HOST` bilan bir xil yozing. Boshqa saytlar konfiguratsiyasini saqlang. Caddy tizim xizmati sifatida o‘rnatilgan bo‘lsa, tekshirib qayta yuklang.

```bash
caddy validate --config /etc/caddy/Caddyfile && systemctl reload caddy
curl -sS -o /dev/null -w '%{http_code}\n' https://duet.example.com/mcp
```

Tokensiz so‘rovga `401` kelishi kerak. Tashqi manzil `/mcp` bo‘ladi. Caddy faqat shu yo‘lni ichki `/duet/mcp` ga uzatadi, boshqa yo‘llar uchun `404` qaytaradi. Bu variantda Compose’dagi `public` profilini yoqmang.

5. Claude’da custom connector qo‘shish oynasini oching. Nomni `iCloud Read Only`, URL’ni `https://duet.example.com/mcp` deb o‘z domeningizga moslab kiriting. Agar **API key → Authorization Bearer** tanlovi bo‘lsa, faqat `secrets/duet_mcp_token` qiymatini himoyalangan maydonga kiriting. Ixtiyoriy sarlavha maydoni bo‘lsa, nomi `Authorization`, qiymati `Bearer <token>`. Tokenni ishonchli parol menejeri orqali ko‘chiring.
6. Yangi suhbatda ulanishni tanlang va “iCloud’dagi oxirgi beshta xat mavzusini ko‘rsat” deb yozing. `drive_list` va `reminders_lists` uchun 2-bosqich kerak.

Agar mijoz faqat OAuth taklif qilsa, ushbu server unga bevosita ulanmaydi. Tokenni URL’ga qo‘shmang. SSH usuli yoki Bearer sarlavhasini qo‘llaydigan mijozdan foydalaning.

<a id="https"></a>
## 5. Asosiy HTTPS manzil, ixtiyoriy

Bu variantni faqat asosiy MCP’ni HTTPS orqali ochish kerak bo‘lsa tanlang. Docker’dagi Caddy uchun serverning 80 va 443 portlari bo‘sh bo‘lishi kerak. DNS’ni sozlang va `.env` da `MCP_DOMAIN=icloud-mcp.example.com` qiymatini haqiqiy domeningizga o‘zgartiring.

```bash
cd /opt/icloud-mcp
docker compose --profile public up -d --build --wait
curl -fsS https://icloud-mcp.example.com/health
```

Mijoz kompyuterida `ICLOUD_MCP_TOKEN` o‘zgaruvchisiga `secrets/mcp_token` qiymatini xavfsiz kiriting. Bash’da joriy terminal uchun quyidagi usul qiymatni buyruqlar tarixiga yozmaydi.

```bash
read -rsp 'MCP token: ' ICLOUD_MCP_TOKEN
echo
export ICLOUD_MCP_TOKEN
```

- [Codex MCP hujjati](https://developers.openai.com/codex/mcp/) bo‘yicha [TOML namunasini](examples/codex-config.toml) `~/.codex/config.toml` ga birlashtiring.
- [Claude Code MCP hujjati](https://code.claude.com/docs/en/mcp) bo‘yicha [JSON namunasini](examples/claude-mcp.json) ishonchli loyiha ichidagi `.mcp.json` ga birlashtiring. `${ICLOUD_MCP_TOKEN}` o‘zgaruvchi sifatida qolsin.

Namunalardagi domenni o‘zgartiring va mijozni o‘sha terminaldan ishga tushiring. Tokenni konfiguratsiyaga ochiq matnda yozmang. Duet HTTPS manziliga shu namunalardan foydalansangiz, alohida Duet tokeni va domenini tanlang.

<a id="writes"></a>
## 6. Yozish amallarini yoqish yoki o‘chirish

`.env` ichida `ICLOUD_ENABLE_WRITES=true` qo‘ying. O‘chirish uchun `false` qiymatini qaytaring.

```bash
docker compose up -d --force-recreate --no-deps --wait mcp
```

Mijozni qayta ulang. Asosiy ulanishda 23 ta, Duet’da 12 ta vosita ko‘rinishi kerak. Yozish ruxsati Calendar, Contacts, Drive va Reminders uchun birgalikda beriladi. Muhim ma’lumotni o‘zgartirishdan oldin maqsadni tasdiqlang. Dastlab alohida sinov ro‘yxati yoki papkasidan foydalaning.
