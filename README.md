# 🕶️ Siber Gözcü: Hacker Oyunu MCP Sunucusu

İnternet Programcılığı dersi ödevi: **Muhammed Berkin Tanas**

Claude'a bağlanan, Türkçe, eğitim amaçlı bir siber güvenlik oyunu (CTF). Claude anlatıcı olur. Oyuncu sahte bir terminalde komut yazarak görevleri çözer. **Gerçek hiçbir sisteme bağlanılmaz, her şey simülasyondur.**

## Görevler

| # | Görev | Öğretilen konu |
|---|-------|----------------|
| 1 | Unutulmuş Yorum | Port tarama, HTML kaynak kodu, Base64 şifreleme değildir |
| 2 | Kapısı Açık Depo | Anonim FTP, gizli dosyalar koruma sağlamaz |
| 3 | Sezar'ın Mesajı | Klasik şifreleme ve neden zayıf olduğu |

## Araçlar (tools)

- `yeni_oyun`: oyunu başlatır
- `komut_calistir`: sahte terminalde komut çalıştırır (nmap, curl, ssh, ftp, ls, cat, base64, sezar...)
- `ipucu`: ipucu verir (puan düşürür)
- `bayrak_gonder`: bulunan bayrağı kontrol eder
- `durum`: oyuncunun durumunu gösterir
- `skor_tablosu`: puan sıralaması

## Bilgisayarda çalıştırma

```
pip install -r requirements.txt
python server.py
```
Adres: `http://localhost:8000/mcp`

## Claude'a bağlama

Claude → Ayarlar → Connectors → Custom connector ekle → yayındaki link (`https://...onrender.com/mcp`)

Sonra Claude'a şunu yaz: **"Siber Gözcü oyununu oynamak istiyorum"**

## Teknik

Python, resmi `mcp` SDK (v2, `MCPServer`), Streamable HTTP. Render.com ücretsiz planda yayında.
