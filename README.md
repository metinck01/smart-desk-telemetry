# Smart Desk Telemetry

Arduino Uno üzerinden toplanan masa ve odak verilerini seri haberleşme ile okuyup Prometheus formatında dışa aktaran ve koyu temalı canlı web arayüzünde görselleştiren gerçek zamanlı telemetri sistemi.

## Özellikler

- **Gerçek Zamanlı Sensör İzleme:** Mesafe (HC-SR04), oda sıcaklığı (LM35) ve ortam ışığı (LDR) değerlerinin anlık takibi.
- **Odak ve Varlık Durumu:** Ultrasonik sensör üzerinden masa başında varlık algılama (`desk_user_present`), fiziksel butonlarla oturum (`desk_session_active`) ve derin odak modu (`desk_focus_mode`) kontrolü.
- **Hedef Süre Ayarı:** Potansiyometre üzerinden 15–90 dakika arası odak süresi belirleme (`desk_target_minutes`).
- **Bağlantı Kopması Algılama:** `exporter.py` üzerindeki `/status` ucu ve 3 saniyelik veri zaman aşımı kontrolü sayesinde Arduino USB bağlantısı kesildiğinde arayüzde anlık uyarı gösterimi.
- **Simülasyon (Mock) Modu:** Fiziksel donanım bağlı değilken `--mock` bayrağıyla test verisi üretebilme.
- **Sinyal Stabilizasyonu:** Analog okumalarda ADC kanal geçişinden kaynaklanan parazitleri azaltmak için ön okuma (*dummy read*) ve çoklu örnek ortalaması.

## Donanım Bileşenleri ve Pin Bağlantıları

| Bileşen | Görev | Arduino Pini |
| :--- | :--- | :--- |
| HC-SR04 (Trig / Echo) | Kullanıcı mesafesi ve masa varlığı | `D9` / `D10` |
| LDR | Ortam ışığı seviyesi (`0–1023`) | `A0` |
| Potansiyometre | Hedef odak süresi (`15–90 dk`) | `A1` |
| LM35 | Oda sıcaklığı (`°C`) | `A2` |
| Buton 1 | Odak oturumu başlat / durdur | `D2` (`INPUT_PULLUP`) |
| Buton 2 | Derin odak modu aç / kapat | `D3` (`INPUT_PULLUP`) |
| Buzzer | Buton etkileşim sesli geri bildirimi | `D8` |

## Mimari ve Uç Noktalar

1. **Arduino (`desk_telemetry.ino`):** Sensör ve buton verilerini 1 saniye aralıklarla JSON formatında seri porta (`9600 baud`) gönderir.
2. **Python Exporter (`exporter.py`):** Seri portu dinler, verileri `prometheus_client` metriklerine işler ve yerleşik HTTP sunucusu üzerinden sunar:
   - `GET /` veya `/index.html` — Canlı web kontrol paneli
   - `GET /metrics` — Prometheus uyumlu metrik çıktısı
   - `GET /status` — Seri bağlantı ve veri güncellik (`stale`) durumu

## Kurulum ve Çalıştırma

### 1. Arduino Kodu
`desk_telemetry.ino` dosyasını Arduino IDE ile derleyip Arduino Uno kartına yükleyin.

### 2. Python Bağımlılıkları
```bash
pip install pyserial prometheus-client
