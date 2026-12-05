# Çakı

**Çakı**, Windows için CopyQ mantığında arka planda çalışan, **%100 çevrimdışı** ve **çark menülü (radial wheel)** hızlı dosya dönüştürücüsüdür. Özellikle mimarların günlük iş akışları (DXF ↔ DWG, DWG sürüm düşürme, fotoğraf → PSD, ağır pafta PDF ve walkthrough video sıkıştırma, 3D mesh dönüşümü) düşünülerek tasarlanmıştır.

## İndir ve Kur (Windows — Python Gerekmez)

1. **[Son Sürümü İndir (Caki-v0.2.0-Windows.zip)](https://github.com/lecter-c/caki/releases/latest)**
2. İndirdiğin `.zip` dosyasını bir klasöre çıkar.
3. **`Caki-Kur.bat`** dosyasına çift tıkla *(uygulamayı kurar, Başlat Menüsü ve sağ tık menüsünü ekler ve Çakı'yı başlatır)*.
   - İstersen kurulum yapmadan doğrudan **`Caki\Caki.exe`** dosyasına çift tıklayarak taşınabilir (portable) olarak da kullanabilirsin.
   - Kaldırmak istersen **`Caki-Kaldir.bat`** dosyasına çift tıklaman yeterli.

> **Not:** Windows SmartScreen ilk çalıştırmada imzasız uygulama uyarısı gösterirse **"Ek bilgi" → "Yine de çalıştır"** seçeneğini kullanabilirsin.

## Özellikler

- **Hibrit Çark Menü (`Alt + Q`):** Windows Explorer veya Masaüstü aktifken kısa basınca tıkla-seç, basılı tutup fareyi dilime kaydırıp bırakınca anında dönüşüm (AutoCAD / 3ds Max / Photoshop açıkken kısayolları asla bozmaz).
- **Sağ Tık Entegrasyonu:** Herhangi bir dosyaya sağ tıklayıp **Çakı ile Dönüştür** ile açılır *(Windows 11'de "Diğer seçenekleri göster" / `Shift + Sağ Tık`)*.
- **5 Dönüştürme Kategorisi:**
  - **CAD:** DXF ↔ DWG, DWG 2013/2010 sürüm düşürme (ODA File Converter), AutoCAD `accoreconsole.exe` ile CTB kalem kalınlığı ve Paper Space koruyarak PDF/PNG (AutoCAD yoksa `ezdxf` yedeği).
  - **Görsel & Photoshop:** JPG, PNG, WEBP, TIFF, BMP, HEIC, ICO ↔ **PSD**, ağır render sıkıştırma (`Küçült`), çoklu görsel → `Tek PDF`.
  - **PDF & Belge:** PDF sıkıştırma, sayfa ayırma / PNG-JPG (`<dosya>_sayfalar/` alt klasörüne), çoklu PDF/görsel → `Tek PDF Yap`, MD/HTML/TXT → PDF, Office → PDF (LibreOffice / Word).
  - **Video & Ses:** FFmpeg ile MP4, MOV, MKV, WEBM, AVI, GIF, MP3, WAV, FLAC, OGG, M4A ve **WhatsApp MP4** sıkıştırma.
  - **3D Mesh:** OBJ ↔ STL ↔ GLB/GLTF ↔ PLY ↔ DAE ↔ 3MF.
- **CopyQ Ruhu:** Sistem tepsisinde son 10 dönüşüm geçmişi (`Klasörde Aç` / `Panoya Kopyala`), isteğe bağlı otomatik pano kopyalama ve sürükle-bırak cebi.
- **%100 Çevrimdışı & Tahribatsız:** Dosyalar internete gönderilmez; çıktılar orijinal dosyanın yanına çakışma korumalı (`_1`, `_2`) kaydedilir.

## Harici Motorlar (İsteğe Bağlı)

Görsel/PSD, PDF, 3D Mesh ve DXF→PDF/SVG dönüşümleri **hiçbir ekstra kurulum olmadan** doğrudan çalışır. Aşağıdakiler için Çakı içindeki **Ayarlar → Harici Araçlar** ekranından tek tıkla kurulum/yol ayarı yapabilirsin:
- **FFmpeg** (Video/Ses ve WhatsApp MP4 için)
- **ODA File Converter** (ücretsiz — DXF ↔ DWG ve DWG sürüm düşürme için)
- **AutoCAD** (CTB kalem kalınlığı ve Paper Space pafta çıktısı için)
- **LibreOffice veya Microsoft Word** (Office → PDF için)

## Kaynak Koddan Çalıştırma (Geliştirici)

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -e ".[dev]"
.\.venv\Scripts\pythonw.exe -m caki
```

### Testler

```powershell
.\.venv\Scripts\pytest.exe -v
```

### Bağımsız `.exe` Derleme

```powershell
.\.venv\Scripts\pip.exe install pyinstaller
.\.venv\Scripts\pyinstaller.exe --noconfirm --clean caki.spec
```
