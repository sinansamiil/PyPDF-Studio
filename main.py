"""
PyPDF Studio - Yerel PDF Yönetim ve Dönüştürme Masaüstü Uygulaması
Ana Pencere, Navigasyon Menüsü ve Uygulama Yaşam Döngüsü (main.py)
"""

import os
import sys
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk

try:
    from tkinterdnd2 import TkinterDnD
    HAS_DND = True
except Exception:
    HAS_DND = False

from create_shortcut import create_desktop_shortcut, get_base_dir
from ui_views import (
    MergeView,
    SplitExtractView,
    OrganizeView,
    PdfToImageView,
    ImagesToPdfView,
    ActionNotificationDialog
)


# CustomTkinter genel tema ve stil ayarları
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


class PyPDFStudioApp(ctk.CTk, TkinterDnD.DnDWrapper if HAS_DND else object):
    """PyPDF Studio Masaüstü Uygulaması Ana Penceresi."""

    def __init__(self):
        super().__init__()

        # TkinterDnD başlatma
        if HAS_DND:
            try:
                self.TkdndVersion = TkinterDnD._require(self)
            except Exception as e:
                print(f"TkinterDnD başlatılamadı, standart dosya seçiciler kullanılacak: {e}")

        # Pencere Yapılandırması
        self.title("PyPDF Studio - Yerel PDF İsviçre Çakısı")
        self.geometry("1120x720")
        self.minsize(980, 620)

        # Uygulama İkonu Yükleme
        base_dir = get_base_dir()
        icon_path = os.path.join(base_dir, "assets", "pypdf_studio.ico")
        if os.path.isfile(icon_path):
            try:
                self.iconbitmap(icon_path)
            except Exception:
                pass

        # Ekranın ortasında başlat
        self._center_window(1120, 720)

        # Düzen: Grid 1 satır, 2 sütun (Sol Sidebar: 240px, Sağ İçerik: genişler)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        self.current_view_name = None
        self.nav_buttons = {}
        self.views = {}

        self._build_sidebar()
        self._build_views()

        # Varsayılan sekme: PDF Birleştir
        self.show_view("merge")

    def _center_window(self, width: int, height: int):
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _build_sidebar(self):
        # Sol Menü Çubuğu
        self.sidebar = ctk.CTkFrame(self, width=250, corner_radius=0, fg_color=("gray92", "#13161C"))
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_rowconfigure(7, weight=1)  # Butonlar ile alt ayarlar arasını esnet

        # 1. Başlık & Logo Alanı
        brand_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand_frame.grid(row=0, column=0, padx=20, pady=(24, 20), sticky="ew")

        logo_badge = ctk.CTkLabel(
            brand_frame,
            text="PDF",
            width=46,
            height=32,
            corner_radius=8,
            fg_color="#EF4444",
            text_color="white",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        logo_badge.pack(side="left", padx=(0, 10))

        title_box = ctk.CTkFrame(brand_frame, fg_color="transparent")
        title_box.pack(side="left", fill="both")

        app_title = ctk.CTkLabel(
            title_box,
            text="PyPDF Studio",
            font=ctk.CTkFont(size=18, weight="bold"),
            anchor="w"
        )
        app_title.pack(anchor="w")

        app_sub = ctk.CTkLabel(
            title_box,
            text="v1.0 • Çevrimdışı & Güvenli",
            font=ctk.CTkFont(size=11),
            text_color=("gray50", "gray65"),
            anchor="w"
        )
        app_sub.pack(anchor="w")

        # Ayırıcı çizgi
        sep1 = ctk.CTkFrame(self.sidebar, height=1, fg_color=("gray80", "gray25"))
        sep1.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 15))

        # Navigasyon Başlığı
        nav_label = ctk.CTkLabel(
            self.sidebar,
            text="PDF ARAÇLARI",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=("gray50", "gray50"),
            anchor="w"
        )
        nav_label.grid(row=2, column=0, padx=24, pady=(0, 8), sticky="w")

        # 2. Navigasyon Butonları
        menu_items = [
            ("merge", "📄  PDF Birleştir", 3),
            ("split", "✂️  Sayfa Ayıkla & Böl", 4),
            ("organize", "🔄  Sayfa Döndür & Sil", 5),
            ("pdf_to_img", "🖼️  PDF → Görsel", 6),
            ("img_to_pdf", "📑  Görseller → PDF", 7),
        ]

        for key, label, row_idx in menu_items:
            btn = ctk.CTkButton(
                self.sidebar,
                text=label,
                anchor="w",
                font=ctk.CTkFont(size=13, weight="bold"),
                height=40,
                corner_radius=8,
                fg_color="transparent",
                hover_color=("gray80", "gray22"),
                text_color=("gray15", "gray85"),
                command=lambda k=key: self.show_view(k)
            )
            btn.grid(row=row_idx, column=0, padx=14, pady=3, sticky="ew")
            self.nav_buttons[key] = btn

        # 3. Alt Araçlar & Ayarlar
        bottom_box = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        bottom_box.grid(row=8, column=0, padx=16, pady=20, sticky="ew")

        # Ayırıcı
        sep2 = ctk.CTkFrame(bottom_box, height=1, fg_color=("gray80", "gray25"))
        sep2.pack(fill="x", pady=(0, 14))

        # Tema Değiştirici
        theme_lbl = ctk.CTkLabel(bottom_box, text="Görünüm Teması:", font=ctk.CTkFont(size=11, weight="bold"), text_color=("gray50", "gray65"), anchor="w")
        theme_lbl.pack(fill="x", pady=(0, 4))

        self.theme_segmented = ctk.CTkSegmentedButton(
            bottom_box,
            values=["Koyu", "Açık", "Sistem"],
            command=self._change_theme,
            font=ctk.CTkFont(size=11)
        )
        self.theme_segmented.set("Koyu")
        self.theme_segmented.pack(fill="x", pady=(0, 12))

        # Masaüstüne Kısayol Ekle Butonu
        shortcut_btn = ctk.CTkButton(
            bottom_box,
            text="⭐ Masaüstü Kısayolu Ekle",
            command=self._create_shortcut_action,
            font=ctk.CTkFont(size=12, weight="bold"),
            height=34,
            corner_radius=8,
            fg_color=("#E0E7FF", "#1E293B"),
            hover_color=("#C7D2FE", "#334155"),
            text_color=("#3730A3", "#93C5FD"),
            border_width=1,
            border_color=("#C7D2FE", "#334155")
        )
        shortcut_btn.pack(fill="x")

    def _build_views(self):
        # Sağ içerik konteyneri
        self.content_area = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.content_area.grid(row=0, column=1, sticky="nsew")
        self.content_area.grid_rowconfigure(0, weight=1)
        self.content_area.grid_columnconfigure(0, weight=1)

        # Görünümleri oluştur
        self.views["merge"] = MergeView(self.content_area, fg_color="transparent")
        self.views["split"] = SplitExtractView(self.content_area, fg_color="transparent")
        self.views["organize"] = OrganizeView(self.content_area, fg_color="transparent")
        self.views["pdf_to_img"] = PdfToImageView(self.content_area, fg_color="transparent")
        self.views["img_to_pdf"] = ImagesToPdfView(self.content_area, fg_color="transparent")

    def show_view(self, view_key: str):
        if view_key not in self.views:
            return

        # Önceki görünümü gizle
        if self.current_view_name and self.current_view_name in self.views:
            self.views[self.current_view_name].grid_forget()
            # Önceki buton stilini sıfırla
            self.nav_buttons[self.current_view_name].configure(
                fg_color="transparent",
                text_color=("gray15", "gray85")
            )

        # Yeni görünümü göster
        self.views[view_key].grid(row=0, column=0, sticky="nsew")
        self.current_view_name = view_key

        # Aktif buton stilini uygula
        self.nav_buttons[view_key].configure(
            fg_color=("#2563EB", "#2563EB"),
            text_color="white"
        )

    def _change_theme(self, choice: str):
        mode_map = {"Koyu": "Dark", "Açık": "Light", "Sistem": "System"}
        target_mode = mode_map.get(choice, "Dark")
        ctk.set_appearance_mode(target_mode)

    def _create_shortcut_action(self):
        res = create_desktop_shortcut()
        if res["success"]:
            ActionNotificationDialog(
                self,
                title="Kısayol Oluşturuldu!",
                message=f"Windows Masaüstünüze doğrudan çalışan 'PyPDF Studio' kısayolu başarıyla eklendi:\n\n{res['shortcut_path']}",
                target_path=res["shortcut_path"],
                is_success=True
            )
        else:
            messagebox.showerror(
                "Kısayol Hatası",
                f"Masaüstü kısayolu oluşturulamadı:\n{res['error']}"
            )


def main():
    app = PyPDFStudioApp()
    app.mainloop()


if __name__ == "__main__":
    main()
