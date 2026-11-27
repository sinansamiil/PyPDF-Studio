# PyPDF Studio - Yerel PDF İsviçre Çakısı 🛠️📄

Tamamen yerel ve **çevrimdışı (offline)** çalışan, hızlı, modern karanlık/aydınlık tema destekli, profesyonel bir **Masaüstü PDF Düzenleme ve Dönüştürme Uygulaması**.

---

## 🚀 Öne Çıkan Özellikler

PyPDF Studio, internet bağlantısına ihtiyaç duymadan, belgelerinizi hiçbir buluta yüklemeden tamamen kendi bilgisayarınızda maksimum gizlilik ve güvenlikle işler:

1. **📄 PDF Birleştir (Merge):**
   - Birden fazla PDF belgesini sürükle-bırak veya dosya seçiciyle listeye ekleme.
   - Dosyaların sırasını **Yukarı Taşı (▲) / Aşağı Taşı (▼) / Sil (✕)** butonlarıyla dinamik düzenleme.
   - Her belgenin yanında sayfa sayısı ve dosya boyutu rozetleri.
   - Tek tıkla yeni PDF olarak birleştirip kaydetme.

2. **✂️ Sayfa Ayıkla & Böl (Split / Extract):**
   - Seçilen PDF'in ilk sayfalarını yatay önizleme çubuğunda küçük resimlerle görselleştirme.
   - **Belirli Sayfaları Ayıkla:** `1, 3, 5-8` formatında girilen sayfaları tek bir yeni PDF olarak kaydetme.
   - **Tüm Sayfaları Böl:** Her sayfayı `dosya_sayfa_1.pdf`, `dosya_sayfa_2.pdf` şeklinde klasöre toplu olarak ayırma.

3. **🔄 Sayfa Döndür & Sil (Organize):**
   - PDF'in tüm sayfalarını dinamik ve duyarlı bir **Görsel Kart Izgarasında (Grid)** görüntüleme.
   - Her sayfa kartında anlık **↺ 90° Sola Döndür** ve **↻ 90° Sağa Döndür** butonları (küçük resim anında döner).
   - İstenmeyen sayfaları tek tıkla **🗑 Sil** / **Geri Al** imkanı.
   - Tüm sayfaları toplu döndürme ve sıfırlama kısayolları.
   - Düzenlenen sayfaları doğrudan yeni PDF olarak kaydetme.

4. **🖼️ PDF → Görsel (PNG / JPG):**
   - PDF sayfalarını yüksek çözünürlüklü dijital görsellere dönüştürme.
   - **Format Seçenekleri:** `PNG (Kayıpsız / Şeffaflık Destekli)` veya `JPG (Yüksek Kalite)`.
   - **DPI / Kalite Seçimi:**
     - `150 DPI (Standart Ekran / E-posta)`
     - `300 DPI (Yüksek Baskı Kalitesi - Tavsiye Edilen)`
     - `600 DPI (Ultra Arşiv Kalitesi)`
   - Tüm sayfaları veya seçilen sayfa aralığını hedef klasöre aktarma.

5. **📑 Görsellerden PDF Oluştur (Images → PDF):**
   - Çoklu görsel dosyalarını (`.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`) sürükle-bırak ile ekleme.
   - Görselleri listede sıralama, çözünürlüklerini ve küçük resimlerini görme.
   - **Sayfa Boyutu Seçenekleri:**
     - `Orijinal Görsel Boyutu` (Görselin kendi çözünürlüğünde sayfa)
     - `A4 Dikey (Sayfaya Orantılı Sığdır)`
     - `A4 Yatay (Sayfaya Orantılı Sığdır)`
   - Tek bir PDF albümü veya sunum belgesi olarak dışa aktarma.

---

## 🎨 UI/UX ve Performans

- **Modern Tasarım:** `customtkinter` ile yuvarlatılmış köşeler, şık tipografi ve akıcı geçişler.
- **Tema Desteği:** Sol menü altından anında **Koyu (Dark)**, **Açık (Light)** veya **Sistem** temasına geçiş.
- **Sürükle-Bırak:** `tkinterdnd2` altyapısı ile dosyaları doğrudan uygulama pencerelerine bırakabilme (fallback destekli).
- **Asenkron Çalışma (Threading):** Büyük belgelerde veya 600 DPI render işlemlerinde arayüz asla donmaz; canlı `CTkProgressBar` ve durum metinleri kullanıcıyı bilgilendirir.
- **Kullanıcı Geri Bildirimi:** İşlem bittiğinde çıkan diyalogdan doğrudan **"📁 Dosyayı / Klasörü Aç"** butonu ile Windows Gezgini'nde hedefe gidebilme.

---

## 💻 Kurulum ve Çalıştırma

### 1. Gereksinimleri Yükleme
```bash
pip install -r requirements.txt
```

### 2. Masaüstü Kısayolu Oluşturma
Konsol penceresi açılmadan doğrudan çalışan masaüstü kısayolunu ve modern uygulama ikonunu oluşturmak için:
```bash
python create_shortcut.py
```
*(Ayrıca uygulamanın sol menüsündeki "⭐ Masaüstü Kısayolu Ekle" butonuna tıklayarak da istediğiniz zaman kısayol oluşturabilirsiniz).*

### 3. Uygulamayı Başlatma
- **Masaüstünden:** Oluşturulan `PyPDF Studio` kısayoluna çift tıklayın.
- **Konsolsuz Başlatma (Terminal Açılmaz):**
  ```bash
  pythonw main.py
  ```
- **Standart Başlatma:**
  ```bash
  python main.py
  ```

---

## 📁 Proje Mimarisi

```text
PyPDF Studio/
├── assets/
│   └── pypdf_studio.ico       # Çoklu çözünürlüklü özel uygulama ikonu
├── create_shortcut.py         # İkon üreteci ve Windows masaüstü (.lnk) kısayol kurulumu
├── main.py                    # Ana pencere, sol menü, tema yönetimi ve yaşam döngüsü
├── pdf_engine.py              # PyMuPDF ve Pillow tabanlı arayüzden bağımsız PDF motoru
├── ui_views.py                # 5 ana araç sekmesi, sürükle-bırak ve bildirim bileşenleri
├── requirements.txt           # Python bağımlılıkları
└── README.md                  # Proje dokümantasyonu
```
