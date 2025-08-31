import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, Toplevel, Label, Button
import pyodbc
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer, PageBreak
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib import colors
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
import arabic_reshaper
import bidi.algorithm
from tkcalendar import DateEntry

DB_CONFIG = {
    "driver": "{ODBC Driver 17 for SQL Server}",
    "server": "DESKTOP-U7C4QKT\\SQLEXPRESS",
    "database": "shop",
    "username": "sa",
    "password": "010",
}

class ProductStockManager:
    def __init__(self, root):
        self.root = root
        self.root.title("إدارة عملية شراء مخزون المنتجات")
        self.root.geometry("1200x800")

        self.stock_entries = {}
        self.category_totals = {}
        self.global_total_label = None

        self.create_tables()
        self.setup_ui()
        self.load_products()

    def create_connection(self):
        try:
            conn = pyodbc.connect(
                f"DRIVER={DB_CONFIG['driver']};"
                f"SERVER={DB_CONFIG['server']};"
                f"DATABASE={DB_CONFIG['database']};"
                f"UID={DB_CONFIG['username']};"
                f"PWD={DB_CONFIG['password']};"
                "TrustServerCertificate=yes;"
            )
            return conn
        except Exception as e:
            messagebox.showerror("خطأ", f"لا يمكن الاتصال بقاعدة البيانات: {e}")
            return None

    def create_tables(self):
        conn = self.create_connection()
        if conn is None:
            return
        cursor = conn.cursor()

        cursor.execute("""
        IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='Products_Main' AND xtype='U')
        CREATE TABLE Products_Main (
            id INT IDENTITY(1,1) PRIMARY KEY,
            name NVARCHAR(255),
            category_name NVARCHAR(255),
            price FLOAT,
            last_entered_price FLOAT,
            stock INT,
            updated_at NVARCHAR(50),
            deleted BIT DEFAULT 0,
            display_order INT DEFAULT 0
        )
        """)

        cursor.execute("""
        IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='Transactions_Log' AND xtype='U')
        CREATE TABLE Transactions_Log (
            id INT IDENTITY(1,1) PRIMARY KEY,
            product_id INT,
            product_name NVARCHAR(255),
            branch_name NVARCHAR(255),
            transaction_type NVARCHAR(100),
            quantity FLOAT,
            price FLOAT,
            old_price FLOAT,
            new_price FLOAT,
            date NVARCHAR(50),
            notes NVARCHAR(255) NULL
        )
        """)

        cursor.execute("""
        IF NOT EXISTS (
            SELECT * FROM sys.columns
            WHERE Name = N'notes' AND Object_ID = Object_ID(N'Transactions_Log')
        )
        BEGIN
            ALTER TABLE Transactions_Log ADD notes NVARCHAR(255) NULL
        END
        """)

        conn.commit()
        conn.close()

    def setup_ui(self):
        title_label = tk.Label(self.root, text="إدارة مخزون المنتجات",
                               font=("Arial", 18, "bold"))
        title_label.pack(pady=10)

        total_frame = tk.Frame(self.root, bg="lightblue", relief=tk.RAISED, bd=2)
        total_frame.pack(fill=tk.X, padx=10, pady=5)

        tk.Label(total_frame, text="الإجمالي العام للمخزون:",
                font=("Arial", 16, "bold"), bg="lightblue").pack(side=tk.LEFT, padx=10)

        self.global_total_label = tk.Label(total_frame, text="0.00 جنيه",
                                          font=("Arial", 16, "bold"), fg="green", bg="lightblue")
        self.global_total_label.pack(side=tk.LEFT, padx=10)

        main_frame = tk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        scroll_frame = tk.Frame(main_frame)
        scroll_frame.pack(fill=tk.BOTH, expand=True)
        self.canvas = tk.Canvas(scroll_frame)
        scrollbar = ttk.Scrollbar(scroll_frame, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas)
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.canvas.bind("<Configure>", self.on_canvas_configure)
        self.bind_mouse_wheel()

        header_frame = tk.Frame(self.scrollable_frame)
        header_frame.pack(fill=tk.X, pady=(0, 10))
        tk.Label(header_frame, text="م", font=("Arial", 18, "bold"), width=5, anchor="w").pack(side=tk.LEFT, padx=2)
        tk.Label(header_frame, text="القسم", font=("Arial", 18, "bold"), width=8, anchor="w").pack(side=tk.LEFT, padx=5)
        tk.Label(header_frame, text="اسم المنتج", font=("Arial", 18, "bold"), width=10, anchor="w").pack(side=tk.LEFT, padx=5)
        tk.Label(header_frame, text="المخزون الحالي", font=("Arial", 18, "bold"), width=10, anchor="w").pack(side=tk.LEFT, padx=5)
        tk.Label(header_frame, text="تعديل الكمية", font=("Arial", 18, "bold"), width=10, anchor="w").pack(side=tk.LEFT, padx=5)
        tk.Label(header_frame, text="تعديل السعر", font=("Arial", 18, "bold"), width=10, anchor="w").pack(side=tk.LEFT, padx=5)
        tk.Label(header_frame, text="إجمالي السعر", font=("Arial", 18, "bold"), width=10, anchor="w").pack(side=tk.LEFT, padx=5)
        tk.Label(header_frame, text="آخر تحديث", font=("Arial", 18, "bold"), width=10, anchor="w").pack(side=tk.LEFT, padx=5)

        separator = ttk.Separator(self.scrollable_frame, orient='horizontal')
        separator.pack(fill=tk.X, pady=5)

        button_frame = tk.Frame(self.root)
        button_frame.pack(pady=10)
        save_button = tk.Button(button_frame, text="💾 حفظ التعديلات",
                               command=self.save_all_stock,
                               bg="green", fg="white", font=("Arial", 12))
        save_button.pack(side=tk.LEFT, padx=10)

        refresh_button = tk.Button(button_frame, text="🔄 تحديث",
                                  command=self.load_products,
                                  font=("Arial", 12))
        refresh_button.pack(side=tk.LEFT, padx=10)

        pdf_button = tk.Button(button_frame, text="📄 توليد تقرير PDF",
                               command=self.ask_date_range_and_generate_report,
                               bg="blue", fg="white", font=("Arial", 12))
        pdf_button.pack(side=tk.LEFT, padx=10)

        exit_button = tk.Button(button_frame, text="🚪 خروج",
                               command=self.root.destroy,
                               bg="red", fg="white", font=("Arial", 12))
        exit_button.pack(side=tk.LEFT, padx=10)

    def on_canvas_configure(self, event):
        self.canvas.itemconfig(self.canvas_window, width=event.width)

    def bind_mouse_wheel(self):
        self.canvas.bind_all("<MouseWheel>", self.on_mouse_wheel)
        self.canvas.bind_all("<Button-4>", self.on_mouse_wheel_linux)
        self.canvas.bind_all("<Button-5>", self.on_mouse_wheel_linux)

    def on_mouse_wheel(self, event):
        self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")

    def on_mouse_wheel_linux(self, event):
        if event.num == 4:
            self.canvas.yview_scroll(-1, "units")
        elif event.num == 5:
            self.canvas.yview_scroll(1, "units")

    def calculate_total_value(self, stock, price):
        return stock * price

    def load_products(self):
        for widget in self.scrollable_frame.winfo_children()[2:]:
            widget.destroy()
        self.stock_entries.clear()
        self.category_totals.clear()

        conn = self.create_connection()
        if conn is None:
            return
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT category_name FROM Products_Main WHERE deleted=0 ORDER BY category_name")
            categories = [row[0] for row in cursor.fetchall()]

            global_counter = 1
            global_total = 0

            for category_name in categories:
                cursor.execute("SELECT id, name, stock, updated_at, price, last_entered_price FROM Products_Main WHERE category_name=? AND deleted=0 ORDER BY display_order",
                               (category_name,))
                products = cursor.fetchall()
                if not products:
                    continue

                category_frame = tk.Frame(self.scrollable_frame, bg="lightyellow", relief=tk.RAISED, bd=1)
                category_frame.pack(fill=tk.X, pady=(10, 5))
                category_label = tk.Label(category_frame, text=f"قسم: {category_name}",
                                          font=("Arial", 18, "bold"), bg="lightyellow")
                category_label.pack(pady=5)

                category_total = 0
                for product_id, product_name, current_stock, last_update, current_price, last_entered_price in products:
                    product_frame = tk.Frame(self.scrollable_frame)
                    product_frame.pack(fill=tk.X, pady=2)

                    tk.Label(product_frame, text=str(global_counter),
                             font=("Arial", 18), width=5, anchor="w").pack(side=tk.LEFT, padx=2)
                    tk.Label(product_frame, text=category_name,
                             font=("Arial", 18), width=10, anchor="w").pack(side=tk.LEFT, padx=5)
                    tk.Label(product_frame, text=product_name,
                             font=("Arial", 18), width=10, anchor="w").pack(side=tk.LEFT, padx=5)
                    current_label = tk.Label(product_frame, text=str(current_stock),
                                             font=("Arial", 18), width=10, fg="red", anchor="center")
                    current_label.pack(side=tk.LEFT, padx=5)

                    qty_entry = tk.Entry(product_frame, font=("Arial", 18), width=10, justify="right")
                    qty_entry.pack(side=tk.LEFT, padx=5)
                    price_entry = tk.Entry(product_frame, font=("Arial", 18), width=10, justify="right")
                    price_entry.insert(0, f"{current_price:.2f}" if current_price else "0.00")
                    price_entry.pack(side=tk.LEFT, padx=5)

                    product_total = self.calculate_total_value(current_stock, current_price if current_price else 0)
                    total_label = tk.Label(product_frame, text=f"{product_total:.2f}",
                                          font=("Arial", 18), width=15, fg="blue", anchor="center")
                    total_label.pack(side=tk.LEFT, padx=5)

                    update_label = tk.Label(product_frame, text=last_update if last_update else "-",
                                            font=("Arial", 18), width=20, anchor="w")
                    update_label.pack(side=tk.LEFT, padx=5)

                    qty_entry.bind("<MouseWheel>", self.on_mouse_wheel)
                    self.stock_entries[product_id] = (qty_entry, price_entry, current_label, update_label,
                                                      current_stock, current_price if current_price else 0,
                                                      product_name, total_label)

                    category_total += product_total
                    global_total += product_total
                    global_counter += 1

                category_total_frame = tk.Frame(self.scrollable_frame, bg="lightgreen")
                category_total_frame.pack(fill=tk.X, pady=5)

                tk.Label(category_total_frame, text=f"إجمالي قسم {category_name}:",
                       font=("Arial", 16, "bold"), bg="lightgreen").pack(side=tk.LEFT, padx=20)

                tk.Label(category_total_frame, text=f"{category_total:.2f} جنيه",
                       font=("Arial", 16, "bold"), fg="darkgreen", bg="lightgreen").pack(side=tk.LEFT, padx=10)

                self.category_totals[category_name] = category_total
                separator = ttk.Separator(self.scrollable_frame, orient='horizontal')
                separator.pack(fill=tk.X, pady=10)

            self.global_total_label.config(text=f"{global_total:.2f} جنيه")
        except Exception as e:
            messagebox.showerror("خطأ", f"خطأ في قاعدة البيانات: {e}")
        finally:
            conn.close()
        self.bind_mouse_wheel()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def save_all_stock(self):
        if not self.stock_entries:
            messagebox.showinfo("معلومة", "لا توجد منتجات لحفظ مخزونها")
            return

        conn = self.create_connection()
        if conn is None:
            return

        try:
            cursor = conn.cursor()
            saved_count = 0
            for product_id, (entry_qty, entry_price, current_label, update_label,
                             old_stock, old_price, product_name, total_label) in self.stock_entries.items():
                qty_text = entry_qty.get().strip()
                price_text = entry_price.get().strip()

                cursor.execute("SELECT stock, price FROM Products_Main WHERE id=?", (product_id,))
                row = cursor.fetchone()
                current_db_stock, current_db_price = row if row else (0, 0)

                try:
                    add_stock = float(qty_text) if qty_text else 0
                    new_price = round(float(price_text), 2) if price_text else old_price
                except ValueError:
                    messagebox.showerror("خطأ", "القيمة المدخلة غير صحيحة")
                    continue

                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                if add_stock != 0:
                    cursor.execute("""
                        INSERT INTO Transactions_Log
                        (product_id, product_name, transaction_type, quantity, price, old_price, new_price, date, notes)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (product_id, product_name, "شراء" if add_stock > 0 else "صرف", add_stock, new_price, current_db_price, new_price, now, None))

                if new_price != current_db_price:
                    cursor.execute("""
                        INSERT INTO Transactions_Log
                        (product_id, product_name, transaction_type, quantity, price, old_price, new_price, date, notes)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (product_id, product_name, "تعديل سعر", 0, new_price, current_db_price, new_price, now,
                          f"تغيير سعر من {current_db_price} إلى {new_price}"))

                new_stock = current_db_stock + add_stock
                cursor.execute("""
                    UPDATE Products_Main 
                    SET stock=?, updated_at=?, price=?, last_entered_price=?
                    WHERE id=?
                """, (new_stock, now, new_price, new_price, product_id))

                current_label.config(text=str(new_stock))
                update_label.config(text=now)
                new_total = self.calculate_total_value(new_stock, new_price)
                total_label.config(text=f"{new_total:.2f}")

                entry_qty.delete(0, tk.END)
                entry_price.delete(0, tk.END)
                entry_price.insert(0, f"{new_price:.2f}")

                saved_count += 1

            conn.commit()
            messagebox.showinfo("تم", f"✅ تم حفظ {saved_count} من المنتجات بنجاح")
            self.load_products()
        except Exception as e:
            messagebox.showerror("خطأ", f"حدث خطأ أثناء الحفظ: {e}")
        finally:
            conn.close()


    def ask_date_range_and_generate_report(self):
        def on_confirm():
            from_date_val = from_date.get_date().strftime("%Y-%m-%d")
            to_date_val = to_date.get_date().strftime("%Y-%m-%d")
            order_field_key = order_var.get()
            order_field = order_choices[order_field_key]
            top.destroy()
            self.generate_pdf_report(from_date_val, to_date_val, order_field)

        top = Toplevel(self.root)
        top.title("اختر فترة التقرير وترتيب الأعمدة")

        Label(top, text="من تاريخ:").grid(row=0, column=0, padx=10, pady=10)
        from_date = DateEntry(top, date_pattern='yyyy-MM-dd')
        from_date.grid(row=0, column=1, padx=10, pady=10)

        Label(top, text="إلى تاريخ:").grid(row=1, column=0, padx=10, pady=10)
        to_date = DateEntry(top, date_pattern='yyyy-MM-dd')
        to_date.grid(row=1, column=1, padx=10, pady=10)

        Label(top, text="ترتيب التقرير حسب:").grid(row=2, column=0, padx=10, pady=10)
        order_var = tk.StringVar(value="القسم")
        order_choices = {"القسم": "category_name", "اسم المنتج": "name"}
        order_menu = ttk.Combobox(top, textvariable=order_var, values=list(order_choices.keys()), state='readonly')
        order_menu.grid(row=2, column=1, padx=10, pady=10)

        Button(top, text="تأكيد", command=on_confirm).grid(row=3, column=0, columnspan=2, pady=10)

    def generate_pdf_report(self, from_date, to_date, order_field="category_name", filename="تقرير_المخزون.pdf"):
        conn = self.create_connection()
        if conn is None:
            messagebox.showerror("خطأ", "لا يمكن الاتصال بقاعدة البيانات لإنشاء التقرير")
            return
        try:
            cursor = conn.cursor()
            query = f"SELECT id, name, category_name FROM Products_Main WHERE deleted=0 ORDER BY {order_field}, name"
            cursor.execute(query)
            products = cursor.fetchall()

            pdfmetrics.registerFont(TTFont('Amiri-Bold', 'Amiri-Bold.ttf'))

            doc = SimpleDocTemplate(filename, pagesize=letter,
                                    rightMargin=40, leftMargin=40,
                                    topMargin=72, bottomMargin=40)
            styles = getSampleStyleSheet()
            styles.add(ParagraphStyle(name='ArabicRight', fontName='Amiri-Bold',
                                      fontSize=14, alignment=TA_RIGHT))

            # إعداد عنوان التقرير بتنسيق عربي صحيح
            title_text = f"تقرير حركة المخزون من {from_date} إلى {to_date}"
            reshaped_title = arabic_reshaper.reshape(title_text)
            bidi_title = bidi.algorithm.get_display(reshaped_title)

            header_data = ['القسم', 'المنتج', 'رصيد آخر المدة', 'الإضافات',
                           'الصرف', 'رصيد أول المدة', 'ملاحظات']
            reshaped_headers = [bidi.algorithm.get_display(arabic_reshaper.reshape(h)) for h in header_data]

            elements = []

            # سنجمع كتل المحتوي حسب الصفحات مع حفظ رصيد أول المدة ضمن كل صفحة
            # البيانات لخانة رصيد أول المدة لكل صفحة
            page_first_balance = None

            # تخزين كل الصفوف جاهزة للجدول
            rows_data = [reshaped_headers]

            # موقع لكل قسم، بحيث لو رتب حسب القسم نفصل
            current_group = None

            for prod_id, prod_name, category_name in products:
                cursor.execute("SELECT stock FROM Products_Main WHERE id=?", (prod_id,))
                initial_stock = cursor.fetchone()[0] or 0

                cursor.execute("""
                    SELECT SUM(CASE WHEN transaction_type='شراء' THEN quantity ELSE 0 END) -
                           SUM(CASE WHEN transaction_type='صرف' THEN quantity ELSE 0 END)
                    FROM Transactions_Log WHERE product_id=? AND date < ?
                """, (prod_id, from_date))
                net_before = cursor.fetchone()[0]
                if net_before is None:
                    net_before = 0
                start_balance = initial_stock + net_before

                cursor.execute("""
                    SELECT transaction_type, SUM(quantity), notes
                    FROM Transactions_Log
                    WHERE product_id=? AND date >= ? AND date <= ?
                    GROUP BY transaction_type, notes
                """, (prod_id, from_date, to_date))
                rows = cursor.fetchall()

                additions = sum(r[1] for r in rows if r[0] == 'شراء')
                deductions = sum(r[1] for r in rows if r[0] == 'صرف')
                end_balance = start_balance + additions - deductions
                price_notes = [r[2] for r in rows if r[0] == "تعديل سعر" and r[2]]
                notes_text = "; ".join(price_notes) if price_notes else "—"

                reshaped_values = [
                    bidi.algorithm.get_display(arabic_reshaper.reshape(category_name)),
                    bidi.algorithm.get_display(arabic_reshaper.reshape(prod_name)),
                    str(start_balance),
                    str(additions),
                    str(deductions),
                    str(end_balance),
                    bidi.algorithm.get_display(arabic_reshaper.reshape(notes_text))
                ]

                rows_data.append(reshaped_values)

            # نستخدم خاصية repeatRows=1 لتكرار رأس الجدول في بداية كل صفحة
            table = Table(rows_data, colWidths=[80, 100, 70, 50, 50, 70, 140], hAlign='RIGHT', repeatRows=1)
            table.setStyle(TableStyle([
                ('FONTNAME', (0,0), (-1,-1), 'Amiri-Bold'),
                ('FONTSIZE', (0,0), (-1,-1), 12),
                ('BACKGROUND', (0,0), (-1,0), colors.lightblue),
                ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
                ('ALIGN', (0,0), (-1,-1), 'RIGHT'),
                ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                ('LEFTPADDING', (0,0), (-1,-1), 6),
                ('RIGHTPADDING', (0,0), (-1,-1), 6),
            ]))

            # دالة لطباعة عنوان التقرير مع رصيد أول المدة في أعلى كل صفحة
            def page_header(canvas, doc):
                canvas.saveState()
                canvas.setFont('Amiri-Bold', 16)
                canvas.drawRightString(doc.pagesize[0] - 40, doc.pagesize[1] - 40, bidi_title)

                # نطبع "رصيد أول المدة" مرئياً في مكان مخصص أعلى الجدول
                y = doc.pagesize[1] - 60
                x_start_balance = 120  # موقع التقريب لـ "رصيد أول المدة"
                canvas.setFont('Amiri-Bold', 12)
                # canvas.drawRightString(x_start_balance, y, "رصيد أول المدة")
                canvas.restoreState()

            elements.append(table)

            doc.build(elements, onFirstPage=page_header, onLaterPages=page_header)

            messagebox.showinfo("تم", f"تم إنشاء تقرير PDF مرتب حسب {order_field} بنجاح: {filename}")

        except Exception as e:
            messagebox.showerror("خطأ", f"حدث خطأ أثناء إنشاء التقرير: {e}")
        finally:
            conn.close()



    # def generate_pdf_report(self, from_date, to_date, order_field="category_name", filename="تقرير_المخزون.pdf"):
    #     conn = self.create_connection()
    #     if conn is None:
    #         messagebox.showerror("خطأ", "لا يمكن الاتصال بقاعدة البيانات لإنشاء التقرير")
    #         return
    #     try:
    #         cursor = conn.cursor()
    #         query = f"SELECT id, name, category_name FROM Products_Main WHERE deleted=0 ORDER BY {order_field}, name"
    #         cursor.execute(query)
    #         products = cursor.fetchall()

    #         pdfmetrics.registerFont(TTFont('Amiri-Bold', 'Amiri-Bold.ttf'))

    #         doc = SimpleDocTemplate(filename, pagesize=letter, rightMargin=30, leftMargin=30, topMargin=70, bottomMargin=18)
    #         styles = getSampleStyleSheet()
    #         styles.add(ParagraphStyle(name='ArabicRight', fontName='Amiri-Bold', fontSize=14, alignment=TA_RIGHT))

    #         elements = []

    #         title_text = f"تقرير حركة المخزون من {from_date} إلى {to_date}"
    #         reshaped_title = arabic_reshaper.reshape(title_text)
    #         bidi_title = bidi.algorithm.get_display(reshaped_title)
    #         elements.append(Paragraph(bidi_title, styles['ArabicRight']))
    #         elements.append(Spacer(1, 12))

    #         headers = ['القسم', 'المنتج', 'رصيد أول المدة', 'الإضافات', 'الصرف', 'رصيد آخر المدة', 'ملاحظات']
    #         reshaped_headers = [bidi.algorithm.get_display(arabic_reshaper.reshape(h)) for h in headers]

    #         data = [reshaped_headers]

    #         for prod_id, prod_name, category_name in products:
    #             cursor.execute("SELECT stock FROM Products_Main WHERE id=?", (prod_id,))
    #             initial_stock = cursor.fetchone()[0] or 0

    #             cursor.execute("""
    #                 SELECT SUM(CASE WHEN transaction_type='شراء' THEN quantity ELSE 0 END) -
    #                        SUM(CASE WHEN transaction_type='صرف' THEN quantity ELSE 0 END)
    #                 FROM Transactions_Log WHERE product_id=? AND date < ?
    #             """, (prod_id, from_date))
    #             net_before = cursor.fetchone()[0]
    #             if net_before is None:
    #                 net_before = 0
    #             start_balance = initial_stock + net_before

    #             cursor.execute("""
    #                 SELECT transaction_type, SUM(quantity), notes
    #                 FROM Transactions_Log
    #                 WHERE product_id=? AND date >= ? AND date <= ?
    #                 GROUP BY transaction_type, notes
    #             """, (prod_id, from_date, to_date))
    #             rows = cursor.fetchall()

    #             additions = sum(r[1] for r in rows if r[0] == 'شراء')
    #             deductions = sum(r[1] for r in rows if r[0] == 'صرف')
    #             end_balance = start_balance + additions - deductions

    #             price_notes = [r[2] for r in rows if r[0] == "تعديل سعر" and r[2]]
    #             notes_text = "; ".join(price_notes) if price_notes else "—"

    #             reshaped_values = [
    #                 bidi.algorithm.get_display(arabic_reshaper.reshape(category_name)),
    #                 bidi.algorithm.get_display(arabic_reshaper.reshape(prod_name)),
    #                 str(start_balance),
    #                 str(additions),
    #                 str(deductions),
    #                 str(end_balance),
    #                 bidi.algorithm.get_display(arabic_reshaper.reshape(notes_text))
    #             ]
    #             data.append(reshaped_values)

    #         def header_canvas(c, doc):
    #             c.saveState()
    #             c.setFont('Amiri-Bold', 16)
    #             c.drawRightString(doc.pagesize[0] - 40, doc.pagesize[1] - 40, bidi_title)
    #             x_positions = [520, 430, 330, 260, 190, 130, 30]
    #             y = doc.pagesize[1] - 60
    #             for i, h in enumerate(reshaped_headers):
    #                 c.drawRightString(x_positions[i], y, h)
    #             c.restoreState()

    #         table = Table(data, colWidths=[70, 90, 70, 70, 70, 70, 130], hAlign='RIGHT')
    #         table.setStyle(TableStyle([
    #             ('FONTNAME', (0,0), (-1,-1), 'Amiri-Bold'),
    #             ('FONTSIZE', (0,0), (-1,-1), 12),
    #             ('BACKGROUND', (0,0), (-1,0), colors.lightblue),
    #             ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
    #             ('ALIGN', (0,0), (-1,-1), 'RIGHT'),
    #             ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    #             ('LEFTPADDING', (0,0), (-1,-1), 6),
    #             ('RIGHTPADDING', (0,0), (-1,-1), 6),
    #         ]))

    #         elements.append(table)
    #         doc.build(elements, onFirstPage=header_canvas, onLaterPages=header_canvas)

    #         messagebox.showinfo("تم", f"تم إنشاء تقرير PDF مرتب حسب {order_field} بنجاح: {filename}")
    #     except Exception as e:
    #         messagebox.showerror("خطأ", f"حدث خطأ أثناء إنشاء التقرير: {e}")
    #     finally:
    #         conn.close()

def run():
    root = tk.Tk()
    app = ProductStockManager(root)
    root.mainloop()

if __name__ == "__main__":
    run()
