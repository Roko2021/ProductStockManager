import tkinter as tk
from tkinter import ttk, messagebox
import pyodbc
from datetime import datetime
import os

from reportlab.lib.pagesizes import A4
from reportlab.platypus import Table, TableStyle, SimpleDocTemplate, Spacer
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import arabic_reshaper
from bidi.algorithm import get_display

DB_CONFIG = {
    "server": "DESKTOP-U7C4QKT\\SQLEXPRESS",
    "database": "shop",
    "username": "sa",
    "password": "010",
}

def get_connection():
    return pyodbc.connect(
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={DB_CONFIG['server']};"
        f"DATABASE={DB_CONFIG['database']};"
        f"UID={DB_CONFIG['username']};"
        f"PWD={DB_CONFIG['password']}"
    )

def ar_text(txt):
    reshaped = arabic_reshaper.reshape(str(txt))
    bidi_text = get_display(reshaped)
    return bidi_text

# تسجيل الخطوط العربية
try:
    if "Arabic" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("Arabic", "arial.ttf"))
    if "Arabic-Bold" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("Arabic-Bold", "arialbd.ttf"))
except:
    # إذا لم توجد الخطوط، نستخدم الخط الافتراضي
    pass

class WithdrawalHistory:
    def __init__(self, root):
        self.root = root
        self.root.title("سجل المسحوبات والتقارير")
        self.root.geometry("1300x800")
        self.root.configure(bg="#f0f0f0")
        
        # تحسين الألوان
        self.primary_color = "#2c3e50"
        self.secondary_color = "#3498db"
        self.accent_color = "#e74c3c"
        self.light_color = "#ecf0f1"
        self.success_color = "#27ae60"
        
        self.last_withdrawals_data = []
        self.history_data_rows = []

        self.sort_ascending = True
        self.pdf_sort_ascending = True

        self.setup_ui()

    def setup_ui(self):
        # إنشاء إطار رئيسي
        main_frame = tk.Frame(self.root, bg=self.light_color, padx=10, pady=10)
        main_frame.pack(fill="both", expand=True)
        
        # إنشاء إطار العنوان
        title_frame = tk.Frame(main_frame, bg=self.primary_color, height=60)
        title_frame.pack(fill="x", pady=(0, 10))
        title_frame.pack_propagate(False)
        
        title_label = tk.Label(title_frame, text="سجل المسحوبات والتقارير", 
                              font=("Arial", 18, "bold"), fg="white", bg=self.primary_color)
        title_label.pack(pady=20)
        
        # إنطار الفلاتر
        filter_frame = tk.LabelFrame(main_frame, text="معايير البحث", font=("Arial", 12, "bold"),
                                    bg=self.light_color, fg=self.primary_color, padx=10, pady=10)
        filter_frame.pack(fill="x", pady=5)
        
        # الصف الأول من الفلاتر
        filter_row1 = tk.Frame(filter_frame, bg=self.light_color)
        filter_row1.pack(fill="x", pady=5)
        
        tk.Label(filter_row1, text="من:", font=("Arial", 10), bg=self.light_color).pack(side="right", padx=5)
        self.from_date_entry = tk.Entry(filter_row1, width=12, font=("Arial", 10), justify="center")
        self.from_date_entry.pack(side="right", padx=5)
        self.from_date_entry.insert(0, datetime.now().strftime("%Y-%m-01"))
        
        tk.Label(filter_row1, text="إلى:", font=("Arial", 10), bg=self.light_color).pack(side="right", padx=5)
        self.to_date_entry = tk.Entry(filter_row1, width=12, font=("Arial", 10), justify="center")
        self.to_date_entry.pack(side="right", padx=5)
        self.to_date_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))
        
        tk.Label(filter_row1, text="تحديد الفترة:", font=("Arial", 10, "bold"), bg=self.light_color).pack(side="right", padx=10)
        
        # الصف الثاني من الفلاتر
        filter_row2 = tk.Frame(filter_frame, bg=self.light_color)
        filter_row2.pack(fill="x", pady=5)
        
        tk.Label(filter_row2, text="الفرع:", font=("Arial", 10), bg=self.light_color).pack(side="right", padx=5)
        self.branch_combo = ttk.Combobox(filter_row2, width=20, font=("Arial", 10), state="readonly")
        self.branch_combo.pack(side="right", padx=5)
        self.load_branch_options()
        
        # الصف الثالث من الفلاتر (الأزرار)
        filter_row3 = tk.Frame(filter_frame, bg=self.light_color)
        filter_row3.pack(fill="x", pady=10)
        
        # زر عرض البيانات
        show_btn = tk.Button(filter_row3, text="عرض البيانات", font=("Arial", 11, "bold"), 
                            bg=self.secondary_color, fg="white", padx=15, pady=5,
                            command=self.show_withdrawals_by_period)
        show_btn.pack(side="right", padx=5)
        
        # زر تقرير PDF
        pdf_btn = tk.Button(filter_row3, text="إنشاء تقرير PDF", font=("Arial", 11, "bold"), 
                           bg=self.accent_color, fg="white", padx=15, pady=5,
                           command=self.generate_pdf_report)
        pdf_btn.pack(side="right", padx=5)
        
        # إطار خيارات الترتيب
        sort_frame = tk.LabelFrame(main_frame, text="خيارات الترتيب", font=("Arial", 12, "bold"),
                                  bg=self.light_color, fg=self.primary_color, padx=10, pady=10)
        sort_frame.pack(fill="x", pady=5)
        
        sort_row = tk.Frame(sort_frame, bg=self.light_color)
        sort_row.pack(fill="x", pady=5)
        
        # ترتيب واجهة العرض
        tk.Label(sort_row, text="ترتيب واجهة العرض:", font=("Arial", 10), bg=self.light_color).pack(side="right", padx=5)
        
        self.sort_order_btn = tk.Button(sort_row, text="تصاعدي ↑", font=("Arial", 9), 
                                       bg="#d5d8dc", width=8, command=self.toggle_sort_order)
        self.sort_order_btn.pack(side="right", padx=5)
        
        self.sort_column_cb = ttk.Combobox(sort_row, width=15, state="readonly", font=("Arial", 9),
                                          values=["الفترة", "الفرع", "المنتج", "القسم", "الكمية"])
        self.sort_column_cb.pack(side="right", padx=5)
        self.sort_column_cb.current(0)
        
        # ترتيب تقرير PDF
        tk.Label(sort_row, text="ترتيب تقرير PDF:", font=("Arial", 10), bg=self.light_color).pack(side="right", padx=(20, 5))
        
        self.pdf_sort_order_btn = tk.Button(sort_row, text="تصاعدي ↑", font=("Arial", 9), 
                                           bg="#d5d8dc", width=8, command=self.toggle_pdf_sort_order)
        self.pdf_sort_order_btn.pack(side="right", padx=5)
        
        self.pdf_sort_column_cb = ttk.Combobox(sort_row, width=15, state="readonly", font=("Arial", 9),
                                              values=["الفترة", "الفرع", "المنتج", "القسم", "الكمية"])
        self.pdf_sort_column_cb.pack(side="right", padx=5)
        self.pdf_sort_column_cb.current(0)
        
        # إطار النتائج
        result_container = tk.LabelFrame(main_frame, text="نتائج البحث", font=("Arial", 12, "bold"),
                                        bg=self.light_color, fg=self.primary_color)
        result_container.pack(fill="both", expand=True, pady=5)
        result_container.grid_rowconfigure(0, weight=1)
        result_container.grid_columnconfigure(0, weight=1)
        
        # إنشاء شجرة لعرض النتائج بدلاً من الإطارات
        columns = ("#", "الفترة", "اسم الفرع", "اسم المنتج", "القسم", "إجمالي الكمية")
        self.tree = ttk.Treeview(result_container, columns=columns, show="headings", height=15)
        
        # تحديد عرض الأعمدة
        self.tree.column("#", width=40, anchor="center")
        self.tree.column("الفترة", width=120, anchor="center")
        self.tree.column("اسم الفرع", width=150, anchor="center")
        self.tree.column("اسم المنتج", width=200, anchor="center")
        self.tree.column("القسم", width=150, anchor="center")
        self.tree.column("إجمالي الكمية", width=100, anchor="center")
        
        # عناوين الأعمدة
        for col in columns:
            self.tree.heading(col, text=col)
        
        # شريط التمرير
        scrollbar = ttk.Scrollbar(result_container, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        # تخطيط الشجرة وشريط التمرير
        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        
        # إطار المجموع
        self.summary_frame = tk.Frame(main_frame, bg=self.light_color, pady=5)
        self.summary_frame.pack(fill="x")
        
        self.total_label = tk.Label(self.summary_frame, text="إجمالي الكمية: 0", 
                                   font=("Arial", 12, "bold"), fg=self.primary_color, bg=self.light_color)
        self.total_label.pack(side="right", padx=10)

    def toggle_sort_order(self):
        self.sort_ascending = not self.sort_ascending
        self.sort_order_btn.config(text="تصاعدي ↑" if self.sort_ascending else "تنازلي ↓")
        self.sort_data()
        self.display_history_rows()

    def toggle_pdf_sort_order(self):
        self.pdf_sort_ascending = not self.pdf_sort_ascending
        self.pdf_sort_order_btn.config(text="تصاعدي ↑" if self.pdf_sort_ascending else "تنازلي ↓")

    def load_branch_options(self):
        conn = self.create_connection()
        if conn is None:
            return

        cursor = conn.cursor()
        cursor.execute("SELECT name FROM Branches_New ORDER BY name")
        branches = [row[0] for row in cursor.fetchall()]
        conn.close()
        branches.insert(0, "الكل")
        self.branch_combo['values'] = branches
        self.branch_combo.current(0)

    def create_connection(self):
        try:
            return get_connection()
        except Exception as e:
            messagebox.showerror("خطأ", f"لا يمكن الاتصال بقاعدة البيانات: {e}")
            return None

    def show_withdrawals_by_period(self):
        self.last_withdrawals_data.clear()
        self.history_data_rows.clear()
        
        # مسح البيانات القديمة من الشجرة
        for item in self.tree.get_children():
            self.tree.delete(item)

        from_date = self.from_date_entry.get()
        to_date = self.to_date_entry.get()
        selected_branch = self.branch_combo.get() or "الكل"

        try:
            datetime.strptime(from_date, "%Y-%m-%d")
            datetime.strptime(to_date, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("خطأ", "صيغة التاريخ غير صحيحة. استخدم YYYY-MM-DD")
            return

        conn = self.create_connection()
        if conn is None:
            return
        cursor = conn.cursor()
        if selected_branch == "الكل":
            cursor.execute("SELECT DISTINCT name FROM Branches_New")
            branch_list = [row[0] for row in cursor.fetchall()]
        else:
            branch_list = [selected_branch]

        date_range_str = f"{from_date} إلى {to_date}"
        total_quantity = 0

        for branch_name in branch_list:
            cursor.execute("""
                SELECT t.product_name, p.category_name, SUM(t.quantity) AS total_qty
                FROM Transactions_Log t
                LEFT JOIN Products_Main p ON t.product_name = p.name
                WHERE t.branch_name=?
                AND t.transaction_type=N'سحب فرع'
                AND t.date BETWEEN ? AND ?
                GROUP BY t.product_name, p.category_name
                ORDER BY t.product_name
            """, (branch_name, f"{from_date} 00:00:00", f"{to_date} 23:59:59"))
            rows = cursor.fetchall()

            for product_name, category_name, total_qty in rows:
                total_quantity += total_qty
                self.history_data_rows.append({
                    "date_range": date_range_str,
                    "branch_name": branch_name,
                    "product_name": product_name,
                    "category": category_name or "غير معروف",
                    "quantity": total_qty
                })

        self.sort_data()
        self.display_history_rows()
        self.total_label.config(text=f"إجمالي الكمية: {total_quantity}")
        conn.close()

    def sort_data(self):
        sort_key_map = {
            "الفترة": "date_range",
            "الفرع": "branch_name",
            "المنتج": "product_name",
            "القسم": "category",
            "الكمية": "quantity",
        }
        col = self.sort_column_cb.get()
        key = sort_key_map.get(col, "date_range")

        def sort_func(item):
            val = item.get(key)
            if key in ["quantity"]:
                return float(val)
            return str(val)

        self.history_data_rows.sort(key=sort_func, reverse=not self.sort_ascending)

    def display_history_rows(self):
        # مسح البيانات القديمة من الشجرة
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        # إضافة البيانات الجديدة
        for idx, row in enumerate(self.history_data_rows, start=1):
            self.tree.insert("", "end", values=(
                idx,
                row["date_range"],
                row["branch_name"],
                row["product_name"],
                row["category"],
                f"{row['quantity']}"
            ))

    def generate_pdf_report(self):
        if not self.history_data_rows:
            messagebox.showinfo("معلومة", "لا توجد بيانات لإنشاء التقرير")
            return

        from_date = self.from_date_entry.get()
        to_date = self.to_date_entry.get()
        selected_branch = self.branch_combo.get() or "الكل"
        date_str = f"{from_date} إلى {to_date}"

        file_base_name = f"تقرير_السحوبات_{from_date}_الى_{to_date}".replace(" ", "_").replace("/", "-")

        # تطبيق ترتيب التقرير حسب اختيار المستخدم
        sort_key_map = {
            "الفترة": "date_range",
            "الفرع": "branch_name",
            "المنتج": "product_name",
            "القسم": "category",
            "الكمية": "quantity",
        }
        pdf_sort_col = self.pdf_sort_column_cb.get()
        pdf_sort_key = sort_key_map.get(pdf_sort_col, "date_range")

        def pdf_sort_func(item):
            val = item.get(pdf_sort_key)
            if pdf_sort_key in ["quantity"]:
                return float(val)
            return str(val)

        sorted_rows = sorted(self.history_data_rows, key=pdf_sort_func, reverse=not self.pdf_sort_ascending)

        def header(canvas, doc):
            canvas.saveState()
            title = f"تقرير السحوبات للفرع: {selected_branch}" if selected_branch != "الكل" else "تقرير السحوبات لجميع الفروع"
            title += f" ({date_str})"
            reshaped_title = ar_text(title)
            
            # استخدام الخط المتاح بدلاً من الخط المحدد إذا لم يكن متوفراً
            try:
                canvas.setFont("Arabic", 14)
            except:
                canvas.setFont("Helvetica", 14)
                
            canvas.drawCentredString(A4[0] / 2, A4[1] - 50, reshaped_title)
            canvas.restoreState()

        def build_report():
            headers = [
                ar_text("#"), ar_text("الفترة"), ar_text("اسم الفرع"), 
                ar_text("اسم المنتج"), ar_text("القسم"), ar_text("الكمية")
            ]
            data = [headers]

            idx = 1
            current_branch = None
            current_category = None
            branch_total = 0
            category_total = 0
            grand_total = 0

            for row in sorted_rows:
                branch = row["branch_name"]
                category = row["category"]
                
                # إضافة إجمالي القسم السابق إذا تغير
                if current_category and current_category != category:
                    data.append([
                        ar_text(""), ar_text(""), ar_text(""), 
                        ar_text(""), ar_text(f"إجمالي قسم {current_category}"), f"{category_total}"
                    ])
                    category_total = 0
                
                # إضافة إجمالي الفرع السابق إذا تغير
                if current_branch and current_branch != branch:
                    # إضافة إجمالي القسم الأخير للفرع
                    if current_category:
                        data.append([
                            ar_text(""), ar_text(""), ar_text(""), 
                            ar_text(""), ar_text(f"إجمالي قسم {current_category}"), f"{category_total}"
                        ])
                        category_total = 0
                    
                    data.append([
                        ar_text(""), ar_text(f"إجمالي فرع {current_branch}"), ar_text(""), 
                        ar_text(""), ar_text(""), f"{branch_total}"
                    ])
                    branch_total = 0
                    current_category = None
                
                current_branch = branch
                current_category = category

                qty = row["quantity"]
                branch_total += qty
                category_total += qty
                grand_total += qty

                data.append([
                    str(idx), ar_text(row["date_range"]), ar_text(branch), 
                    ar_text(row["product_name"]), ar_text(category), f"{qty}"
                ])
                idx += 1

            # إضافة إجمالي القسم الأخير
            if current_category:
                data.append([
                    ar_text(""), ar_text(""), ar_text(""), 
                    ar_text(""), ar_text(f"إجمالي قسم {current_category}"), f"{category_total}"
                ])
            
            # إضافة إجمالي الفرع الأخير
            if current_branch:
                data.append([
                    ar_text(""), ar_text(f"إجمالي فرع {current_branch}"), ar_text(""), 
                    ar_text(""), ar_text(""), f"{branch_total}"
                ])
            
            # إضافة المجموع الكلي
            data.append([
                ar_text(""), ar_text("المجموع الكلي"), ar_text(""), 
                ar_text(""), ar_text(""), f"{grand_total}"
            ])

            col_widths = [30, 140, 80, 100, 100, 80]
            table = Table(data, colWidths=col_widths, repeatRows=1)
            
            # إنشاء نمط الجدول مع التعامل مع الخطوط غير المتوفرة
            table_style = [
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BOX", (0, 0), (-1, -1), 1, colors.black),
                ("BACKGROUND", (0, -1), (-1, -1), colors.lightblue),
                ("BACKGROUND", (0, -2), (-1, -2), colors.lightgreen),
                ("BACKGROUND", (0, -3), (-1, -3), colors.lightyellow),
            ]
            
            # تحديد أنماط الخلفية للصفوف الإجمالية
            for i in range(len(data)):
                if "إجمالي قسم" in str(data[i]):
                    table_style.append(("BACKGROUND", (0, i), (-1, i), colors.lightyellow))
                elif "إجمالي فرع" in str(data[i]):
                    table_style.append(("BACKGROUND", (0, i), (-1, i), colors.lightgreen))
            
            # إضافة نمط الخط إذا كان متوفراً
            try:
                table_style.append(("FONTNAME", (0, 0), (-1, -1), "Arabic"))
            except:
                # إذا لم يكن الخط متوفراً، نستخدم الخط الافتراضي
                pass
                
            table.setStyle(TableStyle(table_style))
            return [Spacer(1, 30), table]

        pdf_file = f"{file_base_name}.pdf"
        doc = SimpleDocTemplate(pdf_file, pagesize=A4, rightMargin=40, leftMargin=40, topMargin=60, bottomMargin=40)
        doc.build(build_report(), onFirstPage=header, onLaterPages=header)

        messagebox.showinfo("نجاح", f"تم إنشاء تقرير PDF:\n{os.path.abspath(pdf_file)}")

def run(*args, **kwargs):
    root = tk.Tk()
    app = WithdrawalHistory(root)
    root.mainloop()

if __name__ == "__main__":
    run()
