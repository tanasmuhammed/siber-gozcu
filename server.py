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
    d = oyuncu_getir(oyuncu_adi)
    if not d:
        return "Bu adla bir oyun yok. Önce yeni_oyun aracıyla başla."
    if d["bitti"]:
        return "Tüm görevleri bitirdin! Yeniden oynamak için yeni_oyun."
    onceki_istem = istem(d)
    cikti = terminal(d, komut)
    return f"{onceki_istem} {komut}\n{cikti}"


@mcp.tool()
def ipucu(oyuncu_adi: str) -> str:
    """Mevcut görev için sıradaki ipucunu verir. Her ipucu puanı biraz düşürür."""
    d = oyuncu_getir(oyuncu_adi)
    if not d:
        return "Bu adla bir oyun yok. Önce yeni_oyun aracıyla başla."
    if d["bitti"]:
        return "Oyun bitti, ipucuna gerek yok!"
    liste = GOREVLER[d["seviye"]]["ipuclari"]
    i = min(d["ipucu"], len(liste) - 1)
    d["ipucu"] = min(d["ipucu"] + 1, len(liste))
    return f"💡 İpucu {i + 1}/{len(liste)}: {liste[i]}"


@mcp.tool()
def bayrak_gonder(oyuncu_adi: str, bayrak: str) -> str:
    """Bulunan bayrağı (FLAG{...}) kontrol eder. Doğruysa puan verir ve sonraki göreve geçer."""
    d = oyuncu_getir(oyuncu_adi)
    if not d:
        return "Bu adla bir oyun yok. Önce yeni_oyun aracıyla başla."
    if d["bitti"]:
        return "Tüm görevleri zaten bitirdin!"
    g = GOREVLER[d["seviye"]]
    if bayrak.strip() != g["bayrak"]:
        return "❌ Yanlış bayrak. Tam olarak FLAG{...} şeklinde yazdığından emin ol."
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
    d = oyuncu_getir(oyuncu_adi)
    if not d:
        return "Bu adla bir oyun yok. Önce yeni_oyun aracıyla başla."
    if d["bitti"]:
        return f"{d['ad']}: tüm görevler bitti, puan {d['puan']}."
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


if __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 8000)),
        stateless_http=True,
    )
