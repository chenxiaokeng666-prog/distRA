# distRA — Mimari, Ontoloji ve Yetki Spesifikasyonu

> *"Klasör içinde klasör içinde klasör olmamalı. İşletim sistemi gerçekliğe öykünmeli; mekân, aidiyet, egemenlik ve çalışma yüzeyi birbirine karışmamalı."*

---

## 1. Temel Felsefe

Klasik işletim sistemleri (UNIX/POSIX, Windows, macOS) bütün dünyayı tek bir soyutlamaya sıkıştırır: **iç içe sonsuz derinlikte klasörler**. Bu yaklaşım:
- Fiziksel dünyadaki **mülkiyet / aidiyet** kavramını (ülke, disk, yönetim alanı) birbirine karıştırır,
- **Oturum (session)** ile **çalışma alanını (workspace)** birbirinden koparır,
- Kullanıcıların ve AI ajanların aynı anda düzenli biçimde çalışabileceği doğal bir mekânsal sınır sunmaz.

**distRA**, bu paradigmayı reddeder ve her varlığı **tipi sabit, kendi içinde yuvalanamayan (non-recursive)** gerçekçi katmanlara ayırır.

---

## 2. Mekânsal Ontoloji (12 Katman)

| Seviye | Tür (`NodeType`) | Gerçek Dünya Karşılığı | İzin Verilen Üst Katman | Kurallar |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `ulke` | Ağ / Aidiyet / Egemenlik Bölgesi | *(Kök)* | Diskin ağda konumlandığı ülke (`turkiye`, `amerika` vb.) |
| 2 | `arazi` | Fiziksel / Sanal Hard Disk | `ulke` | Ülke değiştirildiğinde (`relocate`) aidiyeti taşınır |
| 3 | `beylik` | OS Yönetim Alanı / Hegemonya | `arazi` | İşletim sisteminin **Root** yönetim katmanı |
| 4a | `saray` | Egemenin (Root) Özel Alanı | `beylik` | **Bir beylikte en fazla 1 Saray olabilir** |
| 4b | `bina` | Normal Kullanıcı Alanı (User) | `beylik` | Birden fazla olabilir; saray statüsünde değildir |
| 5 | `kat` | Workarea / Oturumlar Bütünü | `saray`, `bina` | Birden fazla odayı barındıran çalışma katı |
| 6 | `oda` | Çalışma Ortamı / Tekil Oturum | `kat` | Her oturum bir odadır; boş olabilir, sadece masa/dolap içerebilir |
| 7a | `masa` | Çalışma Yüzeyi (Masaüstü) | `oda` | Odada `main` (baş masa) ve ek masalar olabilir |
| 7b | `dolap` | Arşiv Mobilyası | `oda` | Klasör ve dosyaların düzenli saklandığı yer |
| 8 | `klasor` | Mavi Dosya Klasörü / Cilt | `dolap`, `masa` | Birden fazla `dosya` tutabilir |
| 9 | `dosya` | Evrak Dosyası | `masa`, `klasor`, `dolap` | Masada açıkta veya klasör/dolapta durabilir |
| 10 | `evrak` | Gerçek Belge / Veri Yükü | `dosya`, `masa` | Diskte düz `evrak_store/<id>.dat` olarak tutulur |

### Katı Öz-Yuvalama Yasakları
Sistemdeki **hiçbir nesne kendi türünden bir nesneyi içeremez**:
- Ülke içinde ülke olmaz (`ulke ⊄ ulke`)
- Arazi içinde arazi olmaz (`arazi ⊄ arazi`)
- Beylik içinde beylik olmaz (`beylik ⊄ beylik`)
- Saray içinde saray olmaz (`saray ⊄ saray`)
- Bina içinde bina olmaz (`bina ⊄ bina`)
- Kat içinde kat olmaz (`kat ⊄ kat`)
- Oda içinde oda olmaz (`oda ⊄ oda`)
- Masa içinde masa olmaz (`masa ⊄ masa`)
- Dolap içinde dolap olmaz (`dolap ⊄ dolap`)
- Klasör içinde klasör olmaz (`klasor ⊄ klasor`)
- Dosya içinde dosya olmaz (`dosya ⊄ dosya`)
- Evrak içinde evrak olmaz (`evrak ⊄ evrak`)

---

## 3. Egemenlik, Kullanıcı ve Ziyaretçi Yetki Modeli

distRA'da izinler klasik `rwx` bitleriyle değil, **mekânsal sahiplik ve ziyaretçilik** haklarıyla tanımlanır:

### 3.1. Ülke ve Arazi Seviyesi
- **Ülke (`ulke`)**: Bir ülkeye dışarıdan ziyaretçi gelebilir; büyük ağ katmanında ülkenin sahipliği devredilebilir.
- **Arazi (`arazi`)**: Ülke içindeki bir toprağa gelen aktöre:
  1. **Ziyaretçi** statüsü verilebilir,
  2. Toprağın üzerinde **yeni bir Hegemonya (`beylik`)** tahsis edilebilir,
  3. Mevcut bir beyliğin **tacı (sahipliği)** devredilebilir,
  4. Mevcut beylik içinde kalması şartıyla *"saray yapamazsın ama kendine bir **Bina** yapabilirsin"* yetkisi verilebilir.

### 3.2. Beylik (Root), Saray (Root User) ve Bina (Normal User)
- **Beylik / Hegemonya (`beylik`) = `root`:** Tüm yönetim alanının en üst otoritesidir.
- **Saray (`saray`) = `root`'un kendi kullanıcı alanı:** Hegemonyada yalnızca bir tanedir.
- **Bina (`bina`) = Normal `User`:** Windows'daki standart kullanıcı hesabına karşılık gelir. Egemenin dışındaki kullanıcılar veya ekipler kendi binalarına sahip olabilir. Bir ziyaretçi hem sarayı hem bir binayı ziyaret edebilir.

### 3.3. Kat ve Oda (Oturumlar ve Çalışma Alanları)
- **Kat (`kat`) = Workarea'lar Bütünü:** Bir ziyaretçiye bir katın tamamına erişim veya kat sahipliği verilebilir.
- **Oda (`oda`) = Çalışma Ortamı / Oturum:**
  - Windows'taki `Win+Tab` sanal masaüstlerine benzer, ancak her oda kalıcı mobilyaları (`masa`, `dolap`) ve içindeki evraklarıyla gerçek bir çalışma alanıdır.
  - Bir ziyaretçiye kattaki birkaç odaya ziyaretçilik izni verilebileceği gibi, tek bir odanın doğrudan sahipliği de verilebilir.
  - **Oda Çeşitleri:** Oda illa masa ve dolap barındırmak zorunda değildir:
    - *Tam donanımlı oda* (baş masa + ek masalar + dolap)
    - *Yalnızca masalı oda* (hızlı ortak çalışma / toplantı odası)
    - *Yalnızca dolaplı oda* (arşiv / kasa odası)
    - *Boş oda* (bekletme / hazırlık / karantina odası)

### 3.4. Eşya Sahipliği vs. Oda Sahipliği
Odalar çoklu kullanıcı ve çoklu AI ajan iş birliğinin merkezidir. Bir odaya gelen ziyaretçiye **odanın sahipliği verilmeden** şu haklar tanınabilir:
- **Masa Sahipliği:** Ziyaretçi odadaki eşyaların yerini/yapısını değiştiremez; ancak kendisine tahsis edilen (veya attığı) masanın ve o masadaki evrakların sahibidir. Baş masa (`main`) başkasına aitken, ziyaretçi odadaki ikincil masada özgürce çalışabilir.
- **Dolap Sahipliği:** Ziyaretçiye odada özel bir dolap verilebilir; dolabın içindeki klasör ve evrakların sahibidir, odanın geri kalanına müdahale edemez.

### 3.5. Rol Özeti

| Rol | Kapsam | Yapabilecekleri |
| :--- | :--- | :--- |
| `egemen` | `beylik` / `arazi` | Taç devri, bina tahsisi, tüm mekân yönetimi |
| `sahip` | `bina` / `kat` / `oda` | Alt öğe oluşturma, düzenleme, ziyaretçi davet etme |
| `esya_sahibi` | `masa` / `dolap` | Kendi masa/dolabında klasör, dosya, evrak yönetme |
| `ziyaretci` | `ulke`..`oda` | İzin verilen kapsamdaki öğeleri okuma / oturuma katılma |

---

## 4. Masaüstü Sağ-Tık Kontratı (`allowed_children_for`)

distRA'nın işletim sistemi katmanına (örneğin Debian tabanlı dağıtımın pencere/masaüstü kabuğuna) entegrasyonunda arayüz, izin verilen eylemleri doğrudan çekirdeğin `allowed_children_for` kontratından okur:

- **Saray / Bina** içinde sağ tık → Yeni: yalnızca `kat`
- **Kat** içinde sağ tık → Yeni: yalnızca `oda`
- **Oda** içinde sağ tık → Yeni: `masa`, `dolap`
- **Masa** üstünde sağ tık → Yeni: `klasor`, `dosya`, `evrak`
- **Dolap** içinde sağ tık → Yeni: `klasor`, `dosya`
- **Klasör** içinde sağ tık → Yeni: yalnızca `dosya`
- **Dosya** içinde sağ tık → Yeni: yalnızca `evrak`
- **Evrak** içinde sağ tık → Yeni: *(boş)*

Bu sayede kurallar yalnızca bir uygulamada değil, **doğrudan işletim sisteminin kullanıcı etkileşim katmanında** garanti altına alınır.

---

## 5. Çoklu İnsan ve AI Ajan Çalışma Modeli

Her `oda` bir aktif oturum alanıdır:
- İnsanlar (`actor_kind = "human"`) ve AI ajanlar (`actor_kind = "agent"`) aynı odaya katılabilir (`join_room`).
- Her ajan odaya kendi masasını atabilir (`--create-masa`), kendi masası üstünde `dosya` ve `evrak` üretebilir.
- Disk katmanı (`registry.db` SQLite WAL + düz `evrak_store/`) aynı anda onlarca aktörün çakışmasız yazıp okumasına uygun tasarlanmıştır.

---

## 6. Dağıtım Yol Haritası (Debian / Minimal Linux)

1. **Faz 1 (Tamamlandı):** Çekirdek ontoloji, düz depolama, CLI/shell ve `--json` ajan arayüzü.
2. **Faz 2 (Sıradaki):** Kalıcı `distra-d` (daemon) + oda içi olay/mesajlaşma akışı ve ayrıntılı yetki/sahiplik (`grants`) mekanizması.
3. **Faz 3:** Minimal Debian rootfs içine `distra` çekirdeğinin gömülmesi (login = oda seçimi; klasik `/home` yerine doğrudan `distRA` oturumu).
4. **Faz 4:** Sağ-tık `allowed_children_for` kontratıyla çalışan özel grafik masaüstü kabuğu ve QEMU/KVM üzerinden boot edilebilir `.iso` dağıtımı.
