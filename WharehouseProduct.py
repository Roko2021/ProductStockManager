import tkinter as tk
from tkinter import messagebox, ttk
import pyodbc
from datetime import datetime
import os

# ====== مكتبات إنشاء PDF ======
from reportlab.lib.pagesizes import A4
from reportlab.platypus import Table, TableStyle, SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

# ====== دعم العربية (تشكيل/اتجاه) ======
import arabic_reshaper
from bidi.algorithm import get_display


# ---------------------------------------
# دالة مساعدة: تجهيز النص العربي للعرض بشكل صحيح (RTL)
# ---------------------------------------
def ar(text: str) -> str:
    """إرجاع نص عربي مُشكّل ومُعاد ترتيبه للعرض من اليمين لليسار."""
    if text is None:
        return ""
    # حوّل لأي نص
    s = str(text)
    # بعض الحقول (تواريخ/أرقام) مش عايزين نقلبها
    # هنا نعتبر السلاسل التي لا تحتوي أحرف عربية نتركها كما هي
    if not any('\u0600' <= ch <= '\u06FF' for ch in s):
        return s
    try:
        return get_display(arabic_reshaper.reshape(s))
    except Exception:
        return s


# تسجيل خط Amiri-Bold (تأكد أن الملف amiri-bold.ttf بجوار السكربت)
try:
    pdfmetrics.registerFont(TTFont('Amiri-Bold', 'amiri-bold.ttf'))
except Exception as e:
    # لو الخط مش موجود، هنكمّل لكن ممكن العربية تظهر غلط
    pass


class ProductStockManager:
    def __init__(self, root):
        self.root = root
        self.root.title("إدارة مخزون المنتجات")
        self.root.geometry("1200x750")
        self.stock_entries = {}
        self.modified_entries = set()  # تتبع التعديلات
        self.data = []  # نخزن بيانات الجدول للطباعة

        self.setup_ui()
        self.load_products()

    def create_connection(self):
        try:
            conn = pyodbc.connect(
                "DRIVER={ODBC Driver 17 for SQL Server};"
                "SERVER=DESKTOP-U7C4QKT\\SQLEXPRESS;"   # عدّل حسب بيئتك
                "DATABASE=shop;"
                "UID=sa;"
                "PWD=010;"
                "TrustServerCertificate=yes;"
            )
            return conn
        except pyodbc.Error as e:
            messagebox.showerror("خطأ", f"لا يمكن الاتصال بقاعدة البيانات: {e}")
            return None

    # ====== سكرول ======
    def bind_mouse_wheel(self):
        self.canvas.bind("<MouseWheel>", self.on_mouse_wheel)
        self.scrollable_frame.bind("<MouseWheel>", self.on_mouse_wheel)
        for child in self.scrollable_frame.winfo_children():
            self.bind_mouse_wheel_to_child(child)
        self.canvas.bind("<Enter>", lambda e: self.canvas.focus_set())
        self.canvas.bind("<Leave>", lambda e: self.root.focus_set())

    def bind_mouse_wheel_to_child(self, widget):
        widget.bind("<MouseWheel>", self.on_mouse_wheel)
        for child in widget.winfo_children():
            self.bind_mouse_wheel_to_child(child)

    def on_mouse_wheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def on_canvas_configure_safe(self, event):
        self.canvas.itemconfig(self.canvas_window, width=event.width)

    # ====== أحداث وتعديل مخزون ======
    def on_stock_change(self, event, product_id):
        entry = self.stock_entries[product_id][0]
        current_value = entry.get().strip()
        try:
            if current_value:
                float(current_value)
            self.modified_entries.add(product_id)
            entry.config(bg="#FFF3CD")
            self.update_modified_label()
        except ValueError:
            entry.config(bg="#F8D7DA")

    def save_all_stock(self):
        if not self.modified_entries:
            messagebox.showinfo("معلومة", "لا توجد تعديلات للحفظ")
            return

        conn = self.create_connection()
        if conn is None:
            return

        try:
            cursor = conn.cursor()
            saved_count = 0
            errors = []
            for product_id in self.modified_entries:
                entry, update_label, product_name, category_name, old_stock = self.stock_entries[product_id]
                stock_text = entry.get().strip()

                if not stock_text:
                    continue

                try:
                    new_stock = float(stock_text)
                    if new_stock < 0:
                        errors.append(f"المخزون لا يمكن أن يكون سالباً: {product_name}")
                        continue

                    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                    # ✅ تحديث داخل Products_Main
                    cursor.execute(
                        "UPDATE Products_Main SET stock=?, updated_at=? WHERE id=?",
                        (new_stock, now, product_id)
                    )

                    update_label.config(text=now)
                    self.stock_entries[product_id] = (entry, update_label, product_name, category_name, new_stock)
                    entry.config(bg="white")
                    saved_count += 1

                except ValueError:
                    errors.append(f"قيمة غير صحيحة للمخزون: {product_name}")
                    continue

            conn.commit()

            if errors:
                error_msg = "\n".join(errors[:5])
                if len(errors) > 5:
                    error_msg += f"\nو{len(errors)-5} أخطاء أخرى..."
                messagebox.showerror("أخطاء", error_msg)

            if saved_count > 0:
                messagebox.showinfo("نجاح", f"تم حفظ {saved_count} منتج بنجاح")
                self.modified_entries.clear()
                self.update_modified_label()
            else:
                messagebox.showinfo("معلومة", "لم يتم حفظ أي منتج")

        except pyodbc.Error as e:
            messagebox.showerror("خطأ", f"خطأ في حفظ البيانات: {e}")
        finally:
            conn.close()

    # ====== واجهة المستخدم ======
    def setup_ui(self):
        title_frame = tk.Frame(self.root, bg="#f0f0f0", height=60)
        title_frame.pack(fill=tk.X, pady=(0, 10))
        title_frame.pack_propagate(False)

        title_label = tk.Label(title_frame, text="إدارة مخزون المنتجات",
                               font=("Arial", 18, "bold"), bg="#f0f0f0", fg="#2c3e50")
        title_label.pack(pady=20)

        main_frame = tk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=5)

        scroll_frame = tk.Frame(main_frame)
        scroll_frame.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(scroll_frame, bg="white")
        scrollbar = ttk.Scrollbar(scroll_frame, orient="vertical", command=self.canvas.yview)

        self.scrollable_frame = tk.Frame(self.canvas, bg="white")
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.canvas.bind("<Configure>", self.on_canvas_configure_safe)
        self.bind_mouse_wheel()

        self.header_frame = tk.Frame(self.scrollable_frame, bg="#34495e", height=50)
        self.header_frame.pack(fill=tk.X, pady=(0, 10))
        self.header_frame.pack_propagate(False)

        tk.Label(self.header_frame, text="م", font=("Arial", 14, "bold"),
                 width=5, anchor="center", bg="#34495e", fg="white").pack(side=tk.LEFT, padx=2)
        tk.Label(self.header_frame, text="القسم", font=("Arial", 14, "bold"),
                 width=20, anchor="center", bg="#34495e", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Label(self.header_frame, text="اسم المنتج", font=("Arial", 14, "bold"),
                 width=25, anchor="center", bg="#34495e", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Label(self.header_frame, text="المخزون", font=("Arial", 14, "bold"),
                 width=10, anchor="center", bg="#34495e", fg="white").pack(side=tk.LEFT, padx=5)
        tk.Label(self.header_frame, text="آخر تحديث", font=("Arial", 14, "bold"),
                 width=20, anchor="center", bg="#34495e", fg="white").pack(side=tk.LEFT, padx=5)

        self.separator = ttk.Separator(self.scrollable_frame, orient='horizontal')
        self.separator.pack(fill=tk.X, pady=5)

        button_frame = tk.Frame(self.root, bg="#f0f0f0", height=70)
        button_frame.pack(fill=tk.X, pady=10)
        button_frame.pack_propagate(False)

        save_button = tk.Button(button_frame, text="💾 حفظ الكل",
                                command=self.save_all_stock, bg="#27ae60", fg="white",
                                font=("Arial", 14, "bold"), width=12, height=1)
        save_button.pack(side=tk.LEFT, padx=15)

        refresh_button = tk.Button(button_frame, text="🔄 تحديث",
                                   command=self.load_products, bg="#3498db", fg="white",
                                   font=("Arial", 14, "bold"), width=12, height=1)
        refresh_button.pack(side=tk.LEFT, padx=15)

        print_button = tk.Button(button_frame, text="🖨️ طباعة التقرير",
                                 command=self.print_report, bg="#8e44ad", fg="white",
                                 font=("Arial", 14, "bold"), width=14, height=1)
        print_button.pack(side=tk.LEFT, padx=15)

        exit_button = tk.Button(button_frame, text="🚪 خروج",
                                command=self.root.quit, bg="#e74c3c", fg="white",
                                font=("Arial", 14, "bold"), width=12, height=1)
        exit_button.pack(side=tk.LEFT, padx=15)

        self.modified_label = tk.Label(button_frame, text="التعديلات غير المحفوظة: 0",
                                       font=("Arial", 12), bg="#f0f0f0", fg="#e67e22")
        self.modified_label.pack(side=tk.RIGHT, padx=15)

    # ====== تحميل المنتجات ======
    def load_products(self):
        for widget in self.scrollable_frame.winfo_children():
            if widget not in [self.header_frame, self.separator]:
                widget.destroy()

        self.stock_entries.clear()
        self.modified_entries.clear()
        self.modified_label.config(text="التعديلات غير المحفوظة: 0")
        self.data.clear()

        conn = self.create_connection()
        if conn is None:
            return

        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, name, category_name, stock, updated_at
                FROM Products_Main
                WHERE deleted=0
                ORDER BY category_name, name
            """)
            products = cursor.fetchall()

            global_counter = 1
            current_category = None
            for product_id, product_name, category_name, stock, updated_at in products:
                if category_name != current_category:
                    category_frame = tk.Frame(self.scrollable_frame, bg="#f9f9f9", relief=tk.RAISED, bd=1)
                    category_frame.pack(fill=tk.X, pady=(10, 5))
                    category_label = tk.Label(category_frame, text=f"قسم: {category_name}",
                                              font=("Arial", 14, "bold"), bg="#f9f9f9", fg="#2c3e50")
                    category_label.pack(pady=8)
                    current_category = category_name

                product_frame = tk.Frame(self.scrollable_frame, bg="white")
                product_frame.pack(fill=tk.X, pady=2)

                tk.Label(product_frame, text=str(global_counter),
                         font=("Arial", 12), width=5, anchor="center",
                         bg="white").pack(side=tk.LEFT, padx=2)

                tk.Label(product_frame, text=category_name,
                         font=("Arial", 12), width=20, anchor="w",
                         bg="white").pack(side=tk.LEFT, padx=5)

                tk.Label(product_frame, text=product_name,
                         font=("Arial", 12), width=25, anchor="w",
                         bg="white").pack(side=tk.LEFT, padx=5)

                stock_var = tk.StringVar(value=str(stock if stock is not None else 0))
                stock_entry = tk.Entry(product_frame, textvariable=stock_var,
                                       font=("Arial", 12), width=10, justify="center",
                                       relief="solid", bd=1)
                stock_entry.pack(side=tk.LEFT, padx=5)
                stock_entry.bind("<KeyRelease>", lambda e, pid=product_id: self.on_stock_change(e, pid))

                update_text = str(updated_at) if updated_at else "-"
                update_label = tk.Label(product_frame,
                                        text=update_text,
                                        font=("Arial", 12), width=20, anchor="center",
                                        bg="white", fg="#7f8c8d")
                update_label.pack(side=tk.LEFT, padx=5)
                stock_entry.bind("<MouseWheel>", self.on_mouse_wheel)

                self.stock_entries[product_id] = (stock_entry, update_label, product_name, category_name, stock)

                # ✅ تخزين البيانات للطباعة (من غير قلب التواريخ/الأرقام)
                self.data.append((
                    global_counter,
                    category_name or "",
                    product_name or "",
                    stock if stock is not None else 0,
                    update_text
                ))

                global_counter += 1

        except pyodbc.Error as e:
            messagebox.showerror("خطأ", f"خطأ في قاعدة البيانات: {e}")
        finally:
            conn.close()

        self.bind_mouse_wheel()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.update_modified_label()

    # ====== طباعة تقرير PDF مع دعم العربية ======
    def print_report(self):
        if not self.data:
            messagebox.showwarning("تنبيه", "لا توجد بيانات للطباعة.")
            return

        # اسم الملف
        filename = f"stock_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        doc = SimpleDocTemplate(
            filename,
            pagesize=A4,
            rightMargin=20, leftMargin=20, topMargin=24, bottomMargin=20
        )

        # أنماط الفقرات العربية
        styles = getSampleStyleSheet()
        ar_title_style = ParagraphStyle(
            "ArabicTitle",
            parent=styles["Title"],
            fontName="Amiri-Bold",
            fontSize=16,
            leading=20,
            alignment=2  # يمين
        )
        ar_cell_style = ParagraphStyle(
            "ArabicCell",
            parent=styles["Normal"],
            fontName="Amiri-Bold",
            fontSize=11,
            leading=14,
            alignment=2  # يمين
        )

        elements = []
        # عنوان
        elements.append(Paragraph(ar("تقرير المخزون"), ar_title_style))
        elements.append(Spacer(1, 10))
        # تاريخ إنشاء التقرير
        elements.append(Paragraph(ar(f"تاريخ الإنشاء: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"), ar_cell_style))
        elements.append(Spacer(1, 8))

        # ترويسة الجدول (مع تشكيل عربي)
        header = [
            Paragraph(ar("م"), ar_cell_style),
            Paragraph(ar("القسم"), ar_cell_style),
            Paragraph(ar("اسم المنتج"), ar_cell_style),
            Paragraph(ar("المخزون"), ar_cell_style),
            Paragraph(ar("آخر تحديث"), ar_cell_style),
        ]

        data_table = [header]

        # الصفوف
        for idx, category, product, stock, updated in self.data:
            row = [
                str(idx),                          # أرقام: بدون قلب
                Paragraph(ar(category), ar_cell_style),   # عربي
                Paragraph(ar(product), ar_cell_style),    # عربي
                str(stock),                        # أرقام
                str(updated),                      # تاريخ/وقت (LTR)
            ]
            data_table.append(row)

        # عرض الأعمدة
        col_widths = [35, 140, 190, 80, 140]

        table = Table(data_table, repeatRows=1, colWidths=col_widths)
        table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), "Amiri-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4a5568")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 10),
            ("BACKGROUND", (0, 1), (-1, -1), colors.whitesmoke),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.HexColor("#f7fafc")]),
            ("GRID", (0, 0), (-1, -1), 0.7, colors.grey),
            ("BOX", (0, 0), (-1, -1), 1, colors.black),
        ]))

        elements.append(table)

        # بناء الملف
        try:
            doc.build(elements)
            messagebox.showinfo("تم", f"✅ تم إنشاء التقرير:\n{os.path.abspath(filename)}")
        except Exception as e:
            messagebox.showerror("خطأ", f"حدث خطأ أثناء إنشاء التقرير:\n{e}")

    # ====== لافتة التعديلات ======
    def update_modified_label(self):
        self.modified_label.config(text=f"التعديلات غير المحفوظة: {len(self.modified_entries)}")


def run(*args, **kwargs):
    root = tk.Tk()
    app = ProductStockManager(root)
    root.mainloop()


if __name__ == "__main__":
    run()
