# Çakı — Tasarım Dokümanı

**Tarih:** 2026-12-05
**Proje Dizini:** `C:\Users\cebba\.gemini\antigravity\scratch\caki`
**Durum:** Onay bekliyor

---

## 1. Amaç ve Neden

**Çakı**, Windows'ta CopyQ mantığında arka planda sessizce çalışan hafif bir sistem tepsisi ("cep bıçağı") dosya dönüştürücüsüdür. Bir mimarın günlük iş akışında sıkça karşılaştığı — DXF ↔ DWG dönüşümü, DWG sürüm düşürme, fotoğraf → PSD dönüşümü, ağır pafta PDF ve render/video sıkıştırma, 3D mesh dönüştürme gibi — işlemleri ağır programları (AutoCAD, Photoshop, Acrobat, Premiere vb.) açmadan, tek bir kısayol veya sağ tıkla açılan **çark menü (radial wheel)** üzerinden saniyeler içinde yapmasını sağlar.

## 2. Hedefler, Kapsam Dışı (Non-Goals) ve Anti-Hedefler

### Hedefler
- **Anlık tetikleme:** Windows Explorer'da dosya(lar) seçiliyken global kısayol (hibrit basılı tut-bırak / kısa bas-tıkla) veya sağ tık menüsüyle imlecin yanında çark menü açılması.
- **Bağlama duyarlı çark:** Seçili dosya türüne (veya çoklu seçime) göre en alakalı 6–8 hedef dönüşüm diliminin otomatik sunulması.
- **5 ana kategori desteği:**
  1. **CAD:** DXF ↔ DWG, DWG sürüm düşürme (`DWG 2013` / `DWG 2010`), DXF/DWG → PDF, SVG, PNG.
  2. **Görsel & Photoshop:** JPG, PNG, WEBP, TIFF, BMP, HEIC, ICO ↔ **PSD** ve birbirleri arası dönüşüm; ağır render PNG'lerini hızlıca hafif JPG/WEBP'e sıkıştırma.
  3. **PDF & Belge:** PDF ↔ JPG/PNG, PDF sıkıştırma (mail/WhatsApp boyutuna), PDF sayfa bölme (sayfa sayfa PNG/JPG veya ayrı PDF), çoklu görsel/PDF → Tek PDF birleştirme, Office (DOCX/XLSX/PPTX) ve TXT/MD/HTML → PDF.
  4. **Video & Ses:** MP4, MOV, MKV, WEBM, AVI, GIF; MP3, WAV, FLAC, OGG, M4A; videodan ses ayırma; Lumion/D5/Enscape walkthrough videolarını **"WhatsApp MP4"** (uyumlu H.264/AAC, sıkıştırılmış) haline getirme.
  5. **3D Mesh:** OBJ ↔ STL ↔ GLB/GLTF ↔ PLY ↔ DAE ↔ 3MF.
- **Toplu işlem:** Birden fazla dosya seçildiğinde hepsini aynı hedefe dönüştürme veya birleştirme (ör. 10 görsel → Tek PDF).
- **CopyQ ruhu:** İsteğe bağlı olarak sonucu panoya otomatik kopyalama (doğrudan WhatsApp/mail'e `Ctrl+V`), sistem tepsisinde son dönüşüm geçmişi ("Klasörde Aç" kısayoluyla) ve sürükle-bırak mini hedefi.
- **%100 Çevrimdışı ve Güvenli:** Hiçbir proje dosyası internete veya buluta gönderilmez.

### Kapsam Dışı (Non-Goals)
- Kapalı 3D/BIM proje formatları (`.skp`, `.max`, `.rvt`, `.3dm`) arasında doğrudan dönüşüm.
- Görsel düzenleme, katman editleme, video kurgulama veya OCR/yapay zeka tabanlı arka plan silme.
- macOS veya Linux desteği (ilk sürüm yalnızca Windows).

### Anti-Hedefler (Başarısızlık Sayılacak Durumlar)
- Orijinal dosyanın üzerine yazılması veya bozulması.
- Çarkın açılırken hissedilir gecikme (donma) yaşatması veya dönüşüm sırasında arayüzün kilitlenmesi.
- Çarkın 15-20 seçenekle dolup kalabalıklaşması (maksimum 6–8 net dilim kuralı).
- Harici araç (ör. ODA File Converter) eksik olduğunda uygulamanın çökmesi veya anlamsız hata vermesi — bunun yerine net durum ve tek tıkla kurulum yönlendirmesi göstermesi gerekir.

## 3. Kısıtlar

- **Platform:** Windows 10/11.
- **Gizlilik:** Tüm dönüşümler yerel bilgisayarda yapılır; ağ erişimi yalnızca kullanıcı isterse eksik harici araç kurulum sayfasını açmak için kullanılır.
- **Tahribatsız çıktı:** Çıktı dosyaları orijinal dosyanın bulunduğu klasöre kaydedilir; aynı isimde dosya varsa otomatik numara eklenir (`plan_1.dwg` gibi).
- **Makine durumu (keşif bulgusu):** Kullanıcının bilgisayarında Python 3.13 ve FFmpeg 9.1 kurulu. ODA File Converter ve LibreOffice şu an kurulu değil; Çakı bu harici araçları otomatik tespit edecek, kurulu olmayanlar için Ayarlar ekranında durum ve tek tıkla kurulum/indirme yönlendirmesi sunacak.

## 4. Değerlendirilen Yaklaşımlar

1. **Python + Qt (PySide6) Masaüstü Uygulaması *(Seçilen)***
   - CopyQ'nun kendisi de Qt ile yazılmıştır. Şeffaf, çerçevesiz, animasyonlu çark menü (`QPainter`), sistem tepsisi, global kısayol ve Windows Explorer entegrasyonu tek kod tabanında toplanır.
   - `PyMuPDF`, `Pillow`, `pillow-heif`, `psd-tools`, `pytoshop`, `ezdxf`, `trimesh` gibi dönüştürme kütüphaneleri doğrudan uygulama içinde çalışır; harici olarak yalnızca FFmpeg, ODA File Converter ve (varsa) Word/LibreOffice çağrılır.
   - **Ödünleşim:** PyInstaller ile tek `.exe` paketlendiğinde ~80–120 MB disk, arka planda ~40–60 MB RAM.
2. **Tauri (Rust + Web Arayüzü) + Harici/Python Worker**
   - Boşta daha düşük RAM (~20–30 MB), ancak iki farklı ekosistem köprülemek gerekir; odak çalmadan şeffaf çark penceresi ve çoklu dönüştürücü entegrasyonu daha karmaşıktır.
3. **C# / .NET (WPF) + CLI Araçları**
   - En doğal Windows entegrasyonu, ancak PSD/DXF/3D/PDF kütüphaneleri .NET'te ücretsiz olarak sınırlı olduğundan yine harici CLI veya Python katmanı gerektirir.

**Neden 1. seçenek seçildi:** Tek dilde hem pürüzsüz Qt arayüzü hem de mimari/medya dönüştürme kütüphanelerine doğrudan erişim sağlar; geliştirme ve bakım en temiz bu yaklaşımla olur.

## 5. Kullanıcının Karar Verdiği Davranışlar

- **Uygulama adı:** Çakı.
- **Kapsam:** Tüm 5 kategori (CAD, Görsel/PSD, PDF/Belge, Video/Ses, 3D Mesh) + 4 mimar eklentisi (DWG sürüm düşürme, PDF bölme/birleştirme, WhatsApp MP4 sıkıştırma, Panoya Kopyala & Tepsi Geçmişi).
- **Tetikleme (Hibrit):**
  - **Kısa basış (< 250 ms):** Çark imleç konumunda açılır ve sabit kalır; dilime tıklanınca dönüşüm başlar (`Esc` veya dışarı tıklama iptal eder).
  - **Basılı tut-kaydır-bırak (≥ 250 ms):** Kısayol basılı tutulurken çark açılır; fare ilgili dilime kaydırılıp tuş bırakılınca anında dönüşüm başlar (merkezdeki iptal dairesinde bırakılırsa iptal edilir).
  - **Sağ tık menüsü:** Windows Explorer'da dosya(lar)a sağ tıklayınca (Windows 11'de "Diğer seçenekleri göster" / `Shift+Sağ Tık` altında; basit ve yönetici izni gerektirmeyen kayıt defteri entegrasyonu) **"Çakı ile Dönüştür"** komutu mevcut tek çalışan Çakı örneğine (single-instance IPC) dosya yollarını gönderir ve çarkı sabit (tıkla-seç) modda açar.
- **CAD → PDF/PNG kalitesi:** Mimarlık paftalarında CTB kalem kalınlıkları, XREF'ler ve Paper Space düzeni kritik olduğu için bilgisayarda kurulu **AutoCAD'in arka plan motoru (`accoreconsole.exe`)** üzerinden çizim/plot alınır; AutoCAD kurulu değilse hızlı önizleme yedeği olarak `ezdxf` kullanılır.
- **Varsayılan çıktı:** Orijinal dosyanın yanına (aynı klasöre), orijinali bozmadan.

## 6. Mimari ve Uygulama Tasarımı (Builder İçin Çerçeve)

### Modül Yapısı (Önerim / Builder Kararı)
- `caki/app.py`: Tek örnek (single-instance local socket/IPC) yönetimi, Qt uygulama döngüsü, sistem tepsisi ve başlangıç kontrolü.
- `caki/ui/wheel.py`: Çerçevesiz, şeffaf, her zaman üstte (focus çalmadan) `QWidget` çark menüsü. Dinamik 4–8 dilim çizimi, hover vurgusu, merkezde dosya özeti ("plan.dxf" veya "5 dosya") ve iptal alanı.
- `caki/ui/tray.py`: Sistem tepsisi ikonu, son 10 dönüşüm geçmişi (her biri için "Klasörde Aç" ve "Panoya Kopyala"), hızlı sürükle-bırak mini penceresi, Ayarlar ve Çıkış.
- `caki/ui/settings.py`: Kısayol tuşu ayarı (varsayılan `Alt+Q`), varsayılan DWG hedef sürümü (varsayılan `ACAD2018`), sıkıştırma kalitesi, "Dönüşüm sonrası panoya kopyala" anahtarı, Windows sağ tık menüsü kur/kaldır, Windows ile başlat, harici araçların (FFmpeg, ODA File Converter, LibreOffice/Word) tespit durumu ve kurulum/yol seçici.
- `caki/platform/windows.py`:
  - Aktif Windows Explorer penceresindeki (ve Masaüstündeki) seçili dosya yollarını okuma (`win32com` Shell.Application + fallback).
  - Global kısayol dinleyici (basılı tutma süresini ölçen düşük seviyeli klavye hook / `pynput` veya Windows `RegisterHotKey` + key-up takibi).
  - Sağ tık menüsü için kullanıcı düzeyinde (admin gerektirmeyen `HKCU\Software\Classes\*\shell\CakiConvert`) kayıt defteri yönetimi.
  - Panoya dosya (CF_HDROP) ve görsel (QImage) kopyalama.
- `caki/converters/`: Her kategori için ortak arayüzlü (`Converter` base class + `ConversionRegistry`) dönüştürücü modülleri:
  - `registry.py`: Dosya uzantısı/uzantı grubuna göre çark dilimlerini (en fazla 8 dilim) ve uygun dönüştürücüyü belirler.
  - `cad.py`: `ODAFileConverter` CLI wrapper (DXF ↔ DWG, DWG → DWG 2013/2010), AutoCAD `accoreconsole.exe` arka plan plot entegrasyonu (DWG/DXF → PDF/PNG için CTB kalem kalınlıkları, XREF ve Paper Space/Layout desteği) ve AutoCAD yoksa veya hızlı SVG için `ezdxf` yedeği.
  - `image.py`: `Pillow` + `pillow-heif` + `psd-tools` (PSD → raster) + `pytoshop` (raster → PSD) + render sıkıştırma preset'i.
  - `pdf_doc.py`: `PyMuPDF` (PDF ↔ PNG/JPG, PDF sıkıştırma, PDF sayfa ayırma, çoklu görsel/PDF → Tek PDF), `python-docx`/Markdown/HTML → PDF, Office → PDF (MS Word COM veya LibreOffice headless otomatik tespiti).
  - `media.py`: `ffmpeg` wrapper (video/ses formatları, GIF, ses ayırma, "WhatsApp MP4" iki-geçişli veya CRF+bit-hızı kontrollü H.264/AAC sıkıştırma).
  - `mesh3d.py`: `trimesh` (OBJ, STL, GLB, GLTF, PLY, DAE, 3MF).
- `caki/worker.py`: `QThreadPool` tabanlı arka plan görev yöneticisi; ilerleme ve tamamlanma/hata bildirimleri (sistem tepsisi toast bildirimi).

### Benim Yaptığım Varsayılan Çağrılar (Kullanıcı İsterse Değiştirebilir)
- **Varsayılan kısayol ve odak güvenliği:** Varsayılan kısayol `Alt + Q` (Ayarlar'dan değiştirilebilir) **yalnızca Windows Explorer veya Masaüstü aktif pencereyken** (`CabinetWClass` / `Progman` / `WorkerW`) tetiklenir — böylece 3ds Max (Isolate Selection), AutoCAD, Revit veya Photoshop içindeki kısayolları asla bozmaz.
- **8'den fazla hedef format:** Çarkta en sık kullanılan 7 hedef dilim görünür; 8. dilim olan **"Diğer..."** imlecin yanında küçük, aranabilir bir hızlı liste açar (Ayarlar'dan favori dilimler değiştirilebilir).
- **Çok çıktılı işlemler (ör. 30 sayfalık PDF → PNG/ayrı PDF):** Masaüstünü veya klasörü kirletmemek için çıktılar orijinal dosyanın yanında `<dosya_adı>_sayfalar/` alt klasörüne yazılır; "Klasörde Aç" ve otomatik pano kopyalama bu klasörü/dosyayı hedefler.
- **Sağ tık entegrasyonu:** Yönetici izni gerektirmeyen `HKCU` (mevcut kullanıcı) kayıt defteri anahtarı kullanılır (Windows 11'de "Diğer seçenekleri göster" altında).
- **Çoklu seçimde sağ tık:** Windows'un birden fazla seçili dosyada her dosya için ayrı süreç başlatma davranışını tek çarkta toplamak için 150 ms'lik bir IPC toplama penceresi (debounce) kullanılır.
- **Karışık dosya türü seçimi:** Birden fazla farklı türde dosya seçilirse (ör. 1 PDF + 2 JPG), çark yalnızca ortak geçerli işlemleri (ör. `Tek PDF Yap`) gösterir; ortak işlem yoksa kısa bir bilgi mesajı verir.
- **WhatsApp MP4 hedefi:** Maksimum 1080p (gerekirse 720p), H.264 (`yuv420p`) + AAC, ~15 MB veya orijinal uzunluğa göre WhatsApp uyumlu bit hızı.
- **PDF Sıkıştırma hedefi:** Görselleri 150 DPI JPEG'e yeniden örnekleyip gereksiz nesneleri temizleyen "Dengeli (Mail/WhatsApp)" preset'i.
- **Arayüz dili:** Türkçe.

### Builder'a Bırakılanlar
- Çarkın kesin renk paleti, ikonografi, animasyon süresi (hızlı ve modern karanlık tema önerilir).
- Ayarlar dosyasının formatı ve konumu (`%APPDATA%\Caki\config.json` önerilir).
- Birim ve entegrasyon testlerinin organizasyonu (ör. `pytest` ile her dönüştürücü için gerçek örnek dosyalarla test).
- PyInstaller paketleme betiği ve ikon üretimi.
