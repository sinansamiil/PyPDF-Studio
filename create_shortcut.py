"""
PyPDF Studio - Masaüstü Kısayolu ve İkon Oluşturucu
Bu betik modern bir uygulama ikonu (assets/pypdf_studio.ico) üretir
ve kullanıcının Windows Masaüstüne konsol penceresiz doğrudan çalışan
'PyPDF Studio.lnk' kısayolunu ekler.
"""

import os
import sys
import subprocess
import winreg
from PIL import Image, ImageDraw, ImageFont


def get_base_dir() -> str:
    """Proje kök dizinini döndürür."""
    return os.path.dirname(os.path.abspath(__file__))


def generate_app_icon(output_path: str = None) -> str:
    """
    Pillow kullanarak profesyonel, modern, kırmızı-antrasit tonlarında
    bir PDF uygulama ikonu üretir ve çoklu çözünürlüklü .ico dosyası olarak kaydeder.
    """
    if output_path is None:
        assets_dir = os.path.join(get_base_dir(), "assets")
        os.makedirs(assets_dir, exist_ok=True)
        output_path = os.path.join(assets_dir, "pypdf_studio.ico")
    else:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    icon_images = []

    for size in sizes:
        w, h = size
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Ölçek faktörü
        s = w / 256.0

        # Gölge katmanı (hafif yarı saydam)
        shadow_rect = [18 * s, 22 * s, 238 * s, 246 * s]
        draw.rounded_rectangle(shadow_rect, radius=int(22 * s), fill=(0, 0, 0, 50))

        # Ana Kart Gövdesi (Antrasit / Derin Koyu Gri)
        main_rect = [20 * s, 16 * s, 236 * s, 236 * s]
        draw.rounded_rectangle(main_rect, radius=int(22 * s), fill=(30, 34, 42, 255))

        # Katlanan sağ üst köşe (Modern PDF belgesi hissi)
        fold_size = 46 * s
        right = 236 * s
        top = 16 * s

        # Sol ve alt köşeleri yuvarlak, üst katlanan kısmı kesik yapalım
        # Kırmızı PDF Başlık / Vurgu Şeridi (Canlı Kırmızı Degrade Hissi)
        banner_rect = [20 * s, 65 * s, 236 * s, 165 * s]
        draw.rectangle(banner_rect, fill=(229, 57, 53, 255))

        # Üst ve alt ince parlak vurgu çizgileri
        draw.line([(20 * s, 65 * s), (236 * s, 65 * s)], fill=(255, 100, 90, 200), width=max(1, int(2 * s)))
        draw.line([(20 * s, 165 * s), (236 * s, 165 * s)], fill=(180, 20, 20, 255), width=max(1, int(2 * s)))

        # Sağ üst katlanan köşe üçgeni
        fold_poly = [(right - fold_size, top), (right, top + fold_size), (right - fold_size, top + fold_size)]
        draw.polygon(fold_poly, fill=(229, 57, 53, 255))
        # Katlanma gölgesi
        draw.polygon([(right - fold_size, top), (right, top + fold_size), (right - fold_size - 4 * s, top + fold_size + 4 * s)], fill=(15, 18, 24, 120))

        # Belge içi dekoratif çizgiler (üstte açık renkli)
        draw.rounded_rectangle([42 * s, 36 * s, 160 * s, 44 * s], radius=int(3 * s), fill=(100, 115, 130, 255))

        # "PDF" Metni veya Grafiksel PDF Sembolü
        if w >= 48:
            try:
                # Sistem fontu varsa kullanalım
                font = ImageFont.truetype("arialbd.ttf", int(58 * s))
            except Exception:
                try:
                    font = ImageFont.truetype("tahoma.ttf", int(58 * s))
                except Exception:
                    font = ImageFont.load_default()

            # "PDF" yazısı
            text = "PDF"
            bbox = draw.textbbox((0, 0), text, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            tx = (w - tw) / 2
            ty = 115 * s - th / 2 - (bbox[1] / 2)
            draw.text((tx, ty), text, font=font, fill=(255, 255, 255, 255))
        else:
            # Küçük boyutlarda (32x32, 16x16) pikseller net olsun diye beyaz kalın harf çubuğu
            draw.rectangle([45 * s, 95 * s, 211 * s, 135 * s], fill=(255, 255, 255, 255))

        # Alt belge çizgileri (3 adet modern satır)
        draw.rounded_rectangle([42 * s, 185 * s, 214 * s, 193 * s], radius=int(3 * s), fill=(70, 80, 95, 255))
        draw.rounded_rectangle([42 * s, 203 * s, 180 * s, 211 * s], radius=int(3 * s), fill=(70, 80, 95, 255))
        draw.rounded_rectangle([42 * s, 221 * s, 130 * s, 227 * s], radius=int(2 * s), fill=(229, 57, 53, 200))

        # Dış sınır çizgisi (antrasit ince çerçeve)
        draw.rounded_rectangle(main_rect, radius=int(22 * s), outline=(55, 65, 80, 255), width=max(1, int(2 * s)))

        icon_images.append(img)

    # Çok katmanlı ICO dosyası olarak kaydet
    icon_images[0].save(
        output_path,
        format="ICO",
        sizes=[(img.width, img.height) for img in icon_images],
        append_images=icon_images[1:],
    )
    return output_path


def find_desktop_path() -> str:
    """
    Windows Registry ve Kullanıcı Profili üzerinden doğru Masaüstü dizinini
    (OneDrive masaüstü yönlendirmeleri dahil) tespit eder.
    """
    desktop = None

    # 1. Yöntem: Windows Registry User Shell Folders
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
        )
        desktop_reg, _ = winreg.QueryValueEx(key, "Desktop")
        winreg.CloseKey(key)
        # %USERPROFILE% gibi ortam değişkenlerini genişlet
        expanded = os.path.expandvars(desktop_reg)
        if os.path.isdir(expanded):
            desktop = expanded
    except Exception:
        pass

    # 2. Yöntem: OneDrive Masaüstü kontrolü
    if not desktop or not os.path.isdir(desktop):
        user_home = os.path.expanduser("~")
        onedrive_desktop = os.path.join(user_home, "OneDrive", "Desktop")
        onedrive_desktop_tr = os.path.join(user_home, "OneDrive", "Masaüstü")
        standard_desktop = os.path.join(user_home, "Desktop")
        standard_desktop_tr = os.path.join(user_home, "Masaüstü")

        for cand in [onedrive_desktop, onedrive_desktop_tr, standard_desktop, standard_desktop_tr]:
            if os.path.isdir(cand):
                desktop = cand
                break

    if not desktop:
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")

    return desktop


def find_pythonw_executable() -> str:
    """
    Arka planda konsol/CMD penceresi açılmaması için pythonw.exe yolunu tespit eder.
    """
    base_exe = sys.executable
    exe_dir = os.path.dirname(base_exe)

    candidates = [
        os.path.join(exe_dir, "pythonw.exe"),
        os.path.join(exe_dir, "Scripts", "pythonw.exe"),
        os.path.join(os.path.dirname(exe_dir), "pythonw.exe"),
    ]

    for cand in candidates:
        if os.path.isfile(cand):
            return cand

    # Bulunamazsa fallback olarak sys.executable
    return base_exe


def create_desktop_shortcut() -> dict:
    """
    Kullanıcının masaüstüne 'PyPDF Studio.lnk' kısayolunu oluşturur.
    Geriye işlem sonucu ve detaylarını içeren sözlük döndürür.
    """
    base_dir = get_base_dir()
    main_py = os.path.join(base_dir, "main.py")
    icon_path = os.path.join(base_dir, "assets", "pypdf_studio.ico")

    # İkon yoksa oluştur
    if not os.path.isfile(icon_path):
        generate_app_icon(icon_path)

    desktop_dir = find_desktop_path()
    shortcut_path = os.path.join(desktop_dir, "PyPDF Studio.lnk")
    pythonw_exe = find_pythonw_executable()

    # Yöntem 1: WScript.Shell via win32com
    shortcut_created = False
    error_msg = None

    try:
        import win32com.client
        shell = win32com.client.Dispatch("WScript.Shell")
        shortcut = shell.CreateShortCut(shortcut_path)
        shortcut.TargetPath = pythonw_exe
        shortcut.Arguments = f'"{main_py}"'
        shortcut.WorkingDirectory = base_dir
        shortcut.IconLocation = f"{icon_path},0"
        shortcut.Description = "PyPDF Studio - Yerel PDF İsviçre Çakısı"
        shortcut.Save()
        shortcut_created = True
    except Exception as e:
        error_msg = str(e)

    # Yöntem 2 Fallback: PowerShell WScript.Shell
    if not shortcut_created:
        try:
            ps_script = f"""
            $WshShell = New-Object -ComObject WScript.Shell
            $Shortcut = $WshShell.CreateShortcut('{shortcut_path}')
            $Shortcut.TargetPath = '{pythonw_exe}'
            $Shortcut.Arguments = '"{main_py}"'
            $Shortcut.WorkingDirectory = '{base_dir}'
            $Shortcut.IconLocation = '{icon_path},0'
            $Shortcut.Description = 'PyPDF Studio - Yerel PDF İsviçre Çakısı'
            $Shortcut.Save()
            """
            result = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=10
            )
            if result.returncode == 0 and os.path.isfile(shortcut_path):
                shortcut_created = True
            else:
                error_msg = result.stderr or "PowerShell shortcut creation failed"
        except Exception as e2:
            error_msg = str(e2)

    return {
        "success": shortcut_created,
        "shortcut_path": shortcut_path,
        "target": pythonw_exe,
        "arguments": f'"{main_py}"',
        "working_dir": base_dir,
        "icon": icon_path,
        "error": error_msg
    }


if __name__ == "__main__":
    print("=" * 60)
    print("PyPDF Studio - İkon ve Masaüstü Kısayolu Kurulumu")
    print("=" * 60)

    # 1. İkon üret
    icon_file = os.path.join(get_base_dir(), "assets", "pypdf_studio.ico")
    print(f"[*] Uygulama ikonu oluşturuluyor: {icon_file}")
    generate_app_icon(icon_file)
    if os.path.isfile(icon_file):
        print(f"[+] İkon başarıyla oluşturuldu ({os.path.getsize(icon_file):,} bayt).")
    else:
        print("[-] İkon oluşturulamadı!")

    # 2. Kısayol oluştur
    print("[*] Masaüstü kısayolu oluşturuluyor...")
    res = create_desktop_shortcut()
    if res["success"]:
        print(f"[+] Başarılı! Masaüstü kısayolu hazır:")
        print(f"    Konum: {res['shortcut_path']}")
        print(f"    Hedef: {res['target']} {res['arguments']}")
        print(f"    Çalışma Dizini: {res['working_dir']}")
        print(f"    İkon: {res['icon']}")
    else:
        print(f"[-] Kısayol oluşturulamadı! Hata: {res['error']}")
    print("=" * 60)
