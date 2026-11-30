"""
Siber Gözcü: Hacker Oyunu MCP Sunucusu
İnternet Programcılığı dersi ödevi - Muhammed Berkin Tanas

Claude bu sunucuya bağlanınca oyunun anlatıcısı olur. Oyuncu sahte (simüle)
bir terminalde komut yazarak görevleri çözer. Gerçek hiçbir sisteme
dokunulmaz; her şey bu dosyadaki kurgusal verilerden ibarettir.
"""

import base64
import os
import shlex
import time

from mcp.server.mcpserver import MCPServer

mcp = MCPServer(
    name="siber-gozcu",
    title="Siber Gözcü - Hacker Oyunu",
    instructions=(
        "Bu sunucu Türkçe, eğitim amaçlı bir siber güvenlik oyunudur (CTF). "
        "Sen oyunun anlatıcısısın: gerilimli ama eğlenceli bir hacker filmi "
        "havasında anlat. Oyuncu yeni ise önce oyuncu adını sor ve yeni_oyun "
        "aracını çağır. Oyuncunun yazdığı komutları komut_calistir ile çalıştır, "
        "çıktıyı terminal bloğu içinde göster. Cevabı oyuncuya doğrudan söyleme; "
        "takılırsa ipucu aracını öner. Tüm sistemler kurgusaldır."
    ),
    version="1.0.0",
)

# ---------------------------------------------------------------------------
# Görevler (seviyeler)
# ---------------------------------------------------------------------------

GOREVLER = [
    {
        "baslik": "Görev 1: Unutulmuş Yorum",
        "hedef": "10.0.0.5",
        "brifing": (
            "KaraBulut Holding'in web sunucusu 10.0.0.5 adresinde. Geliştiriciler "
            "aceleyle siteyi yayına almış. Sızma testi yapman için yetki verildi. "
            "İçeri gir ve bayrak.txt dosyasını oku."
        ),
        "bayrak": "FLAG{yorumlari_temizle}",
        "ipuclari": [
            "Önce hedefte hangi portların açık olduğuna bak: nmap 10.0.0.5",
            "80 portu açıksa bir web sitesi vardır. Sayfanın kaynağına bak: curl 10.0.0.5",
            "Sayfadaki şifre base64 ile kodlanmış. Çöz: base64 -d <metin>",
            "Çözdüğün şifreyle bağlan: ssh admin@10.0.0.5 <şifre>  sonra: cat bayrak.txt",
        ],
        "ders": (
            "HTML yorumları tarayıcıda görünmez ama kaynak kodda herkes okuyabilir. "
            "Base64 bir şifreleme DEĞİL, sadece kodlamadır. Şifreleri asla koda "
            "veya sayfaya yazma."
        ),
    },
    {
        "baslik": "Görev 2: Kapısı Açık Depo",
        "hedef": "10.0.0.12",
        "brifing": (
            "Şirketin dosya sunucusu 10.0.0.12. Sistem yöneticisi 'kimse bilmez' "
            "diyerek bazı ayarları açık bırakmış olabilir. Bayrağı bul."
        ),
        "bayrak": "FLAG{anonim_ftp_kapat}",
        "ipuclari": [
            "Yine portlara bak: nmap 10.0.0.12",
            "21 numaralı port FTP'dir. Bazı FTP sunucuları şifresiz 'anonymous' girişe izin verir: ftp 10.0.0.12",
            "Bağlandıktan sonra dosyaları listele (ls) ve oku (cat <dosya>).",
            "Gizli klasörler nokta ile başlar. Hepsini görmek için: ls -a",
        ],
        "ders": (
            "Anonim FTP girişi kapatılmalı, FTP yerine şifreli SFTP kullanılmalı. "
            "Dosyayı gizli klasöre koymak onu korumaz: buna 'gizlilik yoluyla "
            "güvenlik' denir ve işe yaramaz."
        ),
    },
    {
        "baslik": "Görev 3: Sezar'ın Mesajı",
        "hedef": "10.0.0.20",
        "brifing": (
            "Bir çalışanın bilgisayarına (10.0.0.20) erişimin var, şifre: kahve123. "
            "Rakip firmaya gizli bir mesaj gönderdiğinden şüpheleniliyor. "
            "Mesajı çöz, bayrağı bul."
        ),
        "bayrak": "FLAG{sezar_cok_eski}",
        "ipuclari": [
            "Bağlan: ssh calisan@10.0.0.20 kahve123  sonra: ls",
            "mesaj.txt dosyasını oku. Harfler kaydırılmış gibi duruyor.",
            "notlar.txt içinde kaydırma sayısıyla ilgili bir ipucu var.",
            "Çözmek için: sezar <metin> <kaydırma>   örnek: sezar \"KHOOR\" 3",
        ],
        "ders": (
            "Sezar şifresi 2000 yıllık bir yöntemdir ve sadece 25 ihtimal "
            "denenerek kırılır. Gerçek hayatta AES gibi modern şifreleme kullan."
        ),
    },
]

# Görev 1 verileri
G1_SIFRE = "sup3rgizli"
G1_KODLU = base64.b64encode(G1_SIFRE.encode()).decode()

# Görev 3 verileri
def sezar(metin: str, kaydir: int) -> str:
    sonuc = []
    for h in metin:
        if "A" <= h <= "Z":
            sonuc.append(chr((ord(h) - 65 + kaydir) % 26 + 65))
        elif "a" <= h <= "z":
            sonuc.append(chr((ord(h) - 97 + kaydir) % 26 + 97))
        else:
            sonuc.append(h)
    return "".join(sonuc)

G3_ACIK = "BAYRAK: FLAG{sezar_cok_eski}"
G3_KAPALI = sezar(G3_ACIK, 7)

# ---------------------------------------------------------------------------
# Oyuncu durumu (bellekte tutulur, sunucu yeniden başlarsa sıfırlanır)
# ---------------------------------------------------------------------------

OYUNCULAR: dict[str, dict] = {}


def oyuncu_getir(ad: str) -> dict | None:
    return OYUNCULAR.get(ad.strip().lower())


YENIDEN_BASLADI = ("⚠️ Sunucu bir süre kullanılmadığı için uykuya geçmiş ve kayıtlar sıfırlanmış. "
                   "Oyununu senin için Görev 1'den yeniden başlattım.\n\n")


def oyuncu_hazirla(ad: str) -> tuple[dict | None, str]:
    """Oyuncuyu getirir; yoksa (ör. sunucu uyuyup uyandıysa) otomatik yeni oyun açar."""
    if not ad.strip():
        return None, "Bir oyuncu adı gerekli."
    d = oyuncu_getir(ad)
    if d:
        return d, ""
    d = yeni_durum(ad)
    OYUNCULAR[ad.strip().lower()] = d
    return d, YENIDEN_BASLADI + gorev_metni(d) + "\n\n"


def yeni_durum(ad: str) -> dict:
    return {
        "ad": ad.strip(),
        "seviye": 0,
        "puan": 0,
        "ipucu": 0,          # bu görevde kaç ipucu alındı
        "baglanti": None,    # None, "ssh" veya "ftp"
        "bitti": False,
        "baslangic": time.time(),
    }


def istem(d: dict) -> str:
    g = GOREVLER[d["seviye"]]
    if d["baglanti"] == "ssh":
        kullanici = "admin" if d["seviye"] == 0 else "calisan"
        return f"{kullanici}@{g['hedef']}:~$"
    if d["baglanti"] == "ftp":
        return "ftp>"
    return f"{d['ad']}@gozcu:~$"


YARDIM = """Kullanılabilir komutlar:
  nmap <ip>                 Açık portları tara
  curl <ip>                 Web sayfasının kaynağını getir
  base64 -d <metin>         Base64 çöz
  ssh <kullanici>@<ip> <şifre>   SSH ile bağlan
  ftp <ip>                  FTP ile bağlan (anonim)
  ls [-a]                   Dosyaları listele
  cat <dosya>               Dosya oku
  sezar <metin> <kaydırma>  Sezar şifresini çöz
  whoami                    Kim olduğunu göster
  exit                      Bağlantıdan çık
  help                      Bu yardımı göster"""


# ---------------------------------------------------------------------------
# Sahte terminal
# ---------------------------------------------------------------------------

def terminal(d: dict, satir: str) -> str:
    try:
        parca = shlex.split(satir)
    except ValueError:
        return "bash: tırnak işaretleri kapanmamış"
    if not parca:
        return ""
    komut, arg = parca[0].lower(), parca[1:]
    s = d["seviye"]
    hedef = GOREVLER[s]["hedef"]

    if komut == "help":
        return YARDIM
    if komut == "whoami":
        return {"ssh": "admin" if s == 0 else "calisan", "ftp": "anonymous"}.get(d["baglanti"], d["ad"])
    if komut in ("exit", "quit", "logout", "bye"):
        if d["baglanti"]:
            d["baglanti"] = None
            return "Bağlantı kapatıldı."
        return "Zaten kendi makinendesin."
    if komut == "clear":
        return ""

    # --- Ağ komutları (sadece kendi makinedeyken) ---
    if komut == "nmap":
        if not arg:
            return "Kullanım: nmap <ip>"
        ip = arg[-1]
        portlar = {
            "10.0.0.5": "22/tcp   open  ssh\n80/tcp   open  http",
            "10.0.0.12": "21/tcp   open  ftp\n443/tcp  closed https",
            "10.0.0.20": "22/tcp   open  ssh",
        }
        if ip not in portlar:
            return f"Nmap: {ip} yanıt vermiyor (host down). Hedef: {hedef}"
        return (f"Starting Nmap 7.94 ( https://nmap.org )\nNmap scan report for {ip}\n"
                f"PORT     STATE  SERVICE\n{portlar[ip]}\n\nNmap done: 1 IP address scanned")

    if komut == "curl":
        if not arg:
            return "Kullanım: curl <ip>"
        ip = arg[-1].replace("http://", "").replace("https://", "").strip("/")
        if ip == "10.0.0.5":
            return ("<html>\n<head><title>KaraBulut Holding</title></head>\n<body>\n"
                    "  <h1>Hoş geldiniz!</h1>\n  <p>Site yapım aşamasındadır.</p>\n"
                    f"  <!-- TODO: sil! admin yedek sifre: {G1_KODLU} -->\n</body>\n</html>")
        return f"curl: (7) {ip} adresine bağlanılamadı"

    if komut == "base64":
        if len(arg) < 2 or arg[0] != "-d":
            return "Kullanım: base64 -d <metin>"
        try:
            return base64.b64decode(arg[1]).decode()
        except Exception:
            return "base64: geçersiz girdi"

    if komut == "sezar":
        if len(arg) < 2:
            return 'Kullanım: sezar "<metin>" <kaydırma>   (geri çözmek için negatif de yazabilirsin)'
        try:
            k = int(arg[-1])
        except ValueError:
            return "Kaydırma bir sayı olmalı."
        return sezar(" ".join(arg[:-1]), -k)

    if komut == "ssh":
        if d["baglanti"]:
            return "Önce mevcut bağlantıdan çık (exit)."
        if not arg or "@" not in arg[0]:
            return "Kullanım: ssh <kullanici>@<ip> <şifre>"
        kullanici, ip = arg[0].split("@", 1)
        sifre = arg[1] if len(arg) > 1 else ""
        dogru = {("admin", "10.0.0.5"): G1_SIFRE, ("calisan", "10.0.0.20"): "kahve123"}
        if ip not in ("10.0.0.5", "10.0.0.12", "10.0.0.20"):
            return f"ssh: {ip}: bağlantı zaman aşımına uğradı"
        if ip == "10.0.0.12":
            return "ssh: connect to host 10.0.0.12 port 22: Connection refused"
        if ip != hedef:
            return f"Bu makine şu anki görevin değil. Hedef: {hedef}"
        if not sifre:
            return f"{kullanici}@{ip}'s password: (şifreyi komutun sonuna yaz: ssh {kullanici}@{ip} <şifre>)"
        if dogru.get((kullanici, ip)) != sifre:
            return "Permission denied, please try again."
        d["baglanti"] = "ssh"
        return f"Welcome to Ubuntu 22.04 LTS\nLast login: Mon Nov 30 03:14:07 2026\nBağlandın: {kullanici}@{ip}"

    if komut == "ftp":
        if d["baglanti"]:
            return "Önce mevcut bağlantıdan çık (exit)."
        ip = arg[0] if arg else ""
        if ip != "10.0.0.12":
            return f"ftp: {ip or '?'}: bağlanılamadı"
        if hedef != ip:
            return f"Bu makine şu anki görevin değil. Hedef: {hedef}"
        d["baglanti"] = "ftp"
        return ("Connected to 10.0.0.12.\n220 KaraBulut FTP Server\nName: anonymous\n"
                "331 Guest login ok\n230 Login successful. (Anonim girişe izin verildi!)")

    # --- Dosya komutları (bağlıyken) ---
    if komut in ("ls", "dir", "cat", "get", "cd"):
        dosyalar = dosya_sistemi(d)
        if dosyalar is None:
            return "Kendi makinende ilginç bir şey yok. Hedefe bağlanmalısın."
        if komut in ("ls", "dir"):
            hepsi = "-a" in arg or "-la" in arg or "-al" in arg
            return "  ".join(ad for ad in dosyalar if hepsi or not ad.startswith(".")) or "(boş)"
        if komut == "cd":
            return "Bu oyunda klasöre girmene gerek yok, yolu doğrudan yaz: cat .klasor/dosya"
        if not arg:
            return f"Kullanım: {komut} <dosya>"
        icerik = dosyalar.get(arg[0]) or dosyalar.get(arg[0].removeprefix("./"))
        if icerik is None:
            return f"{komut}: {arg[0]}: Böyle bir dosya yok"
        return icerik

    return f"bash: {komut}: komut bulunamadı (help yaz)"


def dosya_sistemi(d: dict) -> dict | None:
    s, b = d["seviye"], d["baglanti"]
    if s == 0 and b == "ssh":
        return {"bayrak.txt": f"Tebrikler! {GOREVLER[0]['bayrak']}", "notlar.txt": "Siteyi yarın düzeltirim. -Admin"}
    if s == 1 and b == "ftp":
        return {
            "duyuru.txt": "Personel servis saatleri değişti.",
            ".yedek": "(klasör)",
            ".yedek/bayrak.txt": f"Burayı kimse bulamaz :) {GOREVLER[1]['bayrak']}",
        }
    if s == 2 and b == "ssh":
        return {
            "mesaj.txt": G3_KAPALI,
            "notlar.txt": "Sezar gibi düşün. Haftanın kaç günü varsa o kadar kaydır.",
        }
    return None


def gorev_metni(d: dict) -> str:
    g = GOREVLER[d["seviye"]]
    return (f"🎯 {g['baslik']}\nHedef: {g['hedef']}\n\n{g['brifing']}\n\n"
            f"Bayrağı bulunca bayrak_gonder aracıyla gönder. Komutlar için: help")


# ---------------------------------------------------------------------------
# MCP araçları
# ---------------------------------------------------------------------------

@mcp.tool()
def yeni_oyun(oyuncu_adi: str) -> str:
    """Yeni bir hacker oyunu başlatır (veya aynı adla oyunu sıfırlar).
    Oyuncu adını al, oyunun ilk görevini ve brifingini döndürür."""
    if not oyuncu_adi.strip():
        return "Bir oyuncu adı gerekli."
    d = yeni_durum(oyuncu_adi)
    OYUNCULAR[oyuncu_adi.strip().lower()] = d
    return (f"🕶️ Siber Gözcü sistemine hoş geldin, {d['ad']}.\n"
            f"Sen yetkili bir sızma testi uzmanısın. {len(GOREVLER)} görev seni bekliyor.\n\n"
            + gorev_metni(d))


@mcp.tool()
def komut_calistir(oyuncu_adi: str, komut: str) -> str:
    """Oyuncunun sahte terminalinde bir komut çalıştırır ve çıktısını döndürür.
    Örnek komutlar: help, nmap 10.0.0.5, curl 10.0.0.5, ls, cat dosya.txt.
    Bu tamamen simülasyondur, gerçek bir sisteme bağlanmaz."""
    d, not_ = oyuncu_hazirla(oyuncu_adi)
    if d is None:
        return not_
    if d["bitti"]:
        return "Tüm görevleri bitirdin! Yeniden oynamak için yeni_oyun."
    onceki_istem = istem(d)
    cikti = terminal(d, komut)
    return not_ + f"{onceki_istem} {komut}\n{cikti}"


@mcp.tool()
def ipucu(oyuncu_adi: str) -> str:
    """Mevcut görev için sıradaki ipucunu verir. Her ipucu puanı biraz düşürür."""
    d, not_ = oyuncu_hazirla(oyuncu_adi)
    if d is None:
        return not_
    if d["bitti"]:
        return "Oyun bitti, ipucuna gerek yok!"
    liste = GOREVLER[d["seviye"]]["ipuclari"]
    i = min(d["ipucu"], len(liste) - 1)
    d["ipucu"] = min(d["ipucu"] + 1, len(liste))
    return not_ + f"💡 İpucu {i + 1}/{len(liste)}: {liste[i]}"


@mcp.tool()
def bayrak_gonder(oyuncu_adi: str, bayrak: str) -> str:
    """Bulunan bayrağı (FLAG{...}) kontrol eder. Doğruysa puan verir ve sonraki göreve geçer."""
    d, not_ = oyuncu_hazirla(oyuncu_adi)
    if d is None:
        return not_
    if d["bitti"]:
        return "Tüm görevleri zaten bitirdin!"
    g = GOREVLER[d["seviye"]]
    if bayrak.strip() != g["bayrak"]:
        return not_ + "❌ Yanlış bayrak. Tam olarak FLAG{...} şeklinde yazdığından emin ol."
    kazanilan = max(100 - d["ipucu"] * 20, 20)
    d["puan"] += kazanilan
    mesaj = f"✅ Doğru! +{kazanilan} puan (toplam {d['puan']}).\n📚 Ders: {g['ders']}\n\n"
    d["seviye"] += 1
    d["ipucu"] = 0
    d["baglanti"] = None
    if d["seviye"] >= len(GOREVLER):
        d["bitti"] = True
        sure = int(time.time() - d["baslangic"])
        return mesaj + (f"🏆 TÜM GÖREVLER TAMAM! Toplam puan: {d['puan']}, süre: {sure // 60} dk {sure % 60} sn.\n"
                        "KaraBulut Holding'e güvenlik raporunu teslim ettin. Harika iş!")
    return mesaj + gorev_metni(d)


@mcp.tool()
def durum(oyuncu_adi: str) -> str:
    """Oyuncunun şu anki görevini, puanını ve bağlantı durumunu gösterir."""
    d, not_ = oyuncu_hazirla(oyuncu_adi)
    if d is None:
        return not_
    if d["bitti"]:
        return f"{d['ad']}: tüm görevler bitti, puan {d['puan']}."
    if not_:
        return not_.rstrip()
    return (f"Oyuncu: {d['ad']} | Puan: {d['puan']} | Görev {d['seviye'] + 1}/{len(GOREVLER)}\n"
            f"Bağlantı: {d['baglanti'] or 'yok (kendi makinen)'}\n\n" + gorev_metni(d))


@mcp.tool()
def skor_tablosu() -> str:
    """Tüm oyuncuların puan sıralamasını gösterir."""
    if not OYUNCULAR:
        return "Henüz kimse oynamadı."
    sirali = sorted(OYUNCULAR.values(), key=lambda x: (-x["puan"], -x["seviye"]))
    satirlar = []
    for i, o in enumerate(sirali, 1):
        yer = "🏆" if o["bitti"] else "Görev " + str(o["seviye"] + 1)
        satirlar.append(f"{i}. {o['ad']:<15} {o['puan']:>4} puan  {yer}")
    return "🏁 SKOR TABLOSU\n" + "\n".join(satirlar)


@mcp.prompt()
def oyunu_baslat() -> str:
    """Claude'u oyunun anlatıcısı yapar ve oyunu başlatır."""
    return ("Siber Gözcü hacker oyununu oynamak istiyorum. Sen anlatıcı ol. "
            "Önce bana oyuncu adımı sor, sonra yeni_oyun ile başlat.")


ANA_SAYFA = """<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Siber Gözcü - Hacker Oyunu MCP Sunucusu</title>
<style>
body{margin:0;background:#0b0f0c;color:#c8f7d0;font-family:ui-monospace,Consolas,monospace;line-height:1.6}
main{max-width:760px;margin:0 auto;padding:40px 22px}
h1{color:#39ff6a;font-size:1.9em;margin:0 0 4px}
h2{color:#39ff6a;font-size:1.1em;margin-top:32px;border-bottom:1px solid #1f3a26;padding-bottom:4px}
.alt{color:#7fa889}
.durum{display:inline-block;background:#12301b;border:1px solid #2c6b3c;color:#39ff6a;padding:2px 10px;border-radius:4px;font-size:.9em}
code,.kutu{background:#121a14;border:1px solid #1f3a26;border-radius:4px}
code{padding:1px 6px;color:#fff}
.kutu{padding:12px 16px;display:block;word-break:break-all;color:#fff;margin:8px 0}
ol li,ul li{margin:4px 0}
table{border-collapse:collapse;width:100%}
td,th{border:1px solid #1f3a26;padding:6px 10px;text-align:left}
th{color:#39ff6a}
footer{margin-top:40px;color:#5d7d65;font-size:.85em}
a{color:#39ff6a}
</style></head><body><main>
<h1>🕶️ Siber Gözcü</h1>
<div class="alt">Türkçe, eğitim amaçlı hacker oyunu · Claude MCP sunucusu</div>
<p><span class="durum">● Sunucu çalışıyor</span></p>

<p>Bu adres bir <b>MCP (Model Context Protocol) sunucusudur</b>. Tarayıcıda oynanmaz;
Claude'a bağlanır ve Claude oyunun <b>anlatıcısı</b> olur. Oyuncu, sahte (simüle) bir terminalde
komut yazarak siber güvenlik görevlerini çözer. Gerçek hiçbir sisteme bağlanılmaz.</p>

<h2>Claude'a nasıl bağlanır?</h2>
<ol>
<li>Claude'da <b>Ayarlar → Connectors</b> bölümüne gir.</li>
<li><b>Custom connector ekle</b> de ve şu adresi yapıştır:
<span class="kutu">https://siber-gozcu.onrender.com/mcp</span></li>
<li>Yeni bir sohbette şunu yaz: <code>Siber Gözcü oyununu oynamak istiyorum</code></li>
</ol>

<h2>Görevler</h2>
<table>
<tr><th>#</th><th>Görev</th><th>Öğretilen konu</th></tr>
<tr><td>1</td><td>Unutulmuş Yorum</td><td>Port tarama, HTML kaynak kodu, Base64 şifreleme değildir</td></tr>
<tr><td>2</td><td>Kapısı Açık Depo</td><td>Anonim FTP, gizli klasörler koruma sağlamaz</td></tr>
<tr><td>3</td><td>Sezar'ın Mesajı</td><td>Klasik şifreleme ve neden zayıf olduğu</td></tr>
</table>

<h2>Araçlar (tools)</h2>
<ul>
<li><code>yeni_oyun</code> oyunu başlatır</li>
<li><code>komut_calistir</code> sahte terminalde komut çalıştırır (nmap, curl, ssh, ftp, ls, cat, base64, sezar)</li>
<li><code>ipucu</code> ipucu verir (puan düşürür)</li>
<li><code>bayrak_gonder</code> bulunan bayrağı kontrol eder</li>
<li><code>durum</code> ve <code>skor_tablosu</code></li>
</ul>

<footer>İnternet Programcılığı dersi ödevi · Muhammed Berkin Tanas ·
<a href="https://github.com/tanasmuhammed/siber-gozcu">Kaynak kod (GitHub)</a><br>
Not: Ücretsiz sunucu kullanılmadığında uykuya geçer; ilk açılış 30-50 saniye sürebilir.</footer>
</main></body></html>"""


@mcp.custom_route("/", methods=["GET", "HEAD"])
async def ana_sayfa(request):
    from starlette.responses import HTMLResponse
    return HTMLResponse(ANA_SAYFA)


if __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 8000)),
        stateless_http=True,
    )
