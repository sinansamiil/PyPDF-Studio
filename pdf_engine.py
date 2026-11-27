"""
PyPDF Studio - PDF İşleme Motoru (pdf_engine.py)
Arayüzden bağımsız çalışan, yüksek performanslı PyMuPDF (pymupdf / fitz) ve Pillow tabanlı
PDF birleştirme, bölme, sayfa organize etme, görsel dönüştürme motoru.
"""

import os
import re
from typing import List, Dict, Any, Callable, Optional, Tuple
import pymupdf as fitz
from PIL import Image, ImageTk


def format_bytes(size: int) -> str:
    """Bayt cinsinden dosya boyutunu okunabilir formata dönüştürür."""
    if size < 1024:
        return f"{size} B"
    elif size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    elif size < 1024 * 1024 * 1024:
        return f"{size / (1024 * 1024):.1f} MB"
    else:
        return f"{size / (1024 * 1024 * 1024):.2f} GB"


def parse_page_ranges(range_str: str, max_pages: int) -> List[int]:
    """
    '1, 3, 5-8' şeklindeki sayfa aralık dizgesini 0-indeksli sayfa listesine dönüştürür.
    Geçersiz girişleri eler, 1-max_pages sınırlarını denetler.
    """
    if not range_str or not range_str.strip():
        return []

    pages: List[int] = []
    # Virgülle ve boşlukla ayrılmış parçaları ayıkla
    parts = [p.strip() for p in range_str.split(",") if p.strip()]

    for part in parts:
        if "-" in part:
            bounds = part.split("-")
            if len(bounds) == 2:
                try:
                    start = int(bounds[0].strip())
                    end = int(bounds[1].strip())
                    if start <= end:
                        for p in range(start, end + 1):
                            if 1 <= p <= max_pages and (p - 1) not in pages:
                                pages.append(p - 1)
                except ValueError:
                    continue
        else:
            try:
                p = int(part)
                if 1 <= p <= max_pages and (p - 1) not in pages:
                    pages.append(p - 1)
            except ValueError:
                continue

    return pages


class PDFEngine:
    """PDF ve Görsel operasyonlarını yürüten ana motor sınıfı."""

    @staticmethod
    def get_pdf_info(filepath: str) -> Dict[str, Any]:
        """PDF dosyasının temel meta verilerini ve sayfa sayısını döndürür."""
        if not os.path.isfile(filepath):
            raise FileNotFoundError(f"Dosya bulunamadı: {filepath}")

        file_size = os.path.getsize(filepath)
        size_str = format_bytes(file_size)

        try:
            doc = fitz.open(filepath)
            page_count = len(doc)
            is_encrypted = doc.is_encrypted
            doc.close()
        except Exception as e:
            raise ValueError(f"PDF dosyası okunamadı veya bozuk: {str(e)}")

        return {
            "path": filepath,
            "filename": os.path.basename(filepath),
            "size_bytes": file_size,
            "size_str": size_str,
            "page_count": page_count,
            "is_encrypted": is_encrypted
        }

    @staticmethod
    def render_page_thumbnail(
        filepath_or_doc: Any,
        page_num: int,
        thumb_size: Tuple[int, int] = (150, 200),
        extra_rotation: int = 0
    ) -> Image.Image:
        """
        Belirtilen PDF sayfasının Pillow Image thumbnail'ini üretir.
        filepath_or_doc: dosya yolu (str) veya açık fitz.Document
        """
        doc_opened_here = False
        if isinstance(filepath_or_doc, str):
            doc = fitz.open(filepath_or_doc)
            doc_opened_here = True
        else:
            doc = filepath_or_doc

        try:
            if page_num < 0 or page_num >= len(doc):
                raise IndexError(f"Geçersiz sayfa numarası: {page_num + 1}")

            page = doc[page_num]

            # 72 DPI önizleme için yeterli ve aşırı hızlıdır
            rect = page.rect
            # En boy oranına göre ölçek hesabı
            scale = min(thumb_size[0] / max(rect.width, 1), thumb_size[1] / max(rect.height, 1)) * 1.5
            mat = fitz.Matrix(scale, scale)

            pix = page.get_pixmap(matrix=mat, alpha=False)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

            if extra_rotation != 0:
                # Pillow saat yönünün tersine çevirir, o yüzden -rotation
                img = img.rotate(-extra_rotation, expand=True, resample=Image.Resampling.BICUBIC)

            img.thumbnail(thumb_size, Image.Resampling.LANCZOS)
            return img
        finally:
            if doc_opened_here:
                doc.close()

    @staticmethod
    def merge_pdfs(
        file_paths: List[str],
        output_path: str,
        progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> int:
        """
        Verilen PDF dosyalarını sırasıyla tek bir PDF dosyasında birleştirir.
        Dönüş: Toplam birleştirilen sayfa sayısı.
        """
        if not file_paths:
            raise ValueError("Birleştirilecek dosya seçilmedi!")

        merged_doc = fitz.open()
        total_files = len(file_paths)
        total_pages = 0

        try:
            for idx, fpath in enumerate(file_paths):
                if progress_callback:
                    pct = idx / total_files
                    msg = f"Dosya işleniyor ({idx + 1}/{total_files}): {os.path.basename(fpath)}"
                    progress_callback(pct, msg)

                src = fitz.open(fpath)
                total_pages += len(src)
                merged_doc.insert_pdf(src)
                src.close()

            if progress_callback:
                progress_callback(0.95, "Belge optimize ediliyor ve kaydediliyor...")

            os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
            merged_doc.save(output_path, garbage=3, deflate=True)

            if progress_callback:
                progress_callback(1.0, f"Başarıyla tamamlandı! Toplam {total_pages} sayfa birleştirildi.")

            return total_pages
        finally:
            merged_doc.close()

    @staticmethod
    def extract_pages(
        input_path: str,
        page_indices: List[int],
        output_path: str,
        progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> int:
        """
        Seçilen sayfa indekslerini (0-tabanlı) yeni bir PDF olarak kaydeder.
        """
        if not page_indices:
            raise ValueError("Ayıklanacak sayfa belirtilmedi!")

        src_doc = fitz.open(input_path)
        out_doc = fitz.open()

        try:
            total = len(page_indices)
            for idx, p in enumerate(page_indices):
                if progress_callback:
                    pct = idx / total
                    progress_callback(pct, f"Sayfa aktarılıyor: {p + 1} ({idx + 1}/{total})")
                out_doc.insert_pdf(src_doc, from_page=p, to_page=p)

            if progress_callback:
                progress_callback(0.95, "Yeni PDF kaydediliyor...")

            os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
            out_doc.save(output_path, garbage=3, deflate=True)

            if progress_callback:
                progress_callback(1.0, f"Tamamlandı! {total} sayfa ayıklandı.")

            return total
        finally:
            src_doc.close()
            out_doc.close()

    @staticmethod
    def split_all_pages(
        input_path: str,
        output_dir: str,
        progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> List[str]:
        """
        PDF'in her bir sayfasını ayrı bir PDF dosyası olarak dışa aktarır.
        Çıktı dosyalarının listesini döner.
        """
        src_doc = fitz.open(input_path)
        base_name = os.path.splitext(os.path.basename(input_path))[0]
        total_pages = len(src_doc)
        created_files = []

        os.makedirs(output_dir, exist_ok=True)

        try:
            for p in range(total_pages):
                if progress_callback:
                    pct = p / total_pages
                    progress_callback(pct, f"Sayfa bölünüyor: {p + 1}/{total_pages}")

                out_doc = fitz.open()
                out_doc.insert_pdf(src_doc, from_page=p, to_page=p)
                out_filename = os.path.join(output_dir, f"{base_name}_sayfa_{p + 1}.pdf")
                out_doc.save(out_filename, garbage=3, deflate=True)
                out_doc.close()
                created_files.append(out_filename)

            if progress_callback:
                progress_callback(1.0, f"Tamamlandı! {total_pages} adet tek sayfalık PDF oluşturuldu.")

            return created_files
        finally:
            src_doc.close()

    @staticmethod
    def organize_pdf(
        input_path: str,
        page_operations: List[Dict[str, int]],
        output_path: str,
        progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> int:
        """
        Sayfa sıralama, döndürme ve silme işlemlerini uygular.
        page_operations: [{"orig_idx": int, "rotation_add": int}, ...]
        Dönüş: Kaydedilen sayfa sayısı.
        """
        if not page_operations:
            raise ValueError("Kaydedilecek en az 1 sayfa kalmalıdır!")

        src_doc = fitz.open(input_path)
        out_doc = fitz.open()

        try:
            total = len(page_operations)
            for idx, op in enumerate(page_operations):
                orig_idx = op["orig_idx"]
                rot_add = op.get("rotation_add", 0)

                if progress_callback:
                    pct = idx / total
                    progress_callback(pct, f"Sayfa organize ediliyor: {idx + 1}/{total}")

                # Sayfayı ekle
                out_doc.insert_pdf(src_doc, from_page=orig_idx, to_page=orig_idx)

                # Ek döndürmeyi uygula
                if rot_add != 0:
                    current_page = out_doc[-1]
                    new_rot = (current_page.rotation + rot_add) % 360
                    current_page.set_rotation(new_rot)

            if progress_callback:
                progress_callback(0.95, "Yeni PDF kaydediliyor...")

            os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
            out_doc.save(output_path, garbage=3, deflate=True)

            if progress_callback:
                progress_callback(1.0, f"Tamamlandı! {total} sayfa kaydedildi.")

            return total
        finally:
            src_doc.close()
            out_doc.close()

    @staticmethod
    def pdf_to_images(
        input_path: str,
        output_dir: str,
        img_format: str = "png",
        dpi: int = 300,
        page_indices: Optional[List[int]] = None,
        progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> List[str]:
        """
        PDF sayfalarını yüksek çözünürlüklü PNG veya JPG görsellerine dönüştürür.
        """
        src_doc = fitz.open(input_path)
        base_name = os.path.splitext(os.path.basename(input_path))[0]
        total_doc_pages = len(src_doc)

        if page_indices is None or len(page_indices) == 0:
            target_pages = list(range(total_doc_pages))
        else:
            target_pages = [p for p in page_indices if 0 <= p < total_doc_pages]

        if not target_pages:
            src_doc.close()
            raise ValueError("Dönüştürülecek geçerli sayfa bulunamadı!")

        os.makedirs(output_dir, exist_ok=True)
        fmt = img_format.lower().replace(".", "")
        if fmt not in ["png", "jpg", "jpeg"]:
            fmt = "png"

        zoom = dpi / 72.0
        mat = fitz.Matrix(zoom, zoom)
        created_images = []
        total = len(target_pages)

        try:
            for idx, p in enumerate(target_pages):
                if progress_callback:
                    pct = idx / total
                    progress_callback(pct, f"Sayfa görselleştiriliyor ({idx + 1}/{total}): Sayfa {p + 1} ({dpi} DPI)")

                page = src_doc[p]
                pix = page.get_pixmap(matrix=mat, alpha=(fmt == "png"))

                out_path = os.path.join(output_dir, f"{base_name}_sayfa_{p + 1:03d}.{fmt}")
                if fmt in ["jpg", "jpeg"]:
                    pix.save(out_path, jpg_quality=95)
                else:
                    pix.save(out_path)

                created_images.append(out_path)

            if progress_callback:
                progress_callback(1.0, f"Tamamlandı! {total} adet {fmt.upper()} görseli kaydedildi.")

            return created_images
        finally:
            src_doc.close()

    @staticmethod
    def images_to_pdf(
        image_paths: List[str],
        output_path: str,
        page_size_mode: str = "original",
        progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> int:
        """
        Birden fazla görseli tek bir PDF dokümanında birleştirir.
        page_size_mode:
            - 'original': Her sayfa görselin orijinal boyutunda açılır.
            - 'a4_portrait': A4 Dikey (595.3 x 841.9 pt), görsel sayfaya orantılı ortalanır.
            - 'a4_landscape': A4 Yatay (841.9 x 595.3 pt), görsel sayfaya orantılı ortalanır.
        """
        if not image_paths:
            raise ValueError("Dönüştürülecek görsel seçilmedi!")

        out_doc = fitz.open()
        total = len(image_paths)

        # Standart A4 boyutları (Point cinsinden: 72 dpi)
        A4_W, A4_H = 595.32, 841.92

        try:
            for idx, img_path in enumerate(image_paths):
                if not os.path.isfile(img_path):
                    continue

                if progress_callback:
                    pct = idx / total
                    progress_callback(pct, f"Görsel ekleniyor ({idx + 1}/{total}): {os.path.basename(img_path)}")

                # Pillow ile görsel boyutlarını al
                with Image.open(img_path) as pil_img:
                    orig_w, orig_h = pil_img.size

                if page_size_mode == "a4_portrait":
                    page_w, page_h = A4_W, A4_H
                    # Kenar boşlukları ile sığdır
                    margin = 36.0  # 0.5 inç boşluk
                    avail_w = page_w - (2 * margin)
                    avail_h = page_h - (2 * margin)

                    scale = min(avail_w / orig_w, avail_h / orig_h)
                    fit_w = orig_w * scale
                    fit_h = orig_h * scale

                    x0 = (page_w - fit_w) / 2
                    y0 = (page_h - fit_h) / 2
                    rect = fitz.Rect(x0, y0, x0 + fit_w, y0 + fit_h)

                    page = out_doc.new_page(width=page_w, height=page_h)
                    page.insert_image(rect, filename=img_path)

                elif page_size_mode == "a4_landscape":
                    page_w, page_h = A4_H, A4_W
                    margin = 36.0
                    avail_w = page_w - (2 * margin)
                    avail_h = page_h - (2 * margin)

                    scale = min(avail_w / orig_w, avail_h / orig_h)
                    fit_w = orig_w * scale
                    fit_h = orig_h * scale

                    x0 = (page_w - fit_w) / 2
                    y0 = (page_h - fit_h) / 2
                    rect = fitz.Rect(x0, y0, x0 + fit_w, y0 + fit_h)

                    page = out_doc.new_page(width=page_w, height=page_h)
                    page.insert_image(rect, filename=img_path)

                else:  # "original"
                    # Görselin piksel boyutunu 72 DPI varsayıp sayfa boyutuna çevir
                    page = out_doc.new_page(width=orig_w, height=orig_h)
                    rect = fitz.Rect(0, 0, orig_w, orig_h)
                    page.insert_image(rect, filename=img_path)

            if len(out_doc) == 0:
                raise ValueError("Hiçbir geçerli görsel eklenemedi!")

            if progress_callback:
                progress_callback(0.95, "PDF belgesi optimize edilip kaydediliyor...")

            os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
            out_doc.save(output_path, garbage=3, deflate=True)

            if progress_callback:
                progress_callback(1.0, f"Tamamlandı! {len(out_doc)} sayfalık PDF oluşturuldu.")

            return len(out_doc)
        finally:
            out_doc.close()
