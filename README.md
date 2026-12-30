# SmartStudy — Week 2 (Sprint 1: Core Prototype)

SmartStudy is a study and collaboration web app for university students (Django 5.2 + PostgreSQL).
Team: Ceyda Mavili (230201057), Zeynep Meliha Tükek (230201067), Ceren Yemen (230201074).
Repository: https://github.com/zeyneptukek/SmartStudy

## Quick start (Windows, PostgreSQL)

1. Install Python 3.12/3.13 and PostgreSQL (pgAdmin).
2. Copy `.env.example` to `.env` and write your PostgreSQL password in `DB_PASSWORD`.
   Database credentials are read from `.env` (or environment variables); they are never written in the code.
3. Double-click **`HAFTA2_CALISTIR.bat`**. It creates the virtual environment, installs the packages, and then:
   1. drops and creates the test database **`smartstudy_week2`** (the site database `smartstudy_django` is not touched),
   2. runs `python manage.py migrate` (Django's own tables: sessions, migrations, admin log),
   3. runs `database/01_schema_updated.sql` (our 23 tables, keys, UNIQUE and CHECK constraints, triggers, views),
   4. runs `database/02_seed.sql` (realistic test data in all tables) and prints the row counts,
   5. opens the site at http://127.0.0.1:8000.
4. Log in with **`zeynep.tukek` / `SmartStudy2026!`** (every seeded account has this password; admin: `smartstudy.admin`).
5. `HAFTA2_DEVAM.bat` opens the site again **without** rebuilding the data.

## Manual setup (any OS)

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt          # Windows: .venv\Scripts\pip
cp .env.example .env                                # then edit DB_PASSWORD; set DB_NAME=smartstudy_week2
psql -U postgres -c "CREATE DATABASE smartstudy_week2"
python manage.py migrate
psql -U postgres -d smartstudy_week2 -v ON_ERROR_STOP=1 -f database/01_schema_updated.sql
psql -U postgres -d smartstudy_week2 -v ON_ERROR_STOP=1 -f database/02_seed.sql
python manage.py runserver
```

Fresh rebuild test (no Django tables needed): on a new empty database run only the two SQL files.
Both files can be run again at any time (schema drops and recreates our tables; seed empties them first).

## Week 2 checklist

| Requirement | Where |
|---|---|
| Schema builds with 0 errors and 0 warnings | `database/01_schema_updated.sql` |
| Realistic, repeatable seed in foreign-key order (lookup → core → junction) | `database/02_seed.sql` |
| Credentials outside the code | `.env` / `.env.example`, read in `smartstudy/settings.py` |
| Driver / ORM | psycopg 3 + Django ORM |
| Parameterized queries only | Django ORM builds every query with parameters; no SQL text is joined with user input |
| Database errors shown as readable messages | `study/db_errors.py` (`friendly()` + `DatabaseErrorMiddleware`), used in `save_form()` in `study/views.py` |
| CRUD for core tables + M:N | Study groups, sessions, tasks, exams/goals; M:N membership (join/leave/role) and enrollment (profile courses) |
| Tests | `python manage.py test study` (43 tests) |

---

# SmartStudy Django — Baştan sona kurulum rehberi

Bu rehber Windows 10/11, PowerShell, VS Code, Python 3.12 veya 3.13 ve PostgreSQL/pgAdmin içindir. PHP gerekmez. Yeni bir veritabanı kullanacağız: **smartstudy_django**. Eski PHP projesinin SQL dosyalarını çalıştırmayın. Bu paket bir yerel eğitim prototipidir. Migration, demo veri, SQL dosyaları ve 18 otomatik test hazırlama ortamında PostgreSQL 16 ve SQLite üzerinde çalıştırıldı; kendi bilgisayarınızda da aşağıdaki adımlarla doğrulayın.

## Sürüm 2'de neler yeni?

| Özellik | Nerede |
|---|---|
| Yeni tasarım: lacivert menü, fosforlu kalem başlıklar, kendi sunucunuzdan yüklenen yazı tipleri (internetsiz de çalışır) | Tüm sayfalar |
| Açık / koyu tema (tarayıcıda hatırlanır) | Sol menü altı → Tema |
| Türkçe / İngilizce arayüz (profilde saklanır; bildirimler alıcının dilinde oluşur) | Sol menü altı → TR / EN |
| Mobil uyum: hamburger menü, kaydırılabilir sekmeler, takvim ve görev panosu | Telefonda veya F12 → mobil görünüm |
| Canlı bildirimler: menüde okunmamış sayısı, 20 sn'de bir kontrol, açılır bildirim, sayfayı yenilemeden okundu/sil | Her sayfa, Notifications |
| Liderlik tablosu (7 gün / 30 gün / tüm zamanlar, herkes / gruplarım; DENSE_RANK window function) | Leaderboard; profilde gizlenebilir |
| Eksik CRUD'lar: grup düzenle/sil, gruptan ayrıl, liderliği devret, üye çıkar, oturum/görev düzenle-sil, anket sil (her üye anket açabilir), kaynak sil, soru/cevap düzenle-sil, sınav/hedef düzenle, çalışma kaydı sil, gönderilen isteği iptal, partneri kaldır, bildirim sil | İlgili sayfalar |

**Eski sürümü zaten kurduysanız:** modeller değiştiği için en kolayı veritabanını sıfırlamaktır. pgAdmin'de `smartstudy_django` → sağ tık → Delete (veya `DROP DATABASE smartstudy_django;`), sonra 3. adımdan devam edin. Kendi ürettiğiniz eski `study/migrations/0001_initial.py` dosyasını silin; pakettekini kullanın.

## En hızlı yol: CALISTIR.bat (Windows)

Python 3.13'ü python.org'dan kurun (ilk ekranda **Add python.exe to PATH** kutusunu işaretleyin). Zip'i çıkarın ve klasördeki `CALISTIR.bat` dosyasına çift tıklayın. İlk seferde sanal ortam, paketler, tablolar ve demo veriler kurulur; site tarayıcıda açılır. Sonraki seferlerde aynı dosya doğrudan siteyi açar. Bu yol SQLite kullanır; PostgreSQL kurulumu için aşağıdaki adımlara devam edin.

## Birden fazla bilgisayarda ortak kullanım: AGDA_PAYLAS.bat

Her bilgisayar CALISTIR.bat ile kendi ayrı veritabanını kullanır; bu yüzden birinin kurduğu grubu diğeri göremez. Ortak kullanım için bir bilgisayar sunucu olur: o bilgisayarda **AGDA_PAYLAS.bat**'a çift tıklayın (Windows Güvenlik Duvarı sorarsa "Erişime izin ver"). Pencerede `http://192.168.x.x:8000` gibi bir adres yazar; aynı Wi-Fi'deki diğer bilgisayarlar bu adresi tarayıcıya yazar ve kendi hesaplarıyla giriş yapar. Herkes aynı veriyi görür. Okul ağı cihazların birbirini görmesini engelliyorsa telefondan internet paylaşımı açıp hepsini ona bağlayın. Bu mod yerel ağ içindir; internete açık değildir.

## Kurmadan denemek: GitHub Codespaces

Bilgisayara hiçbir şey kurmadan, tarayıcıda çalıştırmak için: projeyi bir GitHub reposuna yükleyin (`manage.py` reponun en üst klasöründe olmalı ve gizli `.devcontainer` klasörü de yüklenmeli) → repo sayfasında **Code → Codespaces → Create codespace on main**. İlk açılış birkaç dakika sürer; paketler, tablolar ve demo veriler otomatik kurulur, site 8000 portunda açılır (açılmazsa alttaki **Ports** sekmesinde 8000 satırındaki küre simgesine tıklayın). `alex_demo` / `DemoStudy2026!` ile giriş yapın. Bu mod PostgreSQL yerine SQLite kullanır; PostgreSQL'e özel SQL dosyaları için yerel kurulum gerekir. İş bitince codespace'i durdurun (ücretsiz aylık kota tüketilmesin).

## 1. ZIP'i açma

`SmartStudy_Django.zip` dosyasına sağ tıklayın → Tümünü ayıkla. VS Code → File → Open Folder ile `SmartStudy_Django` klasörünü açın. Terminal → New Terminal. `manage.py`, `requirements.txt`, `smartstudy`, `study`, `database`, `docs` görünmelidir. Terminalde:

```powershell
Get-Location
Get-ChildItem
```

`manage.py` görünmüyorsa doğru klasöre `cd` ile geçin. İç içe klasör oluşmuş olabilir. Python'u kontrol edin:

```powershell
py -3.12 --version
```

Python 3.12 yerine 3.13 varsa `py -3.13` kullanın. `py` yoksa `python --version` ile kontrol edin. Python yüklü değilse resmi Python sitesinden 3.12 veya 3.13 yükleyin (Windows installer, PATH seçeneği). PostgreSQL ve pgAdmin yüklü değilse resmi PostgreSQL Windows yükleyicisini kullanın; kurulumda belirlediğiniz postgres parolasını güvenli yerde saklayın.

## 2. Python sanal ortamı ve Django kurulumu

Proje klasöründeki PowerShell terminalinde sırayla:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m django --version
```

Bu yöntem sanal ortamı ayrıca etkinleştirmeyi gerektirmez. Python 3.13 kullanıyorsanız ilk komutta 3.12'yi 3.13 yapın. Pip için internet bağlantısı gerekir. Beklenen Django sürümü 5.2.x. `psycopg[binary]` PostgreSQL bağlantı sürücüsüdür.

## 3. PostgreSQL veritabanını oluşturun

1. pgAdmin'i açın. Servers → PostgreSQL sunucusuna bağlanın. Parola sorarsa PostgreSQL kurulumunda belirlediğiniz parolayı girin.
2. Databases → sağ tık → Create → Database. Database alanına `smartstudy_django` yazın, Save.
3. Alternatif olarak default `postgres` database üzerinde Query Tool açıp `database/01_create_database.sql` dosyasındaki kodu çalıştırabilirsiniz; **iki yöntemin yalnızca birini** kullanın.

```sql
CREATE DATABASE smartstudy_django;
```

4. Databases → Refresh. `smartstudy_django` görünmeli. Şimdilik tablolar yok.

## 4. Django'yu PostgreSQL'e bağlayın

VS Code PowerShell terminalinde (parola yazdığınızda ekranda görünmemesi için aşağıdaki yöntem):

```powershell
$env:DB_NAME = 'smartstudy_django'
$env:DB_USER = 'postgres'
$env:DB_HOST = '127.0.0.1'
$env:DB_PORT = '5432'
$secure = Read-Host 'PostgreSQL password' -AsSecureString
$env:DB_PASSWORD = [System.Net.NetworkCredential]::new('', $secure).Password
Remove-Variable secure
Remove-Item Env:USE_SQLITE -ErrorAction SilentlyContinue
```

Bunlar yalnızca açık terminal için geçerlidir. Yeni terminal açtığınızda yeniden ayarlayın. Farklı port veya kullanıcı kullanıyorsanız değiştirin. Parolayı Python dosyasına, GitHub'a veya rapora yazmayın. `smartstudy/settings.py` bu değişkenleri okur. `postgres` kullanıcısı yerel eğitim amaçlıdır; canlı hosting için ayrı, sınırlı yetkili bir DB kullanıcısı gerekir.

## 5. Tabloları oluşturun (Django migrations)

Başlangıç migration dosyası (`study/migrations/0001_initial.py`) pakette hazır gelir. Tabloları oluşturmak için:

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py showmigrations
```

Beklenen: `migrate` işlemleri OK yazar, `showmigrations` `[X]` gösterir. Model değişince bir kişi `makemigrations study` ile yeni migration üretir ve ekibe gönderir; diğerleri yalnızca `migrate` çalıştırır.

pgAdmin → smartstudy_django → Schemas → public → Tables → Refresh. 22 `study_` tablosu ve Django'nun `auth_user`, `auth_group`, `django_session` gibi ek tabloları oluşur. Projenin tabloları `auth_user` + 22 `study_` tablosu = **23 tablodur**; geri kalanlar Django'nun hazır tablolarıdır (pgAdmin'de toplam 32 görünür). Query Tool'da:

```sql
SELECT table_name FROM information_schema.tables
WHERE table_schema='public' AND table_type='BASE TABLE'
ORDER BY table_name;
SELECT COUNT(*) FROM information_schema.tables
WHERE table_schema='public' AND left(table_name,6)='study_'
AND table_type='BASE TABLE';
```

İkinci sonuç 22 olmalıdır.

## 6. PostgreSQL'e özel View, Function ve Trigger

pgAdmin'de **smartstudy_django** üzerinde sağ tık → Query Tool. VS Code'da `database/02_postgresql_features.sql` açın. Tüm içeriği Query Tool'a yapıştırın → Execute (F5). Bu dosya üç view (ders toplamları, oylama sonuçları, haftalık liderlik tablosu), bir ilerleme fonksiyonu ve üç doğrulama trigger'ı (oy, çalışma kaydı, sohbet: grup sohbetine yalnızca üyeler, partner sohbetine yalnızca iki partner yazabilir) kurar. Django modelleri temel tablo yapısını zaten oluşturdu; PHP şemasını veya ayrı CREATE TABLE kodunu çalıştırmayın. Bu SQL, database dersi için Django migration dışında eklenmiştir; yeni DB kuran her ekip üyesi aynı dosyayı bir kez çalıştırmalıdır. Yeniden çalıştırılabilir.

## 7. Örnek veri yükleyin

Terminalde (aynı ortam değişkenleri geçerli olmalı):

```powershell
.\.venv\Scripts\python.exe manage.py seed_demo
```

Bu komut 4 örnek kullanıcı, 4 ders, 1 grup, oylama, görev, kaynak, sohbet, sınav, hedef ve çalışma kaydı oluşturur. Hesaplar hayalidir, gerçek öğrencilerin verisi değildir. Komut mevcut kayıtları çoğunlukla korur ve yeni oluşturulan hesaplara parola atar. Demo tarihleri ilk çalıştırma tarihine göre belirlenir. Sonradan tekrar çalıştırmak eski tarihleri güncellemez.

| Kullanıcı adı | Rol |
|---|---|
| alex_demo | Student / Group leader |
| mina_demo | Student / Group member |
| robin_demo | Student / Outside group |
| demo_admin | Administrator |

Yeni demo hesaplarının parolası: `DemoStudy2026!`. Yalnızca yerel testte kullanın. Herkese açık sunucuda demo hesaplarını yayınlamayın. Kendi admin hesabınızı oluşturmak isterseniz:

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
```

İstenen username, email ve şifreyi yazın; parola ekranda görünmez.

## 8. Web sitesini açın

```powershell
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Edge/Chrome'da `http://127.0.0.1:8000/` açın. Login sayfası çıkmalıdır. `alex_demo` ile giriş yapın. Admin sayfası `http://127.0.0.1:8000/admin/`. Sunucuyu durdurmak için terminalde Ctrl+C. Başka terminal açmanız gerekirse DB değişkenlerini yeniden ayarlayın.

## 9. Özellikleri adım adım test edin

Alex'i normal pencerede, Mina'yı gizli pencerede açın. Robin ve admin için ayrı tarayıcı profili kullanabilir veya çıkış yapıp giriş yapabilirsiniz. Aşağıdaki başlangıç beklentileri yeni demo verilerine göredir; veri ekledikçe değişir.

| No | Özellik | Yapılacak işlem | Beklenen sonuç |
|---|---|---|---|
| 1 | Registration & Login | Logout → Create an account → yeni kullanıcı adı ve e-posta, güçlü parola | Yeni kullanıcı giriş yapar, Profile sayfasına gider |
| 2 | Student Profile | Alex → Profile & availability → dersleri seç, discovery açık, Save | Profil ve dersler kaydedilir |
| 3 | Smart Matching | Alex → Find partners | Mina başlangıçta %100, Robin daha düşük; ortak dersi olmayanlar listelenmez |
| 4 | Availability | Profile → gün ve saat seç → Add time slot; aynı slotu yeniden ekle | Tek kayıt tutulur; Remove ile silinir |
| 5 | Study Requests | Alex → Find partners → Mina → Send request. Mina → Study requests → Accept | Alex'in isteği Accepted; bildirim oluşur |
| 6 | Study Groups | Alex → Study groups → Create a group → kurs, ad, kapasite gir | Grup ve çalışma odası oluşur; Alex leader |
| 7 | Group invitations | Alex yeni grupta Members → Invite accepted study partner → Mina. Mina → Notifications → davet bildirimine tıkla → Join | Mina gruplar sayfasında gruba yönlendirilir, Join ile üye olur |
| 8 | Study Rooms | Alex → Study groups → Database Revision → Open study room | Üyeler, konu, sohbet, görevler, oturumlar ve kaynaklar görünür |
| 9 | Group Voting | Mina → Database Revision → Polls → demo seçeneğine oy ver | Oy sayısı artar; ikinci oy gönderilemez |
| 10 | Study Calendar | Alex → Calendar & goals → ay değiştir; Add exam ile yeni sınav ekle | Sınav, görev ve grup toplantısı takvimde/agenda listesinde görünür |
| 11 | Study Goals | Alex → Calendar & goals → Add goal → kurs, hedef dakika ve tarih | Yeni hedef oluşur |
| 12 | Progress Tracking | Alex → Focus timer → Database Design + demo hedefi seç → 30 dakika manuel kaydet | Demo hedef %50'den %100'e çıkar |
| 13 | Pomodoro Timer | Focus timer → Study minutes 1 → Start. 1 dakika dolunca course seç → Save study log. Take a break | Sayaç çalışır, tamamlanan süre formda belirir; mola çalışma süresine eklenmez |
| 14 | Resource Sharing | Study room → Resources → Share a PDF or link → başlık ve geçerli PDF (≤5MB) veya https link | Grup üyesi kaynağı görebilir; PDF üye olmayan kişiye sunulmaz |
| 15 | Group chat (soru-cevap yerine) | Mina → Database Revision → Chat → soru yaz. Alex aynı sekmeden cevaplar | Mesajlar 4 sn içinde iki tarafta da görünür |
| 16 | Group Task Board | Alex → Tasks → Assign task → Mina. Mina durumunu In progress ve Done yapar | Görev ilgili sütuna taşınır |
| 17 | Attendance Tracking | Alex → Sessions → demo geçmiş oturumu → Record attendance | Üyelerin present/absent kayıtları kaydedilir; gelecek oturuma katılım yazılamaz |
| 18 | Exam Countdown | Alex → Calendar & goals → Add exam → yarının tarihini gir | 1 day left görünür |
| 19 | Notifications | Mina → Notifications; Alex yeni poll/task/session oluşturur; Mina sayfayı yeniler | Site içi bildirim ve 2 gün içindeki oturum hatırlatmaları görünür; Mark all as read çalışır |
| 20 | Study Statistics | Alex → Statistics & badges | Son 7 ve 30 gün toplamı, ders bazlı süreler ve grafikler görünür |
| 21 | Achievement Badges | Alex'in ilk logu zaten mevcut; yeni kullanıcı ilk logunu kaydeder | First Step rozeti bir kez verilir; diğer 5 rozet koşula göre kazanılır |
| 22 | Focus Mode | Focus timer → Focus mode → Exit focus mode | Menü gizlenir ve geri gelir |
| 23 | Feedback System | Mina geçmiş oturuma present işaretliyken → Leave feedback → rating 1–5 ve yorum | Değerlendirme kaydedilir; ortalama güncellenir |
| 24 | Admin | demo_admin ile /admin/ → Courses → Add | Yetkili admin verileri yönetir; öğrenci admin'e giremez |
| 25 | Access Control | Robin grup üyesi değilken mevcut grup oda URL'sine git | Gruplar sayfasına yönlendirilir ("katıl"); üye olmayan içerik/PDF/sohbet göremez |
| 26 | Mobile | F12 → device toolbar → iPhone gibi bir ekran seçin | Üstte menü düğmesi çıkar; menü yandan açılır; sayfa yatay taşmaz |
| 27 | Live notifications | Mina → Polls → Create a poll. Alex herhangi bir sayfada bekler | En geç 20 sn içinde Alex'in menüsündeki sayı artar ve sağ altta açılır bildirim çıkar |
| 28 | Leaderboard | Leaderboard → 7 days / All time, Everyone / My groups | Dakikaya göre sıralama; Profile'da "show me on the leaderboard" kapatılırsa kullanıcı listeden çıkar |
| 29 | Language | Sol alttaki TR düğmesi | Arayüz Türkçe olur; çıkış yapıp girince de Türkçe kalır; EN ile geri döner |
| 30 | Dark mode | Sol alttaki Theme düğmesi | Koyu tema; sayfa yenilense de korunur |
| 31 | Group CRUD | Alex → Members → Group settings → kapasiteyi değiştir; Mina → Leave group; Alex → Make leader / Remove / Delete group | Kapasite üye sayısından düşük olamaz; lider ayrılmadan önce liderliği devretmelidir; silme onay ister |
| 32 | Edit & delete | Sessions/Tasks'ta Edit ve Delete; Calendar'da sınav/hedef Edit; Statistics'te log Delete; Requests'te Cancel | Kayıtlar güncellenir/silinir; başkasının kaydını yalnızca lider silebilir |

## 10. Otomatik testler

Sunucuyu Ctrl+C ile durdurun veya aynı DB ortam değişkenlerini ayarladığınız ikinci terminalde:

```powershell
.\.venv\Scripts\python.exe manage.py test study
```

Django ayrı bir test veritabanı oluşturur (postgres kullanıcısının oluşturma yetkisi olmalı). Bu testler gerçek demo verilerini değiştirmez. Başarılı çalıştırmada `OK` beklenir. 18 test hazırlama ortamında hem PostgreSQL 16 hem SQLite üzerinde OK verdi. Testler sayfa render, matching, block, duplicate vote, yetki, goal, rozet, istek durumu ve sürüm 2'nin özelliklerini (bildirim akışı, liderlik tablosu, dil, tüm yeni CRUD işlemleri ve yetkileri) kapsar. PostgreSQL'e özel SQL dosyasını test DB'sine otomatik kurmaz; onun için sonraki SQL sorgularını ve manuel kontrolleri kullanın.

## 11. Database hocasına göstereceğiniz sorgular

pgAdmin'de smartstudy_django → Query Tool → `database/03_queries.sql` dosyasını açın. Her sorguyu tek tek seçip F5'e basın. Sonucu aşağıdaki başlıkla SS alın: 1. Tables; 2. Students and Courses; 3. Common Courses; 4. Availability; 5. Voting Results; 6. Study Totals and Ranking; 7. Goal Progress; 8. Group Counts; 9. Constraints and Indexes; 10. Attendance and Feedback; 11. Weekly Leaderboard; 12. Unread Notifications; 13. Partners; 14. Partner Space Activity; 15. Group Chat Activity; 16. Minutes by Study Type; 17. Focus Together Sessions. İlk demoda Alex'in hedefi %50, Mina ile iki ortak dersi ve üç ortak slotu vardır. Testlerden sonra bu değerler değişebilir.

Tablo oluşturma SQL'i hocanız tarafından istenirse, migration çalıştıktan sonra:

```powershell
.\.venv\Scripts\python.exe manage.py sqlmigrate study 0001 | Out-File -Encoding utf8 database/generated_schema.sql
```

Bu dosya inceleme/rapor içindir; oluşturulmuş veritabanında tekrar çalıştırmayın. Django'nun auth tabloları ayrı migration'lardan gelir. `docs/DATABASE.md` içinde ilişkiler ve normalizasyon açıklamaları bulunur.

## 12. Hata çözümleri

| Hata | Çözüm |
|---|---|
| py/python not recognized | Python'u yükleyin, VS Code'u yeniden açın; `python --version` kontrol edin |
| manage.py not found | `Get-ChildItem` ile doğru klasörde olduğunuzu kontrol edin |
| No module named django / psycopg | Sanal ortam Python'u ile `-m pip install -r requirements.txt` çalıştırın |
| password authentication failed | PowerShell DB_PASSWORD değerini pgAdmin'deki doğru PostgreSQL parolasıyla tekrar ayarlayın |
| connection refused | Windows Services → PostgreSQL hizmetini başlatın; portu kontrol edin |
| database does not exist | pgAdmin'de smartstudy_django oluşturun; DB_NAME'i kontrol edin |
| relation study_* does not exist | `makemigrations study` ve `migrate` çalıştırın; doğru DB'ye bağlı olun |
| Port 8000 already in use | `manage.py runserver 127.0.0.1:8001` ve tarayıcıda 8001 kullanın |
| No matches | İki öğrenciye ortak ders, uygun müsaitlik, discovery açık; blok olmadığını kontrol edin |
| Cannot vote | Grup üyeliği, poll deadline, daha önce oy verilip verilmediği kontrol edilmeli |
| CSRF verification failed | Sayfayı localhost üzerinde yenileyin, tekrar giriş yapın; iki hesap için ayrı browser profili kullanın |
| test DB creation denied | Yerel postgres kullanıcı yetkisiyle test çalıştırın veya sadece geçici SQLite testi kullanın |

Sadece uygulama mantığını PostgreSQL olmadan geçici olarak kontrol etmek için ` $env:USE_SQLITE='1' ` ayarlayıp migrate ve seed_demo komutlarını çalıştırabilirsiniz. Bu veriler `db.sqlite3` içinde ayrı tutulur. PostgreSQL SQL dosyalarını SQLite ile çalıştırmayın. PostgreSQL'e geri dönmek için `Remove-Item Env:USE_SQLITE` çalıştırın. Database dersi için nihai test PostgreSQL üzerinde yapılmalıdır.

## 13. Ekip çalışması ve teslim

Bir ekip üyesi migration dosyasını oluşturup GitHub reposuna gönderir. Diğerleri repo kopyasında kendi `.venv` ve PostgreSQL veritabanını oluşturur. Projeyi GitHub'a yüklemek istiyorsanız önce `git init`, `git add .`, `git commit -m "Initial SmartStudy Django project"` çalıştırın; özel bir repository oluşturup GitHub'ın verdiği remote/push komutlarını kullanın. `.gitignore` parolalar, sanal ortam, SQLite ve yüklenen PDF'leri hariç tutar. Ortam değişkenleri terminale özel kalır. Ekipte gerçek kişisel dosya ve parola paylaşmayın.

Rapor için ekran görüntüleri: Login, Register, Dashboard, Profile/Availability, Matching, Study Requests, Study Groups, Study Room, Chat, Voting, Calendar, Goals/Progress, Timer/Focus, Focus together, Resources, Tasks, Attendance/Feedback, Notifications, Statistics/Badges, Admin, mobil görünüm ve pgAdmin tablo/sorgu sonuçları. Proposal'ı `docs/PROPOSAL.md` dosyasından alın; ekip bilgilerini doldurun. Nihai raporda gerçekte alınmış sonuçları ve test hatalarını yazın, başarısız testleri başarı gibi göstermeyin.

Yerel çalışma teslim için temel yöntemdir. Hocanız hosting isterse üretim ayarları, HTTPS, güvenli secret key, production WSGI server, private upload storage, email verification ve erişim politikası gerekir; bu paket internet üzerinde doğrudan yayınlanmaya hazır değildir. `runserver` üretim sunucusu değildir. Her şeyin çalıştığını ancak kendi ortamınızda test ettikten sonra söyleyebilirsiniz.


## 14. Çeviriler (Türkçe / İngilizce)

Türkçe metinler `locale/tr/LC_MESSAGES/django.po` dosyasındadır; derlenmiş `django.mo` pakette hazırdır, ek kurulum gerekmez. Bir şablona yeni metin eklerseniz `{% translate 'Text' %}` kullanın. Çeviriyi güncellemek için GNU gettext gerekir (Windows'ta ayrıca kurulur): `python manage.py makemessages -l tr`, `.po` dosyasında `msgstr` satırını doldurun, sonra `python manage.py compilemessages`. gettext kurmak istemezseniz yeni metinler İngilizce görünür; site yine çalışır.

## 15. Dosya haritası (sürüm 2)

| Dosya | Görev |
|---|---|
| `study/models.py` | 25 model; yeni alanlar: `Poll.creator`, `Profile.language/on_leaderboard`, `created_at/joined_at` alanları |
| `study/views.py` | Sayfalar, oda işlemleri (`TAB` sözlüğü hangi sekmeye dönüleceğini belirler), bildirim JSON ucu |
| `study/services.py` | Eşleşme puanı, `leaderboard()` (Window + DenseRank), rozetler, `notify()` (alıcının dilinde) |
| `study/middleware.py` | Giriş yapan kullanıcının profilindeki dili etkinleştirir |
| `study/context_processors.py` | Menüdeki okunmamış bildirim sayısı |
| `study/templatetags/ui.py` | SVG ikonlar ve avatar renkleri |
| `study/static/study/style.css` | Tasarım, açık/koyu tema değişkenleri, mobil kurallar |
| `study/static/study/app.js` | Tema, mobil menü, sekmeler, silme onayı, canlı bildirimler |
| `study/static/study/timer.js` | Pomodoro halkası |


**Sürüm 2.1:** Ekip kararıyla engelleme/şikayet ve grup sohbeti kaldırıldı (`0002_remove_block_report_message` migration'ı bu tabloları siler; eski kurulumlarda `migrate` çalıştırmanız yeterli). Grup odasının ilk sekmesi artık Genel bakış: sıradaki oturum, size atanmış görevler, açık oylamalar, son sorular ve kaynaklar.


**Sürüm 2.2: Partner alanı ve sohbet.** İki öğrenci partner olunca (istek kabul edilince) yalnızca ikisinin görebildiği bir **partner alanı** açılır: özel sohbet, çalışma buluşmaları (takvimde de görünür) ve ortak yapılacaklar listesi; sayfanın üstünde ortak dersler ve ikisinin de boş olduğu saatler yazar. Partnerlik her zaman iki kişiliktir: A hem B hem C ile partner olsa bile B ile C partner olmaz ve birbirlerinin alanını göremez (testle doğrulanır). Partneri kaldırmak o ikilinin alanını siler. Grup odalarına **Sohbet** sekmesi geri geldi; lider her mesajı, üyeler kendi mesajlarını silebilir. Sohbet bildirimleri sohbet başına tek bildirimle sınırlıdır. Yeni tablolar: `study_message`, `study_partnermessage`, `study_partnermeeting`, `study_partnertodo` (`0003_partner_space_and_chat`).

**Sürüm 2.3: Birlikte odak.** Grup odasında ve partner alanında **Birlikte odak** sekmesi var. Oturum başlatırken çalışma şekli seçilir: **Birlikte çalışma** (grup çalışması / partner çalışması) seçilirse herkes **tek ortak sayaçla** çalışır; biri başlatınca, duraklatınca ya da mola bitince herkeste aynı anda değişir. **Soru çözme** ve **Sessiz çalışma** seçilirse herkes aynı oturumda ama **kendi sayacıyla, bağımsız** çalışır; diğerlerinin durumu görünür. Biten her blok, katılan herkes için `source='together'` olarak çalışma kaydına yazılır (istatistik, rozet, liderlik tablosu); erken ayrılınca çalışılan dakikalar yine kaydedilir. Sayaç sunucuda tutulur, kimse sayfayı açık tutmasa da blok doğru sayılır; aynı blok iki kez kaydedilmez. Yeni tablolar: `study_focussession`, `study_focusparticipant` (`0005_focus_together`).

## PostgreSQL ile çalıştırma (pgAdmin'de görmek için)

`CALISTIR.bat` kolaylık için SQLite kullanır; veriler klasördeki `db.sqlite3` dosyasında durur ve pgAdmin'de görünmez. Proposal'da belirtildiği gibi PostgreSQL ile çalıştırmak için:

1. PostgreSQL servisinin açık olduğundan emin olun (pgAdmin'e girebiliyorsanız açıktır).
2. **`CALISTIR_POSTGRE.bat`** dosyasına çift tıklayın, PostgreSQL şifrenizi yazın (ekranda görünmez).
3. İlk seferde `smartstudy_django` veritabanı otomatik oluşturulur, tablolar kurulur, `db.sqlite3` içindeki tüm veriler (kullanıcılar, gruplar, mesajlar, çalışma kayıtları) PostgreSQL'e taşınır ve `02_postgresql_features.sql` (view, fonksiyon, trigger) çalıştırılır. Sonraki açılışlarda sadece site açılır.
4. pgAdmin'de: *Servers → PostgreSQL → Databases → smartstudy_django → Schemas → public → Tables*. Tabloları görmek için gerekirse *Refresh* yapın. `03_queries.sql` sorguları *Query Tool* ile çalıştırılabilir.

Ağda paylaşmak için `AGDA_PAYLAS_POSTGRE.bat` kullanılır. PostgreSQL'e geçtikten sonra hep `_POSTGRE` dosyalarını kullanın; `CALISTIR.bat` ayrı olan SQLite veritabanını açar.

**Sürüm 2.4: 23 tablo.** Tablo sayısı 31'den 23'e indirildi (`auth_user` + 22 `study_` tablosu), veriler kaybolmadan taşındı (`0006`–`0008` migration'ları). Partner sohbeti grup sohbetiyle aynı `study_message` tablosunda; partner buluşmaları ve birlikte odak oturumları `study_session`'da, odak katılımcıları `study_attendance`'ta; partner yapılacakları `study_task`'ta. Bu üç tablo "ya grup ya partnerlik" bilgisini tutar, CHECK kısıtı ikisinden tam birinin dolu olmasını zorunlu kılar. Grup odası konusu `study_studygroup.topic` sütunu oldu. Grup daveti artık bildirim olarak gider, davet edilen kişi gruba **Katıl** ile girer. **Soru-cevap** özelliği kaldırıldı; mevcut sorular ve cevaplar grup sohbetine mesaj olarak taşındı. Ayrıntı: `docs/DATABASE.md`.
