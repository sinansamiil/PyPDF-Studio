"""
PyPDF Studio - Modüler Arayüz Sekmeleri ve Görünüm Bileşenleri (ui_views.py)
Her araç sekmesi için özel hazırlanmış, modern, sürükle-bırak ve threading destekli bileşenler.
"""

import os
import re
import threading
import subprocess
from typing import List, Dict, Any, Optional, Callable
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
from PIL import Image

try:
    from tkinterdnd2 import DND_FILES
    HAS_DND = True
except Exception:
    HAS_DND = False

from pdf_engine import PDFEngine, parse_page_ranges, format_bytes


def open_in_explorer(file_or_dir_path: str):
    """Windows Explorer'da belirtilen dosya veya klasörü açar ve dosyayı seçer."""
    try:
        path = os.path.abspath(file_or_dir_path)
        if os.path.isfile(path):
            subprocess.run(["explorer", f"/select,{path}"], check=False)
        elif os.path.isdir(path):
            os.startfile(path)
        else:
            parent = os.path.dirname(path)
            if os.path.isdir(parent):
                os.startfile(parent)
    except Exception as e:
        messagebox.showerror("Hata", f"Klasör açılamadı: {e}")


def parse_dnd_event(event_data: str, widget=None) -> List[str]:
    """TkinterDnD event.data dizesini ayrıştırıp dosya yolları listesi döner."""
    if not event_data:
        return []
    try:
        if widget and hasattr(widget, "tk") and hasattr(widget.tk, "splitlist"):
            raw_files = list(widget.tk.splitlist(event_data))
        else:
            # Yedek regex ayrıştırması ({...} veya boşluksuz kelimeler)
            matches = re.findall(r"\{([^}]+)\}|(\S+)", event_data)
            raw_files = [m[0] or m[1] for m in matches]
    except Exception:
        raw_files = event_data.split()

    clean_files = []
    for f in raw_files:
        f_clean = f.strip("{} \t\r\n")
        if os.path.exists(f_clean):
            clean_files.append(f_clean)
    return clean_files


class ActionNotificationDialog(ctk.CTkToplevel):
    """İşlem bittiğinde çıkan modern bildirim penceresi (Klasörü Aç butonuyla)."""

    def __init__(self, parent, title: str, message: str, target_path: str, is_success: bool = True):
        super().__init__(parent)
        self.title(title)
        self.geometry("480x230")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        # Pencereyi merkeze al
        self.update_idletasks()
        px = parent.winfo_rootx() + (parent.winfo_width() // 2) - 240
        py = parent.winfo_rooty() + (parent.winfo_height() // 2) - 115
        self.geometry(f"+{px}+{py}")

        self.target_path = target_path

        icon_char = "✓" if is_success else "✗"
        icon_color = "#2ECC71" if is_success else "#E74C3C"

        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.pack(fill="x", padx=20, pady=(20, 10))

        icon_lbl = ctk.CTkLabel(header_frame, text=icon_char, font=ctk.CTkFont(size=32, weight="bold"), text_color=icon_color)
        icon_lbl.pack(side="left", padx=(0, 15))

        title_lbl = ctk.CTkLabel(header_frame, text=title, font=ctk.CTkFont(size=18, weight="bold"))
        title_lbl.pack(side="left", anchor="w")

        msg_lbl = ctk.CTkLabel(self, text=message, font=ctk.CTkFont(size=13), wraplength=440, justify="left")
        msg_lbl.pack(fill="x", padx=20, pady=5)

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=20, pady=(15, 20), side="bottom")

        if target_path and os.path.exists(target_path):
            open_btn = ctk.CTkButton(
                btn_frame,
                text="📁 Dosyayı / Klasörü Aç",
                command=self._open_folder,
                fg_color="#2980B9",
                hover_color="#1F618D",
                font=ctk.CTkFont(size=13, weight="bold")
            )
            open_btn.pack(side="left", expand=True, fill="x", padx=(0, 10))

        close_btn = ctk.CTkButton(
            btn_frame,
            text="Tamam",
            command=self.destroy,
            font=ctk.CTkFont(size=13)
        )
        close_btn.pack(side="left", expand=True, fill="x")

    def _open_folder(self):
        open_in_explorer(self.target_path)
        self.destroy()


# ==============================================================================
# 1. SEKME: PDF BİRLEŞTİR (MergeView)
# ==============================================================================
class MergeView(ctk.CTkFrame):
    """PDF Birleştirme Sekmesi."""

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.files_data: List[Dict[str, Any]] = []  # [{path, name, pages, size}]

        self._create_ui()

    def _create_ui(self):
        # Başlık ve Açıklama
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=25, pady=(20, 10))

        title = ctk.CTkLabel(header, text="PDF Birleştir", font=ctk.CTkFont(size=22, weight="bold"))
        title.pack(anchor="w")

        subtitle = ctk.CTkLabel(
            header,
            text="Birden fazla PDF dosyasını sürükleyip bırakın, sıralayın ve tek bir belge olarak birleştirin.",
            font=ctk.CTkFont(size=13),
            text_color=("gray50", "gray70")
        )
        subtitle.pack(anchor="w", pady=(2, 0))

        # Üst Araç Çubuğu / Drop Zone
        drop_frame = ctk.CTkFrame(self, fg_color=("gray90", "gray17"), corner_radius=12, border_width=2, border_color=("gray75", "gray28"))
        drop_frame.pack(fill="x", padx=25, pady=10)

        self.drop_lbl = ctk.CTkLabel(
            drop_frame,
            text="📄 PDF Dosyalarını Buraya Sürükleyip Bırakın\nveya aşağıdaki butona tıklayarak seçin",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("gray40", "gray80")
        )
        self.drop_lbl.pack(pady=(16, 10))

        btn_box = ctk.CTkFrame(drop_frame, fg_color="transparent")
        btn_box.pack(pady=(0, 16))

        add_btn = ctk.CTkButton(
            btn_box,
            text="+ PDF Dosyaları Ekle",
            command=self._browse_files,
            font=ctk.CTkFont(size=13, weight="bold"),
            height=36,
            fg_color="#3B82F6",
            hover_color="#2563EB"
        )
        add_btn.pack(side="left", padx=8)

        clear_btn = ctk.CTkButton(
            btn_box,
            text="Listeyi Temizle",
            command=self._clear_list,
            font=ctk.CTkFont(size=13),
            height=36,
            fg_color=("gray75", "gray30"),
            hover_color=("gray65", "gray40"),
            text_color=("gray10", "gray95")
        )
        clear_btn.pack(side="left", padx=8)

        # DnD Bağlama
        if HAS_DND:
            try:
                drop_frame.drop_target_register(DND_FILES)
                drop_frame.dnd_bind("<<Drop>>", self._on_drop)
                self.drop_lbl.drop_target_register(DND_FILES)
                self.drop_lbl.dnd_bind("<<Drop>>", self._on_drop)
            except Exception:
                pass

        # Liste Alanı Başlığı
        list_header = ctk.CTkFrame(self, fg_color="transparent")
        list_header.pack(fill="x", padx=25, pady=(5, 5))

        self.count_lbl = ctk.CTkLabel(
            list_header,
            text="Birleştirilecek Belgeler (0 Dosya - 0 Toplam Sayfa)",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("gray40", "gray70")
        )
        self.count_lbl.pack(side="left")

        # Kaydırılabilir Liste
        self.scroll_list = ctk.CTkScrollableFrame(self, fg_color=("gray95", "gray14"), corner_radius=10)
        self.scroll_list.pack(fill="both", expand=True, padx=25, pady=5)

        # Alt Eylem Barı
        bottom_frame = ctk.CTkFrame(self, fg_color=("gray90", "gray17"), corner_radius=12)
        bottom_frame.pack(fill="x", padx=25, pady=(10, 20))

        # İlerleme Çubuğu ve Durum
        prog_box = ctk.CTkFrame(bottom_frame, fg_color="transparent")
        prog_box.pack(side="left", fill="both", expand=True, padx=16, pady=12)

        self.status_lbl = ctk.CTkLabel(prog_box, text="Hazır. Dosyaları ekleyip birleştirin.", font=ctk.CTkFont(size=12), text_color=("gray40", "gray70"), anchor="w")
        self.status_lbl.pack(fill="x", pady=(0, 4))

        self.progress_bar = ctk.CTkProgressBar(prog_box, height=10)
        self.progress_bar.pack(fill="x")
        self.progress_bar.set(0)

        # Birleştir Butonu
        self.merge_btn = ctk.CTkButton(
            bottom_frame,
            text="✨ PDF'leri Birleştir ve Kaydet",
            command=self._start_merge,
            font=ctk.CTkFont(size=14, weight="bold"),
            height=42,
            fg_color="#10B981",
            hover_color="#059669"
        )
        self.merge_btn.pack(side="right", padx=16, pady=12)

    def _browse_files(self):
        paths = filedialog.askopenfilenames(
            title="Birleştirilecek PDF Dosyalarını Seçin",
            filetypes=[("PDF Dosyaları", "*.pdf")]
        )
        if paths:
            self._add_files(list(paths))

    def _on_drop(self, event):
        files = parse_dnd_event(event.data, self)
        pdf_files = [f for f in files if f.lower().endswith(".pdf")]
        if pdf_files:
            self._add_files(pdf_files)
        else:
            messagebox.showinfo("Bilgi", "Lütfen yalnızca .pdf uzantılı dosyaları sürükleyin.")

    def _add_files(self, paths: List[str]):
        added_count = 0
        for p in paths:
            # Zaten ekli mi kontrol et
            if any(item["path"] == p for item in self.files_data):
                continue
            try:
                info = PDFEngine.get_pdf_info(p)
                self.files_data.append(info)
                added_count += 1
            except Exception as e:
                messagebox.showwarning("Uyarı", f"{os.path.basename(p)} okunamadı:\n{e}")

        if added_count > 0:
            self._refresh_list_ui()

    def _refresh_list_ui(self):
        # Mevcut widget'ları temizle
        for w in self.scroll_list.winfo_children():
            w.destroy()

        total_pages = sum(item["page_count"] for item in self.files_data)
        self.count_lbl.configure(text=f"Birleştirilecek Belgeler ({len(self.files_data)} Dosya - {total_pages} Toplam Sayfa)")

        if not self.files_data:
            empty_lbl = ctk.CTkLabel(
                self.scroll_list,
                text="Henüz dosya eklenmedi. Yukarıdaki alana PDF dosyalarını sürükleyin veya 'Dosya Ekle' butonunu kullanın.",
                font=ctk.CTkFont(size=13),
                text_color="gray50"
            )
            empty_lbl.pack(pady=40)
            return

        for idx, item in enumerate(self.files_data):
            row = ctk.CTkFrame(self.scroll_list, fg_color=("white", "gray20"), corner_radius=8)
            row.pack(fill="x", pady=4, padx=5)

            # Sıra No Rozeti
            idx_badge = ctk.CTkLabel(
                row,
                text=str(idx + 1),
                width=28,
                height=28,
                corner_radius=14,
                fg_color=("#E0E7FF", "#312E81"),
                text_color=("#4338CA", "#A5B4FC"),
                font=ctk.CTkFont(size=12, weight="bold")
            )
            idx_badge.pack(side="left", padx=(10, 10), pady=10)

            # Dosya Bilgisi (İsim, Boyut, Sayfa)
            info_frame = ctk.CTkFrame(row, fg_color="transparent")
            info_frame.pack(side="left", fill="both", expand=True, pady=6)

            name_lbl = ctk.CTkLabel(
                info_frame,
                text=item["filename"],
                font=ctk.CTkFont(size=13, weight="bold"),
                anchor="w"
            )
            name_lbl.pack(fill="x")

            sub_lbl = ctk.CTkLabel(
                info_frame,
                text=f"{item['page_count']} Sayfa  •  {item['size_str']}  •  {item['path']}",
                font=ctk.CTkFont(size=11),
                text_color=("gray50", "gray65"),
                anchor="w"
            )
            sub_lbl.pack(fill="x")

            # Eylem Butonları: Yukarı, Aşağı, Sil
            btn_frame = ctk.CTkFrame(row, fg_color="transparent")
            btn_frame.pack(side="right", padx=10)

            up_btn = ctk.CTkButton(
                btn_frame,
                text="▲",
                width=32,
                height=30,
                command=lambda i=idx: self._move_item(i, -1),
                fg_color=("gray85", "gray28"),
                hover_color=("gray75", "gray35"),
                text_color=("gray10", "gray95")
            )
            up_btn.pack(side="left", padx=2)
            if idx == 0:
                up_btn.configure(state="disabled")

            down_btn = ctk.CTkButton(
                btn_frame,
                text="▼",
                width=32,
                height=30,
                command=lambda i=idx: self._move_item(i, 1),
                fg_color=("gray85", "gray28"),
                hover_color=("gray75", "gray35"),
                text_color=("gray10", "gray95")
            )
            down_btn.pack(side="left", padx=2)
            if idx == len(self.files_data) - 1:
                down_btn.configure(state="disabled")

            del_btn = ctk.CTkButton(
                btn_frame,
                text="✕",
                width=32,
                height=30,
                command=lambda i=idx: self._remove_item(i),
                fg_color=("#FEE2E2", "#7F1D1D"),
                hover_color=("#FCA5A5", "#991B1B"),
                text_color=("#DC2626", "#FCA5A5")
            )
            del_btn.pack(side="left", padx=(6, 2))

    def _move_item(self, index: int, delta: int):
        target = index + delta
        if 0 <= target < len(self.files_data):
            self.files_data[index], self.files_data[target] = self.files_data[target], self.files_data[index]
            self._refresh_list_ui()

    def _remove_item(self, index: int):
        if 0 <= index < len(self.files_data):
            self.files_data.pop(index)
            self._refresh_list_ui()

    def _clear_list(self):
        if self.files_data:
            self.files_data.clear()
            self._refresh_list_ui()

    def _start_merge(self):
        if not self.files_data:
            messagebox.showwarning("Uyarı", "Lütfen birleştirmek için en az bir PDF dosyası ekleyin!")
            return

        if len(self.files_data) == 1:
            if not messagebox.askyesno("Tek Dosya", "Listede sadece 1 dosya var. Yine de birleştirilmiş olarak kaydetmek istiyor musunuz?"):
                return

        out_path = filedialog.asksaveasfilename(
            title="Birleştirilmiş PDF'i Kaydet",
            defaultextension=".pdf",
            filetypes=[("PDF Dosyası", "*.pdf")],
            initialfile="birlestirilmis_belge.pdf"
        )
        if not out_path:
            return

        self.merge_btn.configure(state="disabled")
        file_paths = [item["path"] for item in self.files_data]

        def run_thread():
            try:
                def progress_cb(pct, msg):
                    self.after(0, lambda: self._update_progress(pct, msg))

                total_pages = PDFEngine.merge_pdfs(file_paths, out_path, progress_cb)
                self.after(0, lambda: self._on_merge_success(out_path, total_pages))
            except Exception as e:
                self.after(0, lambda: self._on_merge_error(str(e)))

        threading.Thread(target=run_thread, daemon=True).start()

    def _update_progress(self, pct: float, msg: str):
        self.progress_bar.set(pct)
        self.status_lbl.configure(text=msg)

    def _on_merge_success(self, output_path: str, total_pages: int):
        self.merge_btn.configure(state="normal")
        self.progress_bar.set(1.0)
        self.status_lbl.configure(text=f"Tamamlandı: {os.path.basename(output_path)}")
        ActionNotificationDialog(
            self.winfo_toplevel(),
            title="Birleştirme Başarılı!",
            message=f"Seçilen {len(self.files_data)} dosya ({total_pages} sayfa) başarıyla birleştirildi ve kaydedildi:\n\n{output_path}",
            target_path=output_path,
            is_success=True
        )

    def _on_merge_error(self, err: str):
        self.merge_btn.configure(state="normal")
        self.progress_bar.set(0)
        self.status_lbl.configure(text="Hata oluştu!")
        messagebox.showerror("Hata", f"PDF birleştirilirken hata oluştu:\n{err}")


# ==============================================================================
# 2. SEKME: SAYFA AYIKLA & BÖL (SplitExtractView)
# ==============================================================================
class SplitExtractView(ctk.CTkFrame):
    """PDF Bölme ve Sayfa Ayıklama Sekmesi."""

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.current_pdf: Optional[Dict[str, Any]] = None
        self.thumb_images: List[ImageTk.PhotoImage] = []

        self._create_ui()

    def _create_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=25, pady=(20, 10))

        title = ctk.CTkLabel(header, text="Sayfa Ayıkla & Böl", font=ctk.CTkFont(size=22, weight="bold"))
        title.pack(anchor="w")

        subtitle = ctk.CTkLabel(
            header,
            text="PDF belgesinden belirli sayfaları ayıklayın veya tüm sayfaları ayrı PDF dosyalarına bölün.",
            font=ctk.CTkFont(size=13),
            text_color=("gray50", "gray70")
        )
        subtitle.pack(anchor="w", pady=(2, 0))

        # Dosya Seçici Drop Zone
        drop_frame = ctk.CTkFrame(self, fg_color=("gray90", "gray17"), corner_radius=12, border_width=2, border_color=("gray75", "gray28"))
        drop_frame.pack(fill="x", padx=25, pady=10)

        self.file_info_lbl = ctk.CTkLabel(
            drop_frame,
            text="📄 İşlem Yapılacak PDF Dosyasını Buraya Sürükleyin\nveya butona tıklayarak seçin",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("gray40", "gray80")
        )
        self.file_info_lbl.pack(pady=(16, 8))

        select_btn = ctk.CTkButton(
            drop_frame,
            text="PDF Dosyası Seç",
            command=self._browse_pdf,
            font=ctk.CTkFont(size=13, weight="bold"),
            height=36,
            fg_color="#3B82F6",
            hover_color="#2563EB"
        )
        select_btn.pack(pady=(0, 16))

        if HAS_DND:
            try:
                drop_frame.drop_target_register(DND_FILES)
                drop_frame.dnd_bind("<<Drop>>", self._on_drop)
                self.file_info_lbl.drop_target_register(DND_FILES)
                self.file_info_lbl.dnd_bind("<<Drop>>", self._on_drop)
            except Exception:
                pass

        # Mod Seçimi ve Ayarlar Kartı
        settings_frame = ctk.CTkFrame(self, fg_color=("white", "gray17"), corner_radius=12)
        settings_frame.pack(fill="x", padx=25, pady=10)

        mode_header = ctk.CTkLabel(settings_frame, text="İşlem Modunu Seçin:", font=ctk.CTkFont(size=14, weight="bold"))
        mode_header.pack(anchor="w", padx=20, pady=(15, 8))

        self.mode_var = tk.StringVar(value="extract")

        # Mod 1: Sayfa Ayıklama
        mode1_box = ctk.CTkFrame(settings_frame, fg_color=("gray95", "gray22"), corner_radius=8)
        mode1_box.pack(fill="x", padx=20, pady=5)

        self.radio_extract = ctk.CTkRadioButton(
            mode1_box,
            text="Belirli Sayfaları Ayıkla (Tek yeni PDF olarak kaydet)",
            value="extract",
            variable=self.mode_var,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_mode_change
        )
        self.radio_extract.pack(anchor="w", padx=15, pady=(12, 6))

        range_box = ctk.CTkFrame(mode1_box, fg_color="transparent")
        range_box.pack(fill="x", padx=35, pady=(0, 12))

        ctk.CTkLabel(range_box, text="Sayfalar:", font=ctk.CTkFont(size=12, weight="bold")).pack(side="left", padx=(0, 10))

        self.range_entry = ctk.CTkEntry(
            range_box,
            placeholder_text="Örn: 1, 3, 5-8",
            width=250,
            font=ctk.CTkFont(size=13)
        )
        self.range_entry.pack(side="left")

        self.range_hint_lbl = ctk.CTkLabel(
            range_box,
            text="(Örn: 1, 3, 5-8 veya 1-4)",
            font=ctk.CTkFont(size=11),
            text_color=("gray50", "gray65")
        )
        self.range_hint_lbl.pack(side="left", padx=10)

        # Mod 2: Tüm Sayfaları Böl
        mode2_box = ctk.CTkFrame(settings_frame, fg_color=("gray95", "gray22"), corner_radius=8)
        mode2_box.pack(fill="x", padx=20, pady=(5, 15))

        self.radio_split = ctk.CTkRadioButton(
            mode2_box,
            text="Tüm Sayfaları Ayrı Dosyalara Böl (Her sayfayı ayrı PDF yap)",
            value="split_all",
            variable=self.mode_var,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_mode_change
        )
        self.radio_split.pack(anchor="w", padx=15, pady=12)

        # Sayfa Önizleme Şeridi
        preview_header = ctk.CTkLabel(self, text="Sayfa Önizlemeleri", font=ctk.CTkFont(size=13, weight="bold"), text_color=("gray40", "gray70"))
        preview_header.pack(anchor="w", padx=25, pady=(5, 2))

        self.preview_scroll = ctk.CTkScrollableFrame(self, orientation="horizontal", height=130, fg_color=("gray95", "gray14"), corner_radius=10)
        self.preview_scroll.pack(fill="x", padx=25, pady=5)

        self.no_preview_lbl = ctk.CTkLabel(self.preview_scroll, text="PDF seçildiğinde ilk sayfaların önizlemesi burada gösterilir.", text_color="gray50")
        self.no_preview_lbl.pack(pady=40, padx=20)

        # Alt Eylem Barı
        bottom_frame = ctk.CTkFrame(self, fg_color=("gray90", "gray17"), corner_radius=12)
        bottom_frame.pack(fill="x", padx=25, pady=(10, 20), side="bottom")

        prog_box = ctk.CTkFrame(bottom_frame, fg_color="transparent")
        prog_box.pack(side="left", fill="both", expand=True, padx=16, pady=12)

        self.status_lbl = ctk.CTkLabel(prog_box, text="Lütfen bir PDF dosyası seçin.", font=ctk.CTkFont(size=12), text_color=("gray40", "gray70"), anchor="w")
        self.status_lbl.pack(fill="x", pady=(0, 4))

        self.progress_bar = ctk.CTkProgressBar(prog_box, height=10)
        self.progress_bar.pack(fill="x")
        self.progress_bar.set(0)

        self.action_btn = ctk.CTkButton(
            bottom_frame,
            text="🚀 İşlemi Başlat",
            command=self._start_action,
            font=ctk.CTkFont(size=14, weight="bold"),
            height=42,
            fg_color="#8B5CF6",
            hover_color="#7C3AED"
        )
        self.action_btn.pack(side="right", padx=16, pady=12)

    def _on_mode_change(self):
        if self.mode_var.get() == "extract":
            self.range_entry.configure(state="normal")
            self.action_btn.configure(text="✂️ Sayfaları Ayıkla ve Kaydet")
        else:
            self.range_entry.configure(state="disabled")
            self.action_btn.configure(text="📂 Sayfaları Ayrı PDF'lere Böl")

    def _browse_pdf(self):
        path = filedialog.askopenfilename(
            title="İşlem Yapılacak PDF Dosyasını Seçin",
            filetypes=[("PDF Dosyaları", "*.pdf")]
        )
        if path:
            self._load_pdf(path)

    def _on_drop(self, event):
        files = parse_dnd_event(event.data, self)
        pdf_files = [f for f in files if f.lower().endswith(".pdf")]
        if pdf_files:
            self._load_pdf(pdf_files[0])
        else:
            messagebox.showinfo("Bilgi", "Lütfen bir PDF dosyası sürükleyin.")

    def _load_pdf(self, path: str):
        try:
            info = PDFEngine.get_pdf_info(path)
            self.current_pdf = info
            self.file_info_lbl.configure(
                text=f"📄 {info['filename']}\nToplam {info['page_count']} Sayfa  •  {info['size_str']}"
            )
            self.range_hint_lbl.configure(text=f"(Geçerli aralık: 1 - {info['page_count']})")
            self.status_lbl.configure(text=f"Yüklendi: {info['filename']}")
            self._load_previews(path, info["page_count"])
            self._on_mode_change()
        except Exception as e:
            messagebox.showerror("Hata", f"PDF yüklenemedi:\n{e}")

    def _load_previews(self, path: str, page_count: int):
        for w in self.preview_scroll.winfo_children():
            w.destroy()
        self.thumb_images.clear()

        # En fazla ilk 15 sayfanın thumbnail'ini göster (hız için)
        show_count = min(page_count, 15)

        def worker():
            previews = []
            for p in range(show_count):
                try:
                    img = PDFEngine.render_page_thumbnail(path, p, thumb_size=(90, 120))
                    previews.append((p + 1, img))
                except Exception:
                    break

            def update_ui():
                for p_num, img in previews:
                    card = ctk.CTkFrame(self.preview_scroll, fg_color=("white", "gray22"), corner_radius=6)
                    card.pack(side="left", padx=5, pady=4)

                    ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=img.size)
                    img_lbl = ctk.CTkLabel(card, image=ctk_img, text="")
                    img_lbl.pack(padx=6, pady=(6, 2))

                    num_lbl = ctk.CTkLabel(card, text=f"Sayfa {p_num}", font=ctk.CTkFont(size=10, weight="bold"))
                    num_lbl.pack(pady=(0, 4))

                if page_count > show_count:
                    more_lbl = ctk.CTkLabel(self.preview_scroll, text=f"...ve {page_count - show_count} sayfa daha", font=ctk.CTkFont(size=11), text_color="gray50")
                    more_lbl.pack(side="left", padx=15)

            self.after(0, update_ui)

        threading.Thread(target=worker, daemon=True).start()

    def _start_action(self):
        if not self.current_pdf:
            messagebox.showwarning("Uyarı", "Lütfen önce bir PDF dosyası seçin!")
            return

        mode = self.mode_var.get()
        pdf_path = self.current_pdf["path"]
        max_p = self.current_pdf["page_count"]

        if mode == "extract":
            range_val = self.range_entry.get().strip()
            if not range_val:
                messagebox.showwarning("Uyarı", "Lütfen ayıklanacak sayfa numaralarını girin (örn: 1, 3, 5-8)!")
                return

            pages = parse_page_ranges(range_val, max_p)
            if not pages:
                messagebox.showerror("Hata", f"Geçerli sayfa numarası bulunamadı! Lütfen 1 ile {max_p} arasında sayfa girin.")
                return

            out_path = filedialog.asksaveasfilename(
                title="Ayıklanan Sayfaları Kaydet",
                defaultextension=".pdf",
                filetypes=[("PDF Dosyası", "*.pdf")],
                initialfile=f"{os.path.splitext(self.current_pdf['filename'])[0]}_secilenler.pdf"
            )
            if not out_path:
                return

            self.action_btn.configure(state="disabled")

            def run_extract():
                try:
                    def progress_cb(pct, msg):
                        self.after(0, lambda: self._update_progress(pct, msg))

                    count = PDFEngine.extract_pages(pdf_path, pages, out_path, progress_cb)
                    self.after(0, lambda: self._on_success(out_path, f"{count} sayfa başarıyla ayıklandı ve kaydedildi."))
                except Exception as e:
                    self.after(0, lambda: self._on_error(str(e)))

            threading.Thread(target=run_extract, daemon=True).start()

        else:  # split_all
            out_dir = filedialog.askdirectory(title="Sayfaların Kaydedileceği Klasörü Seçin")
            if not out_dir:
                return

            self.action_btn.configure(state="disabled")

            def run_split():
                try:
                    def progress_cb(pct, msg):
                        self.after(0, lambda: self._update_progress(pct, msg))

                    files = PDFEngine.split_all_pages(pdf_path, out_dir, progress_cb)
                    self.after(0, lambda: self._on_success(out_dir, f"Toplam {len(files)} sayfa ayrı ayrı PDF olarak kaydedildi."))
                except Exception as e:
                    self.after(0, lambda: self._on_error(str(e)))

            threading.Thread(target=run_split, daemon=True).start()

    def _update_progress(self, pct: float, msg: str):
        self.progress_bar.set(pct)
        self.status_lbl.configure(text=msg)

    def _on_success(self, target_path: str, msg: str):
        self.action_btn.configure(state="normal")
        self.progress_bar.set(1.0)
        self.status_lbl.configure(text="İşlem tamamlandı.")
        ActionNotificationDialog(
            self.winfo_toplevel(),
            title="İşlem Başarılı!",
            message=f"{msg}\n\nKonum: {target_path}",
            target_path=target_path,
            is_success=True
        )

    def _on_error(self, err: str):
        self.action_btn.configure(state="normal")
        self.progress_bar.set(0)
        self.status_lbl.configure(text="Hata oluştu.")
        messagebox.showerror("Hata", f"İşlem sırasında hata oluştu:\n{err}")


# ==============================================================================
# 3. SEKME: SAYFA DÖNDÜR & SİL (OrganizeView)
# ==============================================================================
class OrganizeView(ctk.CTkFrame):
    """Sayfa Döndür, Sil ve Organize Etme Sekmesi."""

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.current_pdf_path: Optional[str] = None
        # Her sayfa: {"orig_idx": i, "rot": 0, "deleted": False, "thumb_base": Image, "ctk_img": CTkImage, "card": CTkFrame, "rot_lbl": CTkLabel, "thumb_lbl": CTkLabel}
        self.pages_data: List[Dict[str, Any]] = []

        self._create_ui()

    def _create_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=25, pady=(20, 10))

        title = ctk.CTkLabel(header, text="Sayfa Döndür & Sil (Organize)", font=ctk.CTkFont(size=22, weight="bold"))
        title.pack(anchor="w")

        subtitle = ctk.CTkLabel(
            header,
            text="Sayfaları görsel ızgarada inceleyin. Sayfaları 90° döndürün veya istemediğiniz sayfaları çıkarın.",
            font=ctk.CTkFont(size=13),
            text_color=("gray50", "gray70")
        )
        subtitle.pack(anchor="w", pady=(2, 0))

        # Üst Araç Çubuğu
        top_bar = ctk.CTkFrame(self, fg_color=("gray90", "gray17"), corner_radius=10)
        top_bar.pack(fill="x", padx=25, pady=8)

        load_btn = ctk.CTkButton(
            top_bar,
            text="📂 PDF Aç",
            command=self._browse_pdf,
            font=ctk.CTkFont(size=13, weight="bold"),
            height=34,
            fg_color="#3B82F6",
            hover_color="#2563EB"
        )
        load_btn.pack(side="left", padx=10, pady=8)

        self.rot_left_all_btn = ctk.CTkButton(
            top_bar,
            text="↺ Tümünü Sola Döndür",
            command=lambda: self._rotate_all(270),
            font=ctk.CTkFont(size=12),
            height=34,
            fg_color=("gray80", "gray28"),
            hover_color=("gray70", "gray35"),
            text_color=("gray10", "gray95"),
            state="disabled"
        )
        self.rot_left_all_btn.pack(side="left", padx=5, pady=8)

        self.rot_right_all_btn = ctk.CTkButton(
            top_bar,
            text="↻ Tümünü Sağa Döndür",
            command=lambda: self._rotate_all(90),
            font=ctk.CTkFont(size=12),
            height=34,
            fg_color=("gray80", "gray28"),
            hover_color=("gray70", "gray35"),
            text_color=("gray10", "gray95"),
            state="disabled"
        )
        self.rot_right_all_btn.pack(side="left", padx=5, pady=8)

        self.reset_btn = ctk.CTkButton(
            top_bar,
            text="Değişiklikleri Sıfırla",
            command=self._reset_all,
            font=ctk.CTkFont(size=12),
            height=34,
            fg_color=("gray80", "gray28"),
            hover_color=("gray70", "gray35"),
            text_color=("gray10", "gray95"),
            state="disabled"
        )
        self.reset_btn.pack(side="left", padx=5, pady=8)

        self.info_lbl = ctk.CTkLabel(top_bar, text="PDF yüklenmedi", font=ctk.CTkFont(size=12), text_color=("gray50", "gray70"))
        self.info_lbl.pack(side="right", padx=15)

        # Izgara Kart Alanı (Scrollable)
        self.grid_scroll = ctk.CTkScrollableFrame(self, fg_color=("gray95", "gray14"), corner_radius=10)
        self.grid_scroll.pack(fill="both", expand=True, padx=25, pady=5)

        self.empty_lbl = ctk.CTkLabel(
            self.grid_scroll,
            text="Düzenlemek istediğiniz PDF dosyasını seçmek için 'PDF Aç' butonuna tıklayın.",
            font=ctk.CTkFont(size=13),
            text_color="gray50"
        )
        self.empty_lbl.pack(pady=60)

        # Alt Eylem Barı
        bottom_frame = ctk.CTkFrame(self, fg_color=("gray90", "gray17"), corner_radius=12)
        bottom_frame.pack(fill="x", padx=25, pady=(10, 20))

        prog_box = ctk.CTkFrame(bottom_frame, fg_color="transparent")
        prog_box.pack(side="left", fill="both", expand=True, padx=16, pady=12)

        self.status_lbl = ctk.CTkLabel(prog_box, text="Hazır.", font=ctk.CTkFont(size=12), text_color=("gray40", "gray70"), anchor="w")
        self.status_lbl.pack(fill="x", pady=(0, 4))

        self.progress_bar = ctk.CTkProgressBar(prog_box, height=10)
        self.progress_bar.pack(fill="x")
        self.progress_bar.set(0)

        self.save_btn = ctk.CTkButton(
            bottom_frame,
            text="💾 Düzenlenen PDF'i Kaydet",
            command=self._start_save,
            font=ctk.CTkFont(size=14, weight="bold"),
            height=42,
            fg_color="#10B981",
            hover_color="#059669",
            state="disabled"
        )
        self.save_btn.pack(side="right", padx=16, pady=12)

        if HAS_DND:
            try:
                self.grid_scroll.drop_target_register(DND_FILES)
                self.grid_scroll.dnd_bind("<<Drop>>", self._on_drop)
            except Exception:
                pass

    def _browse_pdf(self):
        path = filedialog.askopenfilename(
            title="Organize Edilecek PDF'i Seçin",
            filetypes=[("PDF Dosyaları", "*.pdf")]
        )
        if path:
            self._load_pdf(path)

    def _on_drop(self, event):
        files = parse_dnd_event(event.data, self)
        pdf_files = [f for f in files if f.lower().endswith(".pdf")]
        if pdf_files:
            self._load_pdf(pdf_files[0])

    def _load_pdf(self, path: str):
        self.current_pdf_path = path
        self.pages_data.clear()

        for w in self.grid_scroll.winfo_children():
            w.destroy()

        loading_lbl = ctk.CTkLabel(self.grid_scroll, text="Sayfalar taranıyor ve önizlemeler oluşturuluyor...", font=ctk.CTkFont(size=13))
        loading_lbl.pack(pady=40)

        self.status_lbl.configure(text="Sayfalar yükleniyor...")
        self.progress_bar.set(0.1)

        def worker():
            try:
                info = PDFEngine.get_pdf_info(path)
                total = info["page_count"]
                loaded_pages = []

                for p in range(total):
                    base_thumb = PDFEngine.render_page_thumbnail(path, p, thumb_size=(130, 170))
                    loaded_pages.append({
                        "orig_idx": p,
                        "rot": 0,
                        "deleted": False,
                        "thumb_base": base_thumb
                    })
                    pct = 0.1 + (0.8 * (p + 1) / total)
                    self.after(0, lambda pr=pct: self.progress_bar.set(pr))

                self.after(0, lambda: self._on_pdf_loaded(loaded_pages, info))
            except Exception as e:
                self.after(0, lambda: self._on_load_error(str(e)))

        threading.Thread(target=worker, daemon=True).start()

    def _on_pdf_loaded(self, loaded_pages: List[Dict[str, Any]], info: Dict[str, Any]):
        self.pages_data = loaded_pages
        self.progress_bar.set(1.0)
        self.status_lbl.configure(text=f"Yüklendi: {info['filename']} ({info['page_count']} Sayfa)")
        self.info_lbl.configure(text=f"{info['filename']} ({info['page_count']} Sayfa)")

        self.rot_left_all_btn.configure(state="normal")
        self.rot_right_all_btn.configure(state="normal")
        self.reset_btn.configure(state="normal")
        self.save_btn.configure(state="normal")

        self._render_grid()

    def _on_load_error(self, err: str):
        self.progress_bar.set(0)
        self.status_lbl.configure(text="PDF yüklenemedi.")
        messagebox.showerror("Hata", f"PDF yüklenirken hata oluştu:\n{err}")

    def _render_grid(self):
        for w in self.grid_scroll.winfo_children():
            w.destroy()

        # Izgara oluşturma (4 kolonlu akış)
        columns = 4
        container = ctk.CTkFrame(self.grid_scroll, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=5, pady=5)

        for i in range(columns):
            container.grid_columnconfigure(i, weight=1)

        for idx, item in enumerate(self.pages_data):
            row = idx // columns
            col = idx % columns

            card = ctk.CTkFrame(
                container,
                fg_color=("white", "gray20") if not item["deleted"] else ("#FEE2E2", "#3A1B1B"),
                corner_radius=10,
                border_width=2,
                border_color=("gray85", "gray30") if not item["deleted"] else ("#EF4444", "#7F1D1D")
            )
            card.grid(row=row, column=col, padx=8, pady=8, sticky="nsew")
            item["card"] = card

            # Üst Bar: Sayfa No ve Döndürme Durumu
            card_top = ctk.CTkFrame(card, fg_color="transparent")
            card_top.pack(fill="x", padx=8, pady=(8, 4))

            p_title = ctk.CTkLabel(
                card_top,
                text=f"Sayfa {item['orig_idx'] + 1}",
                font=ctk.CTkFont(size=12, weight="bold")
            )
            p_title.pack(side="left")

            rot_lbl = ctk.CTkLabel(
                card_top,
                text=f"{item['rot']}°" if item["rot"] != 0 else "",
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color="#3B82F6"
            )
            rot_lbl.pack(side="right")
            item["rot_lbl"] = rot_lbl

            # Thumbnail Görseli
            thumb_img = self._get_rotated_thumb(item["thumb_base"], item["rot"])
            ctk_img = ctk.CTkImage(light_image=thumb_img, dark_image=thumb_img, size=thumb_img.size)
            item["ctk_img"] = ctk_img

            thumb_lbl = ctk.CTkLabel(card, image=ctk_img, text="")
            thumb_lbl.pack(padx=8, pady=4)
            item["thumb_lbl"] = thumb_lbl

            # Alt Butonlar: ↺, ↻, 🗑
            actions_box = ctk.CTkFrame(card, fg_color="transparent")
            actions_box.pack(fill="x", padx=6, pady=(4, 8))

            rot_l = ctk.CTkButton(
                actions_box,
                text="↺",
                width=34,
                height=28,
                command=lambda i=idx: self._rotate_page(i, 270),
                font=ctk.CTkFont(size=13, weight="bold"),
                fg_color=("gray85", "gray28"),
                hover_color=("gray75", "gray35"),
                text_color=("gray10", "gray95")
            )
            rot_l.pack(side="left", padx=2)

            rot_r = ctk.CTkButton(
                actions_box,
                text="↻",
                width=34,
                height=28,
                command=lambda i=idx: self._rotate_page(i, 90),
                font=ctk.CTkFont(size=13, weight="bold"),
                fg_color=("gray85", "gray28"),
                hover_color=("gray75", "gray35"),
                text_color=("gray10", "gray95")
            )
            rot_r.pack(side="left", padx=2)

            del_btn = ctk.CTkButton(
                actions_box,
                text="Geri Al" if item["deleted"] else "🗑 Sil",
                width=50,
                height=28,
                command=lambda i=idx: self._toggle_delete(i),
                font=ctk.CTkFont(size=11, weight="bold"),
                fg_color=("#F59E0B", "#B45309") if item["deleted"] else ("#FEE2E2", "#7F1D1D"),
                hover_color=("#D97706", "#92400E") if item["deleted"] else ("#FCA5A5", "#991B1B"),
                text_color=("white", "white") if item["deleted"] else ("#DC2626", "#FCA5A5")
            )
            del_btn.pack(side="right", padx=2)
            item["del_btn"] = del_btn

    def _get_rotated_thumb(self, base_img: Image.Image, rot: int) -> Image.Image:
        if rot == 0:
            return base_img
        # Pillow rotate counter-clockwise
        return base_img.rotate(-rot, expand=True, resample=Image.Resampling.BICUBIC)

    def _rotate_page(self, index: int, angle: int):
        item = self.pages_data[index]
        item["rot"] = (item["rot"] + angle) % 360

        # UI güncelle
        item["rot_lbl"].configure(text=f"{item['rot']}°" if item["rot"] != 0 else "")
        new_thumb = self._get_rotated_thumb(item["thumb_base"], item["rot"])
        new_ctk = ctk.CTkImage(light_image=new_thumb, dark_image=new_thumb, size=new_thumb.size)
        item["ctk_img"] = new_ctk
        item["thumb_lbl"].configure(image=new_ctk)

    def _toggle_delete(self, index: int):
        item = self.pages_data[index]
        item["deleted"] = not item["deleted"]

        if item["deleted"]:
            item["card"].configure(
                fg_color=("#FEE2E2", "#3A1B1B"),
                border_color=("#EF4444", "#7F1D1D")
            )
            item["del_btn"].configure(
                text="Geri Al",
                fg_color=("#F59E0B", "#B45309"),
                hover_color=("#D97706", "#92400E"),
                text_color=("white", "white")
            )
        else:
            item["card"].configure(
                fg_color=("white", "gray20"),
                border_color=("gray85", "gray30")
            )
            item["del_btn"].configure(
                text="🗑 Sil",
                fg_color=("#FEE2E2", "#7F1D1D"),
                hover_color=("#FCA5A5", "#991B1B"),
                text_color=("#DC2626", "#FCA5A5")
            )

        active_count = sum(1 for p in self.pages_data if not p["deleted"])
        self.status_lbl.configure(text=f"Kalan Aktif Sayfa: {active_count}/{len(self.pages_data)}")

    def _rotate_all(self, angle: int):
        for idx in range(len(self.pages_data)):
            self._rotate_page(idx, angle)

    def _reset_all(self):
        for idx, item in enumerate(self.pages_data):
            item["rot"] = 0
            if item["deleted"]:
                self._toggle_delete(idx)
            else:
                item["rot_lbl"].configure(text="")
                new_ctk = ctk.CTkImage(light_image=item["thumb_base"], dark_image=item["thumb_base"], size=item["thumb_base"].size)
                item["thumb_lbl"].configure(image=new_ctk)
        self.status_lbl.configure(text="Tüm değişiklikler sıfırlandı.")

    def _start_save(self):
        if not self.current_pdf_path or not self.pages_data:
            return

        ops = []
        for item in self.pages_data:
            if not item["deleted"]:
                ops.append({
                    "orig_idx": item["orig_idx"],
                    "rotation_add": item["rot"]
                })

        if not ops:
            messagebox.showwarning("Uyarı", "Tüm sayfalar silinmiş! En az 1 sayfa kalmalıdır.")
            return

        out_path = filedialog.asksaveasfilename(
            title="Düzenlenen PDF'i Kaydet",
            defaultextension=".pdf",
            filetypes=[("PDF Dosyası", "*.pdf")],
            initialfile=f"{os.path.splitext(os.path.basename(self.current_pdf_path))[0]}_duzenlendi.pdf"
        )
        if not out_path:
            return

        self.save_btn.configure(state="disabled")

        def run_organize():
            try:
                def progress_cb(pct, msg):
                    self.after(0, lambda: self.progress_bar.set(pct))
                    self.after(0, lambda: self.status_lbl.configure(text=msg))

                count = PDFEngine.organize_pdf(self.current_pdf_path, ops, out_path, progress_cb)
                self.after(0, lambda: self._on_save_success(out_path, count))
            except Exception as e:
                self.after(0, lambda: self._on_save_error(str(e)))

        threading.Thread(target=run_organize, daemon=True).start()

    def _on_save_success(self, output_path: str, count: int):
        self.save_btn.configure(state="normal")
        self.progress_bar.set(1.0)
        self.status_lbl.configure(text=f"Kaydedildi ({count} sayfa)")
        ActionNotificationDialog(
            self.winfo_toplevel(),
            title="Kayıt Başarılı!",
            message=f"Düzenlenen PDF belgesi ({count} sayfa) başarıyla kaydedildi:\n\n{output_path}",
            target_path=output_path,
            is_success=True
        )

    def _on_save_error(self, err: str):
        self.save_btn.configure(state="normal")
        self.progress_bar.set(0)
        self.status_lbl.configure(text="Kayıt sırasında hata oluştu.")
        messagebox.showerror("Hata", f"PDF kaydedilirken hata oluştu:\n{err}")


# ==============================================================================
# 4. SEKME: PDF → GÖRSEL (PdfToImageView)
# ==============================================================================
class PdfToImageView(ctk.CTkFrame):
    """PDF Sayfalarını Yüksek DPI Görsellere Dönüştürme Sekmesi."""

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.current_pdf: Optional[Dict[str, Any]] = None

        self._create_ui()

    def _create_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=25, pady=(20, 10))

        title = ctk.CTkLabel(header, text="PDF → Görsel Dönüştürücü", font=ctk.CTkFont(size=22, weight="bold"))
        title.pack(anchor="w")

        subtitle = ctk.CTkLabel(
            header,
            text="PDF sayfalarını yüksek çözünürlüklü PNG veya JPG görselleri olarak dışa aktarın.",
            font=ctk.CTkFont(size=13),
            text_color=("gray50", "gray70")
        )
        subtitle.pack(anchor="w", pady=(2, 0))

        # PDF Seçim Alanı
        drop_frame = ctk.CTkFrame(self, fg_color=("gray90", "gray17"), corner_radius=12, border_width=2, border_color=("gray75", "gray28"))
        drop_frame.pack(fill="x", padx=25, pady=10)

        self.drop_lbl = ctk.CTkLabel(
            drop_frame,
            text="📄 Dönüştürülecek PDF Dosyasını Buraya Sürükleyin\nveya butona tıklayarak seçin",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("gray40", "gray80")
        )
        self.drop_lbl.pack(pady=(16, 8))

        select_btn = ctk.CTkButton(
            drop_frame,
            text="PDF Dosyası Seç",
            command=self._browse_pdf,
            font=ctk.CTkFont(size=13, weight="bold"),
            height=36,
            fg_color="#3B82F6",
            hover_color="#2563EB"
        )
        select_btn.pack(pady=(0, 16))

        if HAS_DND:
            try:
                drop_frame.drop_target_register(DND_FILES)
                drop_frame.dnd_bind("<<Drop>>", self._on_drop)
                self.drop_lbl.drop_target_register(DND_FILES)
                self.drop_lbl.dnd_bind("<<Drop>>", self._on_drop)
            except Exception:
                pass

        # Ayarlar Kartı
        settings = ctk.CTkFrame(self, fg_color=("white", "gray17"), corner_radius=12)
        settings.pack(fill="x", padx=25, pady=10)

        ctk.CTkLabel(settings, text="Dönüştürme Ayarları", font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w", padx=20, pady=(15, 12))

        # Format ve DPI Satırı
        row1 = ctk.CTkFrame(settings, fg_color="transparent")
        row1.pack(fill="x", padx=20, pady=6)

        # Görsel Formatı
        fmt_box = ctk.CTkFrame(row1, fg_color="transparent")
        fmt_box.pack(side="left", padx=(0, 30))

        ctk.CTkLabel(fmt_box, text="Görsel Formatı:", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", pady=(0, 4))
        self.format_menu = ctk.CTkSegmentedButton(
            fmt_box,
            values=["PNG (Kayıpsız)", "JPG (Yüksek Kalite)"],
            font=ctk.CTkFont(size=12)
        )
        self.format_menu.set("PNG (Kayıpsız)")
        self.format_menu.pack(anchor="w")

        # DPI Kalite Seçimi
        dpi_box = ctk.CTkFrame(row1, fg_color="transparent")
        dpi_box.pack(side="left")

        ctk.CTkLabel(dpi_box, text="Çözünürlük (Kalite):", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", pady=(0, 4))
        self.dpi_menu = ctk.CTkSegmentedButton(
            dpi_box,
            values=["150 DPI (Standart)", "300 DPI (Baskı Kalitesi)", "600 DPI (Ultra)"],
            font=ctk.CTkFont(size=12)
        )
        self.dpi_menu.set("300 DPI (Baskı Kalitesi)")
        self.dpi_menu.pack(anchor="w")

        # Sayfa Aralığı
        row2 = ctk.CTkFrame(settings, fg_color="transparent")
        row2.pack(fill="x", padx=20, pady=12)

        ctk.CTkLabel(row2, text="Sayfa Seçimi:", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", pady=(0, 4))

        self.page_opt_var = tk.StringVar(value="all")

        radio_row = ctk.CTkFrame(row2, fg_color="transparent")
        radio_row.pack(fill="x")

        self.r_all = ctk.CTkRadioButton(radio_row, text="Tüm Sayfalar", value="all", variable=self.page_opt_var, font=ctk.CTkFont(size=13))
        self.r_all.pack(side="left", padx=(0, 20))

        self.r_custom = ctk.CTkRadioButton(radio_row, text="Belirli Sayfa Aralığı:", value="custom", variable=self.page_opt_var, font=ctk.CTkFont(size=13))
        self.r_custom.pack(side="left", padx=(0, 10))

        self.custom_pages_entry = ctk.CTkEntry(radio_row, placeholder_text="Örn: 1-5, 8", width=180, font=ctk.CTkFont(size=13))
        self.custom_pages_entry.pack(side="left")

        # Hedef Klasör Satırı
        row3 = ctk.CTkFrame(settings, fg_color="transparent")
        row3.pack(fill="x", padx=20, pady=(6, 18))

        ctk.CTkLabel(row3, text="Hedef Kayıt Klasörü:", font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", pady=(0, 4))

        dir_box = ctk.CTkFrame(row3, fg_color="transparent")
        dir_box.pack(fill="x")

        self.out_dir_entry = ctk.CTkEntry(dir_box, placeholder_text="Görsellerin kaydedileceği klasör...", font=ctk.CTkFont(size=13))
        self.out_dir_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))

        dir_btn = ctk.CTkButton(
            dir_box,
            text="Klasör Seç",
            command=self._browse_output_dir,
            font=ctk.CTkFont(size=13),
            width=110
        )
        dir_btn.pack(side="right")

        # Alt Eylem Barı
        bottom_frame = ctk.CTkFrame(self, fg_color=("gray90", "gray17"), corner_radius=12)
        bottom_frame.pack(fill="x", padx=25, pady=(15, 20), side="bottom")

        prog_box = ctk.CTkFrame(bottom_frame, fg_color="transparent")
        prog_box.pack(side="left", fill="both", expand=True, padx=16, pady=12)

        self.status_lbl = ctk.CTkLabel(prog_box, text="Dönüştürmek için PDF dosyası ve hedef klasör seçin.", font=ctk.CTkFont(size=12), text_color=("gray40", "gray70"), anchor="w")
        self.status_lbl.pack(fill="x", pady=(0, 4))

        self.progress_bar = ctk.CTkProgressBar(prog_box, height=10)
        self.progress_bar.pack(fill="x")
        self.progress_bar.set(0)

        self.convert_btn = ctk.CTkButton(
            bottom_frame,
            text="🖼️ Görsellere Dönüştür",
            command=self._start_convert,
            font=ctk.CTkFont(size=14, weight="bold"),
            height=42,
            fg_color="#3B82F6",
            hover_color="#2563EB"
        )
        self.convert_btn.pack(side="right", padx=16, pady=12)

    def _browse_pdf(self):
        path = filedialog.askopenfilename(
            title="Dönüştürülecek PDF'i Seçin",
            filetypes=[("PDF Dosyaları", "*.pdf")]
        )
        if path:
            self._load_pdf(path)

    def _on_drop(self, event):
        files = parse_dnd_event(event.data, self)
        pdf_files = [f for f in files if f.lower().endswith(".pdf")]
        if pdf_files:
            self._load_pdf(pdf_files[0])

    def _load_pdf(self, path: str):
        try:
            info = PDFEngine.get_pdf_info(path)
            self.current_pdf = info
            self.drop_lbl.configure(
                text=f"📄 {info['filename']}\n{info['page_count']} Sayfa  •  {info['size_str']}"
            )
            # Varsayılan çıktı klasörü olarak dosyanın yanındaki klasörü öner
            default_out = os.path.join(os.path.dirname(path), f"{os.path.splitext(info['filename'])[0]}_gorseller")
            self.out_dir_entry.delete(0, "end")
            self.out_dir_entry.insert(0, default_out)
            self.status_lbl.configure(text=f"PDF seçildi: {info['filename']}")
        except Exception as e:
            messagebox.showerror("Hata", f"PDF yüklenemedi:\n{e}")

    def _browse_output_dir(self):
        d = filedialog.askdirectory(title="Görsellerin Kaydedileceği Klasörü Seçin")
        if d:
            self.out_dir_entry.delete(0, "end")
            self.out_dir_entry.insert(0, d)

    def _start_convert(self):
        if not self.current_pdf:
            messagebox.showwarning("Uyarı", "Lütfen önce bir PDF dosyası seçin!")
            return

        out_dir = self.out_dir_entry.get().strip()
        if not out_dir:
            messagebox.showwarning("Uyarı", "Lütfen geçerli bir hedef kayıt klasörü belirleyin!")
            return

        # Format
        fmt = "png" if "PNG" in self.format_menu.get() else "jpg"

        # DPI
        dpi_str = self.dpi_menu.get()
        if "150" in dpi_str:
            dpi = 150
        elif "600" in dpi_str:
            dpi = 600
        else:
            dpi = 300

        # Sayfalar
        max_p = self.current_pdf["page_count"]
        page_indices = None
        if self.page_opt_var.get() == "custom":
            c_str = self.custom_pages_entry.get().strip()
            if not c_str:
                messagebox.showwarning("Uyarı", "Lütfen dönüştürülecek sayfa aralığını girin!")
                return
            page_indices = parse_page_ranges(c_str, max_p)
            if not page_indices:
                messagebox.showerror("Hata", "Geçerli sayfa numarası bulunamadı!")
                return

        self.convert_btn.configure(state="disabled")
        pdf_path = self.current_pdf["path"]

        def run_conv():
            try:
                def progress_cb(pct, msg):
                    self.after(0, lambda: self.progress_bar.set(pct))
                    self.after(0, lambda: self.status_lbl.configure(text=msg))

                files = PDFEngine.pdf_to_images(
                    pdf_path,
                    out_dir,
                    img_format=fmt,
                    dpi=dpi,
                    page_indices=page_indices,
                    progress_callback=progress_cb
                )
                self.after(0, lambda: self._on_conv_success(out_dir, len(files), fmt.upper()))
            except Exception as e:
                self.after(0, lambda: self._on_conv_error(str(e)))

        threading.Thread(target=run_conv, daemon=True).start()

    def _on_conv_success(self, out_dir: str, count: int, fmt: str):
        self.convert_btn.configure(state="normal")
        self.progress_bar.set(1.0)
        self.status_lbl.configure(text=f"Tamamlandı ({count} adet {fmt} görseli)")
        ActionNotificationDialog(
            self.winfo_toplevel(),
            title="Dönüştürme Başarılı!",
            message=f"PDF sayfalarından toplam {count} adet yüksek kaliteli {fmt} görseli oluşturuldu.\n\nKlasör: {out_dir}",
            target_path=out_dir,
            is_success=True
        )

    def _on_conv_error(self, err: str):
        self.convert_btn.configure(state="normal")
        self.progress_bar.set(0)
        self.status_lbl.configure(text="Hata oluştu.")
        messagebox.showerror("Hata", f"Görsellere dönüştürülürken hata oluştu:\n{err}")


# ==============================================================================
# 5. SEKME: GÖRSELLERDEN PDF OLUŞTUR (ImagesToPdfView)
# ==============================================================================
class ImagesToPdfView(ctk.CTkFrame):
    """Görselleri Sıralayıp Tek PDF Dokümanında Birleştirme Sekmesi."""

    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        # Her görsel: {"path": str, "name": str, "size_str": str, "res_str": str, "thumb": Image}
        self.images_data: List[Dict[str, Any]] = []

        self._create_ui()

    def _create_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=25, pady=(20, 10))

        title = ctk.CTkLabel(header, text="Görsellerden PDF Oluştur", font=ctk.CTkFont(size=22, weight="bold"))
        title.pack(anchor="w")

        subtitle = ctk.CTkLabel(
            header,
            text="Fotoğraflarınızı, taranmış belgelerinizi veya grafiklerinizi tek bir PDF belgesi veya albümü haline getirin.",
            font=ctk.CTkFont(size=13),
            text_color=("gray50", "gray70")
        )
        subtitle.pack(anchor="w", pady=(2, 0))

        # Drop Zone / Butonlar
        drop_frame = ctk.CTkFrame(self, fg_color=("gray90", "gray17"), corner_radius=12, border_width=2, border_color=("gray75", "gray28"))
        drop_frame.pack(fill="x", padx=25, pady=10)

        self.drop_lbl = ctk.CTkLabel(
            drop_frame,
            text="🖼️ Görselleri Buraya Sürükleyip Bırakın (PNG, JPG, JPEG, WEBP)\nveya aşağıdaki butona tıklayarak seçin",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=("gray40", "gray80")
        )
        self.drop_lbl.pack(pady=(16, 10))

        btn_box = ctk.CTkFrame(drop_frame, fg_color="transparent")
        btn_box.pack(pady=(0, 16))

        add_btn = ctk.CTkButton(
            btn_box,
            text="+ Görseller Ekle",
            command=self._browse_images,
            font=ctk.CTkFont(size=13, weight="bold"),
            height=36,
            fg_color="#3B82F6",
            hover_color="#2563EB"
        )
        add_btn.pack(side="left", padx=8)

        clear_btn = ctk.CTkButton(
            btn_box,
            text="Listeyi Temizle",
            command=self._clear_list,
            font=ctk.CTkFont(size=13),
            height=36,
            fg_color=("gray75", "gray30"),
            hover_color=("gray65", "gray40"),
            text_color=("gray10", "gray95")
        )
        clear_btn.pack(side="left", padx=8)

        if HAS_DND:
            try:
                drop_frame.drop_target_register(DND_FILES)
                drop_frame.dnd_bind("<<Drop>>", self._on_drop)
                self.drop_lbl.drop_target_register(DND_FILES)
                self.drop_lbl.dnd_bind("<<Drop>>", self._on_drop)
            except Exception:
                pass

        # Ayarlar Çubuğu (Sayfa Boyutu)
        settings_bar = ctk.CTkFrame(self, fg_color=("white", "gray17"), corner_radius=10)
        settings_bar.pack(fill="x", padx=25, pady=6)

        ctk.CTkLabel(settings_bar, text="Sayfa Boyutu Seçeneği:", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left", padx=(15, 12), pady=10)

        self.page_size_menu = ctk.CTkSegmentedButton(
            settings_bar,
            values=["Orijinal Görsel Boyutu", "A4 Dikey (Sayfaya Sığdır)", "A4 Yatay (Sayfaya Sığdır)"],
            font=ctk.CTkFont(size=12)
        )
        self.page_size_menu.set("A4 Dikey (Sayfaya Sığdır)")
        self.page_size_menu.pack(side="left", padx=5, pady=10)

        self.count_lbl = ctk.CTkLabel(settings_bar, text="0 Görsel Seçili", font=ctk.CTkFont(size=12), text_color=("gray50", "gray70"))
        self.count_lbl.pack(side="right", padx=15)

        # Görsel Sıralama Listesi
        self.scroll_list = ctk.CTkScrollableFrame(self, fg_color=("gray95", "gray14"), corner_radius=10)
        self.scroll_list.pack(fill="both", expand=True, padx=25, pady=5)

        self.empty_lbl = ctk.CTkLabel(self.scroll_list, text="Henüz görsel eklenmedi.", font=ctk.CTkFont(size=13), text_color="gray50")
        self.empty_lbl.pack(pady=40)

        # Alt Eylem Barı
        bottom_frame = ctk.CTkFrame(self, fg_color=("gray90", "gray17"), corner_radius=12)
        bottom_frame.pack(fill="x", padx=25, pady=(10, 20), side="bottom")

        prog_box = ctk.CTkFrame(bottom_frame, fg_color="transparent")
        prog_box.pack(side="left", fill="both", expand=True, padx=16, pady=12)

        self.status_lbl = ctk.CTkLabel(prog_box, text="Görselleri ekleyin ve sıralayın.", font=ctk.CTkFont(size=12), text_color=("gray40", "gray70"), anchor="w")
        self.status_lbl.pack(fill="x", pady=(0, 4))

        self.progress_bar = ctk.CTkProgressBar(prog_box, height=10)
        self.progress_bar.pack(fill="x")
        self.progress_bar.set(0)

        self.create_pdf_btn = ctk.CTkButton(
            bottom_frame,
            text="📑 PDF Olarak Oluştur ve Kaydet",
            command=self._start_create_pdf,
            font=ctk.CTkFont(size=14, weight="bold"),
            height=42,
            fg_color="#10B981",
            hover_color="#059669"
        )
        self.create_pdf_btn.pack(side="right", padx=16, pady=12)

    def _browse_images(self):
        paths = filedialog.askopenfilenames(
            title="Görselleri Seçin",
            filetypes=[("Görsel Dosyaları", "*.png *.jpg *.jpeg *.webp *.bmp")]
        )
        if paths:
            self._add_images(list(paths))

    def _on_drop(self, event):
        files = parse_dnd_event(event.data, self)
        valid_exts = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
        img_files = [f for f in files if os.path.splitext(f)[1].lower() in valid_exts]
        if img_files:
            self._add_images(img_files)
        else:
            messagebox.showinfo("Bilgi", "Lütfen desteklenen formatlarda (PNG, JPG, WEBP, BMP) görsel dosyaları sürükleyin.")

    def _add_images(self, paths: List[str]):
        new_items = []
        for p in paths:
            if any(item["path"] == p for item in self.images_data):
                continue
            try:
                with Image.open(p) as img:
                    w, h = img.size
                    # Hızlı küçük resim kopyası
                    thumb = img.copy()
                    thumb.thumbnail((70, 70), Image.Resampling.LANCZOS)

                f_size = os.path.getsize(p)
                new_items.append({
                    "path": p,
                    "name": os.path.basename(p),
                    "size_str": format_bytes(f_size),
                    "res_str": f"{w} × {h} px",
                    "thumb": thumb
                })
            except Exception as e:
                print(f"Görsel açılamadı: {p}, {e}")

        if new_items:
            self.images_data.extend(new_items)
            self._refresh_list_ui()

    def _refresh_list_ui(self):
        for w in self.scroll_list.winfo_children():
            w.destroy()

        self.count_lbl.configure(text=f"{len(self.images_data)} Görsel Seçili")

        if not self.images_data:
            empty = ctk.CTkLabel(self.scroll_list, text="Henüz görsel eklenmedi.", font=ctk.CTkFont(size=13), text_color="gray50")
            empty.pack(pady=40)
            return

        for idx, item in enumerate(self.images_data):
            row = ctk.CTkFrame(self.scroll_list, fg_color=("white", "gray20"), corner_radius=8)
            row.pack(fill="x", pady=4, padx=5)

            # Sıra No Rozeti
            idx_badge = ctk.CTkLabel(
                row,
                text=str(idx + 1),
                width=28,
                height=28,
                corner_radius=14,
                fg_color=("#E0E7FF", "#312E81"),
                text_color=("#4338CA", "#A5B4FC"),
                font=ctk.CTkFont(size=12, weight="bold")
            )
            idx_badge.pack(side="left", padx=(10, 8), pady=8)

            # Thumbnail
            ctk_thumb = ctk.CTkImage(light_image=item["thumb"], dark_image=item["thumb"], size=item["thumb"].size)
            thumb_lbl = ctk.CTkLabel(row, image=ctk_thumb, text="")
            thumb_lbl.pack(side="left", padx=(0, 10))

            # Dosya Bilgisi
            info_frame = ctk.CTkFrame(row, fg_color="transparent")
            info_frame.pack(side="left", fill="both", expand=True, pady=6)

            name_lbl = ctk.CTkLabel(info_frame, text=item["name"], font=ctk.CTkFont(size=13, weight="bold"), anchor="w")
            name_lbl.pack(fill="x")

            sub_lbl = ctk.CTkLabel(
                info_frame,
                text=f"{item['res_str']}  •  {item['size_str']}  •  {item['path']}",
                font=ctk.CTkFont(size=11),
                text_color=("gray50", "gray65"),
                anchor="w"
            )
            sub_lbl.pack(fill="x")

            # Butonlar (Yukarı, Aşağı, Sil)
            btn_frame = ctk.CTkFrame(row, fg_color="transparent")
            btn_frame.pack(side="right", padx=10)

            up_btn = ctk.CTkButton(
                btn_frame,
                text="▲",
                width=32,
                height=30,
                command=lambda i=idx: self._move_item(i, -1),
                fg_color=("gray85", "gray28"),
                hover_color=("gray75", "gray35"),
                text_color=("gray10", "gray95")
            )
            up_btn.pack(side="left", padx=2)
            if idx == 0:
                up_btn.configure(state="disabled")

            down_btn = ctk.CTkButton(
                btn_frame,
                text="▼",
                width=32,
                height=30,
                command=lambda i=idx: self._move_item(i, 1),
                fg_color=("gray85", "gray28"),
                hover_color=("gray75", "gray35"),
                text_color=("gray10", "gray95")
            )
            down_btn.pack(side="left", padx=2)
            if idx == len(self.images_data) - 1:
                down_btn.configure(state="disabled")

            del_btn = ctk.CTkButton(
                btn_frame,
                text="✕",
                width=32,
                height=30,
                command=lambda i=idx: self._remove_item(i),
                fg_color=("#FEE2E2", "#7F1D1D"),
                hover_color=("#FCA5A5", "#991B1B"),
                text_color=("#DC2626", "#FCA5A5")
            )
            del_btn.pack(side="left", padx=(6, 2))

    def _move_item(self, index: int, delta: int):
        target = index + delta
        if 0 <= target < len(self.images_data):
            self.images_data[index], self.images_data[target] = self.images_data[target], self.images_data[index]
            self._refresh_list_ui()

    def _remove_item(self, index: int):
        if 0 <= index < len(self.images_data):
            self.images_data.pop(index)
            self._refresh_list_ui()

    def _clear_list(self):
        if self.images_data:
            self.images_data.clear()
            self._refresh_list_ui()

    def _start_create_pdf(self):
        if not self.images_data:
            messagebox.showwarning("Uyarı", "Lütfen en az bir görsel ekleyin!")
            return

        out_path = filedialog.asksaveasfilename(
            title="Görsellerden Oluşturulacak PDF'i Kaydet",
            defaultextension=".pdf",
            filetypes=[("PDF Dosyası", "*.pdf")],
            initialfile="gorsel_katalogu.pdf"
        )
        if not out_path:
            return

        choice = self.page_size_menu.get()
        if "Dikey" in choice:
            mode = "a4_portrait"
        elif "Yatay" in choice:
            mode = "a4_landscape"
        else:
            mode = "original"

        self.create_pdf_btn.configure(state="disabled")
        image_paths = [item["path"] for item in self.images_data]

        def run_create():
            try:
                def progress_cb(pct, msg):
                    self.after(0, lambda: self.progress_bar.set(pct))
                    self.after(0, lambda: self.status_lbl.configure(text=msg))

                page_count = PDFEngine.images_to_pdf(image_paths, out_path, page_size_mode=mode, progress_callback=progress_cb)
                self.after(0, lambda: self._on_success(out_path, page_count))
            except Exception as e:
                self.after(0, lambda: self._on_error(str(e)))

        threading.Thread(target=run_create, daemon=True).start()

    def _on_success(self, output_path: str, count: int):
        self.create_pdf_btn.configure(state="normal")
        self.progress_bar.set(1.0)
        self.status_lbl.configure(text=f"Tamamlandı ({count} sayfalık PDF)")
        ActionNotificationDialog(
            self.winfo_toplevel(),
            title="PDF Oluşturuldu!",
            message=f"{count} adet görsel başarıyla tek bir PDF dosyası haline getirildi.\n\nKonum: {output_path}",
            target_path=output_path,
            is_success=True
        )

    def _on_error(self, err: str):
        self.create_pdf_btn.configure(state="normal")
        self.progress_bar.set(0)
        self.status_lbl.configure(text="Hata oluştu.")
        messagebox.showerror("Hata", f"PDF oluşturulurken hata meydana geldi:\n{err}")
