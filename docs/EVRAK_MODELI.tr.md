# distRA: Kağıt benzeri evrak modeli

**Durum:** Tasarım isteği. Aşağıdaki davranışlar uygulama taahhüdü değil, geliştirilecek ürünün yönüdür.

## Tasarım ilkesi

distRA'da evrak, bir bilgisayar dosyasına verilen yeni bir ad değil; gerçek hayatta tanınan, açılan ve üzerinde çalışılan bir nesnedir. Kağıt hissi yalnızca doku, çizgi veya animasyondan gelmez. Evrakın düzeni, ne yapılabileceğini göstermeli; kullanıcı aynı boş editörde her belgeyi baştan kurmak zorunda kalmamalıdır.

## İlk örnek: Tablo Defteri

- Masadaki defter, adı ve dönemini taşıyan bir kapakla açılır. Numaralı, tarihli sayfalarında çizgiler, sütun başlıkları ve satırlar bulunur.
- Örneğin haftalık üretim planı defterinde her hafta bir sayfadır. Satırda tarih, ürün, planlanan ve gerçekleşen adet yazılabilir. Sayısal alan, toplam ve doğrulama çalışır; defter bir resim veya düz metin değildir.
- Bir insan satırı düzenleyebilir. AI, ilgili satıra bağlı bir kenar notu veya değişiklik önerisi bırakabilir. Öneri, insan kabul etmeden kaynak hücreyi değiştirmez.
- Excel/CSV içe ve dışa aktarım için kullanılabilir. distRA'da günlük çalışma nesnesi Excel dosyası değil, defterin kendisidir.

## Diğer evraklar

Dilekçenin muhatap, talep ve imza; tutanağın katılımcı, karar ve imza; kontrol föyünün kontrol kalemi, sonuç ve tarih alanları olur. Bunlar aynı editörün görsel kaplamaları değil, ayrı veri yapıları ve kullanım kuralları olan evrak türleridir.

## İlk prototipin kabul ölçütü

Kullanıcı bir masada Tablo Defteri oluşturabilmeli, yeni bir tarihli sayfa açabilmeli, tabloya satır girebilmeli ve defteri kapatıp açtığında bu düzeni koruyabilmelidir. Bir AI önerisi hangi satıra ait olduğu belli olacak şekilde görünmeli ve kabul edilmeden veriyi değiştirmemelidir. İlk sürüm için 3D model veya eksiksiz Excel uyumluluğu gerekmez.
