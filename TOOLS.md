# 23 ta MCP vositasi

[Asosiy sahifa](README.md) · [Ulanish va ruxsatlar](DEPLOYMENT.md) · [Muammolar](OPERATIONS.md)

Quyidagi jadvallarda `=` dan keyingi qiymat standart qiymat, `?` ixtiyoriy parametrni bildiradi. `limit` 1 dan 100 gacha, `offset` noldan boshlanadi. Keyingi sahifaga o‘tish uchun javobdagi `next_offset` ni `offset` sifatida yuboring. `null` oxirgi sahifani bildiradi.

Avval o‘qish vositalari bilan aynan kerakli obyektni toping. ID’larni javobdan oling. Boshqa hisob, papka yoki ro‘yxatdagi ID’ni ishlatmang. Jadvallardagi **yozish** amallari faqat asosiy ulanishda `ICLOUD_ENABLE_WRITES=true` bo‘lganda mavjud. O‘chirishdan oldin obyekt nomi va joyini tekshiring.

## Mail

| Vosita | Parametrlar | Natija |
|---|---|---|
| `mail_folders` | Yo‘q | IMAP LIST formatidagi papkalar |
| `mail_search` | `mailbox="INBOX"`, `subject=""`, `sender=""`, `unseen=false`, `limit=20`, `offset=0` | Xat sarlavhalari va UID’lar, eng katta UID birinchi |
| `mail_read` | `uid`, `mailbox="INBOX"` | Xat matni, turi va ilovalar nomi |

Oxirgi beshta o‘qilmagan xatni topish uchun `mail_search` parametrlarini shunday bering.

```json
{"mailbox":"INBOX","unseen":true,"limit":5}
```

Natijadagi `messages` ichidan kerakli xatning `uid` qiymatini olib, o‘sha papkada `mail_read` ni chaqiring. Masalan, UID `123` bo‘lsa, `{"uid":"123","mailbox":"INBOX"}` yuboring.

- `sender` va `subject` qidiruvi ASCII bilan cheklangan. Boshqa belgilar uchun sarlavhalarni sahifalab oling va mijozda saralang.
- IMAP papkasi faqat o‘qish uchun ochiladi. `BODY.PEEK` xatni o‘qilgan deb belgilamaydi.
- Xat to‘liq hajmi 2 000 000 baytgacha. Javobda matnning dastlabki 100 000 belgisi bor. `body_truncated=true` davomi borligini bildiradi. HTML matn sifatida qaytadi. Ilovalar tarkibi yuklab berilmaydi.

## Calendar

| Vosita | Parametrlar | Amal |
|---|---|---|
| `calendar_list` | Yo‘q | Kalendar nomi va `calendar_id` |
| `calendar_events` | `calendar_id`, `start`, `end`, `limit=50`, `offset=0` | Oraliqdagi tadbirlar iCalendar formatida |
| `calendar_create` | `calendar_id`, `title`, `start`, `end`, `description=""` | **Yozish** · yangi tadbir |
| `calendar_update` | `calendar_id`, `uid`, `title?`, `start?`, `end?`, `description?` | **Yozish** · ko‘rsatilgan maydonlarni o‘zgartirish |
| `calendar_delete` | `calendar_id`, `uid` | **Yozish** · tadbirni o‘chirish |

`calendar_list` dan kalendarni tanlang. Toshkentdagi bir kunni olish uchun `calendar_events` ga quyidagicha so‘rov yuboring.

```json
{
  "calendar_id":"<calendar_list natijasidagi calendar_id>",
  "start":"2027-01-15T00:00:00+05:00",
  "end":"2027-01-16T00:00:00+05:00"
}
```

Vaqt ISO 8601 formatida, UTC uchun `Z` yoki mintaqa siljishi bilan beriladi. Yakun boshlanishdan keyin bo‘lishi kerak. Qidiruv oralig‘i 366 kungacha. Tahrir va o‘chirish uchun `ical` ichidagi `UID` ni oling. **Takrorlanuvchi tadbirni o‘zgartirish yoki o‘chirish butun seriyaga ta’sir qiladi.**

## Contacts

| Vosita | Parametrlar | Amal |
|---|---|---|
| `contacts_addressbooks` | Yo‘q | Manzil kitoblari va `addressbook_id` |
| `contacts_list` | `addressbook_id`, `query=""`, `limit=50`, `offset=0` | vCard matnidan katta-kichik harflarni farqlamasdan qidirish |
| `contacts_get` | `addressbook_id`, `contact_id` | Bitta vCard va uning joriy `etag` qiymati |
| `contacts_put` | `addressbook_id`, `vcard`, `contact_id=""`, `etag=""` | **Yozish** · yaratish yoki butun vCard’ni yangilash |
| `contacts_delete` | `addressbook_id`, `contact_id`, `etag` | **Yozish** · bitta kontaktni o‘chirish |

Yangi kontaktga misol. `contact_id` va `etag` yuborilmaydi.

```json
{
  "addressbook_id":"<contacts_addressbooks natijasidagi addressbook_id>",
  "vcard":"BEGIN:VCARD\r\nVERSION:3.0\r\nFN:Sinov Kontakt\r\nEMAIL:test@example.com\r\nEND:VCARD\r\n"
}
```

Tahrirdan oldin `contacts_get` ni chaqiring. UID va boshqa maydonlarni saqlang, o‘zgartirilgan to‘liq kartani `contact_id` va ayni `etag` bilan yuboring. `412` qaytsa, kartani qaytadan o‘qing. `FN` majburiy. Yozuv 100 000 baytgacha. CardDAV javobi 5 MB bilan cheklangan. Filtrlash va sahifalash server javobini olgandan keyin bajariladi.

## Drive

| Vosita | Parametrlar | Amal |
|---|---|---|
| `drive_list` | `path="/"`, `limit=50`, `offset=0` | Nomlar alifbo tartibida |
| `drive_read` | `path` | `name`, `size` va `content_base64` |
| `drive_upload` | `path`, `content_base64` | **Yozish** · yangi fayl yuklash |
| `drive_mkdir` | `path` | **Yozish** · yangi papka |
| `drive_delete` | `path` | **Yozish** · fayl yoki papkani ichidagilari bilan o‘chirish |

Misol uchun `drive_mkdir` ga `{"path":"/MCP-Test"}` yuboring. Keyin `drive_upload` bilan “Salom” matnini saqlang.

```json
{"path":"/MCP-Test/salom.txt","content_base64":"U2Fsb20="}
```

`drive_read` ga `{"path":"/MCP-Test/salom.txt"}` berib tekshiring. Fayl hajmi Base64’ga o‘girishdan oldin 1 000 000 baytgacha. Mavjud nomni almashtirish qo‘llanmaydi. Ota papka avvaldan mavjud bo‘lishi kerak. Yo‘llarda `/` ishlating. `..` va teskari qiya chiziq qabul qilinmaydi.

## Reminders

| Vosita | Parametrlar | Amal |
|---|---|---|
| `reminders_lists` | Yo‘q | Shaxsiy va mavjud umumiy ro‘yxatlarning ID’lari |
| `reminders_list` | `list_id`, `completed=false`, `limit=50`, `offset=0` | Ochiq vazifalar. `true` bajarilganlarini ham qo‘shadi |
| `reminders_create` | `list_id`, `title`, `notes=""`, `due?` | **Yozish** · vazifa yaratish |
| `reminders_update` | `list_id`, `reminder_id`, `title?`, `notes?`, `completed?`, `due?`, `clear_due=false` | **Yozish** · vazifani o‘zgartirish |
| `reminders_delete` | `list_id`, `reminder_id` | **Yozish** · vazifani o‘chirish |

`reminders_lists` natijasidan `id` ni `list_id` sifatida ishlating. `reminders_create` uchun misol quyida.

```json
{"list_id":"<ro‘yxat id>","title":"Filtrni tekshirish","due":"2027-01-15T09:00:00+05:00"}
```

`reminders_list` qaytargan vazifaning `id` qiymatini `reminder_id` ga qo‘ying. Bajarilgan deb belgilash uchun `reminders_update` ga ikkala ID va `completed=true` yuboring. Muddatni olib tashlash uchun `clear_due=true` ishlating va `due` bermang. Umumiy ro‘yxatlarda bir xil ID bir necha marta uchrasa, server noaniq so‘rovni rad etadi.
