# distRA

**distRA**, klasik *"klasör içinde klasör"* ağacını reddeden; gerçeğe öykünen, katı tipli, mekânsal bir işletim sistemi çekirdeği ve dosya sistemi arayüzüdür.

## Temel Felsefe ve Hiyerarşi

Hiçbir nesne kendi türünden bir nesneyi barındıramaz:

- **Ülke (`ulke`)**: Diskin ağ üzerindeki egemenlik/aidiyet konumu (`turkiye`, `amerika`, vb.).
- **Arazi (`arazi`)**: Fiziksel/sanal disk. Ülke değiştirdiğinde aidiyet de taşınır.
- **Beylik (`beylik`)**: Arazi üzerindeki yönetimsel OS alanı.
- **Saray (`saray`) / Bina (`bina`)**: Bir beylikte en fazla **1 Saray** olabilir; birden fazla **Bina** yapılabilir.
- **Kat (`kat`)**: Saray veya Bina içindeki katlar.
- **Oda (`oda`) = Oturum**: Her oturum bir odadır. Oda açıldığında otomatik olarak `main` **Masa** kurulur.
- **Masa (`masa`) & Dolap (`dolap`)**: İnsanlar ve AI ajanlar aynı odaya girip kendi masalarını atabilir; açıkta dosya tutabilir veya dolaptaki klasörlere kaldırabilir.
- **Klasör (`klasor`)**: Dolap veya masa üzerinde durur; içinde birden fazla **Dosya** barındırır (klasör içinde klasör olmaz).
- **Dosya (`dosya`)**: Masa üstünde açıkta veya klasör içinde durur; içinde **Evrak (`evrak`)** taşır (dosya içinde dosya olmaz).

Disk üzerinde `evrak_store/` tamamen **düz (flat)** tutulur; alttaki Linux dosya sisteminde bile iç içe klasör oluşturulmaz.

Ayrıntılı mimari, yetki/ziyaretçi modeli (Beylik=Root, Saray=Root User, Bina=Normal User, Kat=Workarea, Oda=Oturum, Eşya Sahipliği) ve Debian dağıtım yol haritası için: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Hızlı Başlangıç

```bash
# Başlangıç dünyasını kur
./bin/distra --root ./distra_world init

# Etkileşimli kabuğu başlat
./bin/distra --root ./distra_world shell
```

Kabuk içinde örnek komutlar:
- `harita` / `tree` — Mekânsal yapıyı göster
- `gir turkiye/disk0/ana-beylik/saray/kat-1/ana-oda` — Odaya (oturuma) gir
- `oturum_katil ajan-masa` — Odaya yeni masa atıp oturuma katıl
- `dosya_ac notlar` → `evrak_yaz notlar plan.txt "İlk görev"` — Masada dosya aç ve evrak yaz
- `kimler` / `who` — Odadaki aktif insan ve AI ajanları gör
- `ulke_degistir /turkiye/disk0 amerika` — Araziyi başka ülkeye taşı

## AI Ajanlar İçin CLI (`--json`) ve MCP Sunucusu

CLI üzerinden:
```bash
./bin/distra --root ./distra_world --actor ajan-1 --kind agent --json \
  join /turkiye/disk0/ana-beylik/saray/kat-1/ana-oda --masa ajan-1-masasi --create-masa
```

**Model Context Protocol (MCP)** destekli herhangi bir AI ajanı (Antigravity, Claude, Cursor, Codex vb.) doğrudan `distRA`'ya bağlamak için:
```json
{
  "mcpServers": {
    "distra": {
      "command": "/home/fedg/İndirilenler/distRA/bin/distra-mcp",
      "env": {
        "DISTRA_ROOT": "/home/fedg/İndirilenler/distRA/distra_world"
      }
    }
  }
}
```
MCP araçları: `distra_ls`, `distra_allowed`, `distra_join_room`, `distra_who`, `distra_create`, `distra_write_evrak`, `distra_read_evrak`, `distra_post_board`, `distra_read_board`, `distra_grant`, `distra_audit`.

## Testler

```bash
python3 -m unittest discover -s tests -v
```
