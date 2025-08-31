import tkinter as tk
from tkinter import ttk, messagebox
import pyodbc
from datetime import datetime

# ====== بيانات الاتصال بـ SQL Server ======
DB_CONFIG = {
    "driver": "{ODBC Driver 17 for SQL Server}",
    "server": "DESKTOP-U7C4QKT\\SQLEXPRESS",
    "database": "shop",
    "username": "sa",
    "password": "010",
}

class BranchProductWithdraw:
    def __init__(self, root):
        self.root = root
        self.root.title("سحب المنتجات للفروع")
        self.root.geometry("1200x700")
        self.entries = {}
        self.branch_totals = {}
        self.product_rows = {}  
        self.last_highlight = None
        self.active_branch_id = None  
        self.products_data = []  

        self.create_tables()
        self.setup_ui()

    def create_connection(self):
        try:
            conn = pyodbc.connect(
                f"DRIVER={DB_CONFIG['driver']};"
                f"SERVER={DB_CONFIG['server']};"
                f"DATABASE={DB_CONFIG['database']};"
                f"UID={DB_CONFIG['username']};"
                f"PWD={DB_CONFIG['password']};"
                f"TrustServerCertificate=yes;"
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
        IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='Branches_New' AND xtype='U')
        CREATE TABLE Branches_New (
            id INT IDENTITY(1,1) PRIMARY KEY,
            name NVARCHAR(255)
        )
        """)
        cursor.execute("""
        IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='Products_Main' AND xtype='U')
        CREATE TABLE Products_Main (
            id INT IDENTITY(1,1) PRIMARY KEY,
            name NVARCHAR(255),
            category_name NVARCHAR(255),
            price FLOAT,
            stock INT,
            deleted INT DEFAULT 0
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
            date DATETIME
        )
        """)
        conn.commit()
        conn.close()

    def setup_ui(self):
        main_frame = tk.Frame(self.root)
        main_frame.pack(fill="both", expand=True)

        header_frame = tk.Frame(main_frame, bd=2, relief=tk.RIDGE, bg="#f0f0f0")
        header_frame.pack(fill="x", pady=5)

        tk.Label(header_frame, text="اختر فرع للعمل عليه:", font=("Arial", 12), bg="#f0f0f0").pack(side="left", padx=6)
        self.branch_combo = ttk.Combobox(header_frame, width=30, state="readonly")
        self.branch_combo.pack(side="left", padx=6)

        tk.Button(header_frame, text="تحميل بيانات الفرع", font=("Arial", 12), 
                 command=self.load_branch_products).pack(side="left", padx=6)
        tk.Button(header_frame, text="مسح الكميات", font=("Arial", 12), 
                 command=self.clear_quantities).pack(side="left", padx=6)

        tk.Label(header_frame, text="ابحث عن منتج:", font=("Arial", 12), bg="#f0f0f0").pack(side="left", padx=(20,6))
        self.search_entry = tk.Entry(header_frame, font=("Arial", 12), width=30)
        self.search_entry.pack(side="left", padx=6)
        tk.Button(header_frame, text="بحث", font=("Arial", 12), command=self.search_product).pack(side="left", padx=6)
        self.search_entry.bind("<Return>", lambda e: self.search_product())

        tk.Button(header_frame, text="🔄 تحديث", font=("Arial", 12), 
                 command=self.refresh_data).pack(side="right", padx=6)

        container = tk.Frame(main_frame)
        container.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(container)
        self.canvas.pack(side="left", fill="both", expand=True)

        v_scroll = ttk.Scrollbar(container, orient="vertical", command=self.canvas.yview)
        v_scroll.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=v_scroll.set)

        self.inner_frame = tk.Frame(self.canvas)
        self.canvas.create_window((0, 0), window=self.inner_frame, anchor='nw')

        self.inner_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        button_frame = tk.Frame(main_frame)
        button_frame.pack(fill="x", pady=8)
        tk.Button(button_frame, text="💾 حفظ المسحوبات", bg="green", fg="white", 
                 font=("Arial", 14), command=self.save_withdrawals).pack(side="left", padx=10)
        tk.Button(button_frame, text="🚪 خروج", bg="red", fg="white", 
                 font=("Arial", 14), command=self.root.quit).pack(side="right", padx=10)

        self.load_branches()
        self.show_welcome_message()

    def clear_quantities(self):
        if not hasattr(self, 'active_branch_id') or not self.active_branch_id:
            messagebox.showinfo("معلومة", "يجب تحميل بيانات فرع أولاً")
            return

        for (branch_id, pid), (entry, stock, price, total_label) in self.entries.items():
            if branch_id == self.active_branch_id:
                entry.delete(0, tk.END)
                total_label.config(text="0.00")

        self.update_branch_total(self.active_branch_id)
        messagebox.showinfo("تم", "تم مسح جميع الكميات المدخلة")

    def _on_mousewheel(self, event):
        delta = -1 * (event.delta // 120)
        self.canvas.yview_scroll(delta, "units")

    def show_welcome_message(self):
        for widget in self.inner_frame.winfo_children():
            widget.destroy()

        welcome_frame = tk.Frame(self.inner_frame, bg="#e6f7ff", relief=tk.RAISED, bd=2)
        welcome_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        tk.Label(welcome_frame, text="مرحباً بك في نظام سحب المنتجات للفروع", 
               font=("Arial", 18, "bold"), bg="#e6f7ff", fg="#0066cc").pack(pady=30)

        tk.Label(welcome_frame, text="• اختر فرعاً من القائمة المنسدلة أعلاه", 
               font=("Arial", 14), bg="#e6f7ff").pack(pady=5)
        tk.Label(welcome_frame, text="• انقر على زر 'تحميل بيانات الفرع' لعرض المنتجات", 
               font=("Arial", 14), bg="#e6f7ff").pack(pady=5)
        tk.Label(welcome_frame, text="• أدخل الكمية المراد سحبها بجانب كل منتج", 
               font=("Arial", 14), bg="#e6f7ff").pack(pady=5)
        tk.Label(welcome_frame, text="• انقر على 'حفظ المسحوبات' لتسجيل العملية", 
               font=("Arial", 14), bg="#e6f7ff").pack(pady=5)

        tk.Label(welcome_frame, text="---", font=("Arial", 14), bg="#e6f7ff").pack(pady=10)
        tk.Label(welcome_frame, text="يمكنك استخدام حقل البحث للعثور على منتج معين", 
               font=("Arial", 12), bg="#e6f7ff", fg="#666").pack(pady=5)

    def load_branches(self):
        conn = self.create_connection()
        if conn is None:
            return
        cursor = conn.cursor()
        cursor.execute("SELECT id, name FROM Branches_New ORDER BY name")
        branches_data = cursor.fetchall()
        branches = [row[1] for row in branches_data]
        self.branches_dict = {row[1]: row[0] for row in branches_data}
        conn.close()
        self.branch_combo['values'] = branches
        if branches:
            self.branch_combo.current(0)

    def load_branch_products(self):
        selected_branch = self.branch_combo.get()
        if not selected_branch:
            messagebox.showerror("خطأ", "يرجى اختيار فرع أولاً")
            return

        conn = self.create_connection()
        if conn is None:
            return
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM Branches_New WHERE name=?", (selected_branch,))
        row = cursor.fetchone()
        if not row:
            messagebox.showerror("خطأ", "الفرع غير موجود في قاعدة البيانات")
            conn.close()
            return

        self.active_branch_id = row[0]
        self.active_branch_name = selected_branch

        cursor.execute("""
        SELECT id, name, category_name, ISNULL(stock,0), ISNULL(price,0)
        FROM Products_Main
        WHERE deleted = 0
        ORDER BY category_name, name
        """)
        self.products_data = cursor.fetchall()
        conn.close()

        self.display_products()

    def display_products(self):
        for widget in self.inner_frame.winfo_children():
            widget.destroy()
        self.entries.clear()
        self.branch_totals.clear()
        self.product_rows.clear()

        if not self.products_data:
            tk.Label(self.inner_frame, text="لا توجد منتجات متاحة", fg="red", font=("Arial", 16)).pack(pady=20)
            return

        branch_frame = tk.Frame(self.inner_frame, bg="#fff2cc", relief=tk.RAISED, bd=1)
        branch_frame.pack(fill=tk.X, pady=(10, 5), padx=3)
        tk.Label(branch_frame, text=f"فرع: {self.active_branch_name}", font=("Arial", 16, "bold"), bg="#fff2cc").pack(pady=5)
        branch_total_label = tk.Label(branch_frame, text=f"إجمالي الفرع: 0.00", font=("Arial", 14, "bold"), fg="blue", bg="#fff2cc")
        branch_total_label.pack(pady=5)
        self.branch_totals[self.active_branch_id] = {'label': branch_total_label, 'total': 0}

        header = tk.Frame(branch_frame, bg="#f7f7f7")
        header.pack(fill=tk.X, padx=5, pady=(0,5))
        titles = ["#", "التصنيف", "اسم المنتج", "المخزون", "السعر", "الكمية", "الإجمالي"]
        widths = [5,20,40,15,15,15,15]
        for t, w in zip(titles, widths):
            tk.Label(header, text=t, font=("Arial", 12, "bold"), width=w, anchor='w', bg="#f7f7f7").pack(side="left", padx=2)

        products_by_category = {}
        for pid, pname, cname, stock, price in self.products_data:
            if cname not in products_by_category:
                products_by_category[cname] = []
            products_by_category[cname].append((pid, pname, stock, price))

        global_counter = 1
        for cname, category_products in products_by_category.items():
            cat_frame = tk.Frame(self.inner_frame, bg="#e0e0e0", relief=tk.RAISED, bd=1)
            cat_frame.pack(fill=tk.X, pady=(10,2), padx=3)
            tk.Label(cat_frame, text=cname, font=("Arial", 14, "bold"), bg="#e0e0e0").pack(pady=3)

            for pid, pname, stock, price in category_products:
                row_frame = tk.Frame(self.inner_frame)
                row_frame.pack(fill=tk.X, pady=2, padx=3)
                row_frame.product_name = pname

                tk.Label(row_frame, text=str(global_counter), font=("Arial", 12), width=5, anchor="w").pack(side="left", padx=2)
                tk.Label(row_frame, text=cname, font=("Arial", 12), width=20, anchor="w").pack(side="left", padx=5)
                tk.Label(row_frame, text=pname, font=("Arial", 12), width=40, anchor="w").pack(side="left", padx=5)
                tk.Label(row_frame, text=str(stock), font=("Arial", 12), width=15, anchor="center", fg="red").pack(side="left", padx=5)
                tk.Label(row_frame, text=str(price), font=("Arial", 12), width=15, anchor="center").pack(side="left", padx=5)

                qty_entry = tk.Entry(row_frame, font=("Arial", 12), width=15, justify="right")
                qty_entry.pack(side="left", padx=5)
                total_label = tk.Label(row_frame, text="0.00", font=("Arial", 12), width=15, anchor="center", fg="blue")
                total_label.pack(side="left", padx=5)

                qty_entry.bind("<KeyRelease>", lambda e, bid=self.active_branch_id, pid=pid, 
                              pe=qty_entry, pr=price, st=stock, tl=total_label:
                              self.update_product_total(bid, pid, pe, pr, st, tl))

                self.entries[(self.active_branch_id, pid)] = (qty_entry, stock, price, total_label)
                self.product_rows[(self.active_branch_id, pid)] = row_frame
                global_counter += 1

    def update_product_total(self, branch_id, product_id, entry, price, stock, total_label):
        try:
            qty = float(entry.get())
        except ValueError:
            qty = 0
        if qty > stock:
            qty = stock
            entry.delete(0, tk.END)
            entry.insert(0, str(qty))
        total_label.config(text=f"{qty*price:.2f}")
        self.update_branch_total(branch_id)

    def update_branch_total(self, branch_id):
        total = 0
        for (bid, pid), (entry, stock, price, total_label) in self.entries.items():
            if bid == branch_id:
                try:
                    total += float(total_label.cget("text"))
                except:
                    continue
        if branch_id in self.branch_totals:
            self.branch_totals[branch_id]['label'].config(text=f"إجمالي الفرع: {total:.2f}")

    def search_product(self):
        term = self.search_entry.get().strip().lower()
        if not term:
            messagebox.showinfo("معلومة", "ادخل اسم المنتج أو جزء منه للبحث")
            return

        if not hasattr(self, 'active_branch_id') or not self.active_branch_id:
            messagebox.showinfo("معلومة", "يجب تحميل بيانات فرع أولاً")
            return

        for (bid, pid), (entry, stock, price, total_label) in self.entries.items():
            if bid != self.active_branch_id:
                continue
            row_frame = self.product_rows.get((bid, pid))
            if not row_frame:
                continue
            pname = getattr(row_frame, 'product_name', '').lower()
            if term in pname:
                self._scroll_to_widget(row_frame)
                self._highlight_row(row_frame)
                entry.focus_set()
                return
        messagebox.showinfo("نتيجة البحث", "لم يتم العثور على المنتج المطلوب")

    def _scroll_to_widget(self, widget):
        try:
            y = widget.winfo_y()
            self.canvas.yview_moveto(y / self.inner_frame.winfo_height())
        except:
            pass

    def _highlight_row(self, row_frame):
        if self.last_highlight and self.last_highlight.winfo_exists():
            try:
                self.last_highlight.config(bg=self.last_highlight.original_bg)
            except:
                pass
        if not hasattr(row_frame, 'original_bg'):
            row_frame.original_bg = row_frame.cget('bg')
        row_frame.config(bg='#fffaa8')
        self.last_highlight = row_frame

    def save_withdrawals(self):
        if not hasattr(self, 'active_branch_id') or not self.active_branch_id:
            messagebox.showinfo("معلومة", "يجب تحميل بيانات فرع أولاً")
            return

        conn = self.create_connection()
        if conn is None:
            return
        cursor = conn.cursor()
        now = datetime.now()
        now_str = now.strftime("%Y-%m-%d %H:%M:%S")
        today_str = now.strftime("%Y-%m-%d")
        saved_count = 0

        for (branch_id, pid), (entry, stock, price, total_label) in self.entries.items():
            if branch_id != self.active_branch_id:
                continue
            try:
                qty_text = entry.get().strip()
                if not qty_text:
                    continue
                qty = float(qty_text)
                if qty <= 0:
                    continue
                if qty > stock:
                    messagebox.showerror("خطأ", f"الكمية المدخلة أكبر من المخزون المتوفر: {qty} > {stock}")
                    continue

                cursor.execute("SELECT name FROM Products_Main WHERE id=?", (pid,))
                product_name = cursor.fetchone()[0]

                cursor.execute("""
                    SELECT id, quantity
                    FROM Transactions_Log
                    WHERE product_id=? AND branch_name=? AND transaction_type=? AND CONVERT(date, date) = ?
                    ORDER BY id DESC
                """, (pid, self.active_branch_name, 'سحب فرع', today_str))
                existing = cursor.fetchone()

                if existing:
                    trans_id, prev_qty = existing
                    new_qty = (prev_qty or 0) + qty
                    cursor.execute("""
                        UPDATE Transactions_Log
                        SET quantity=?, price=?, date=?
                        WHERE id=?
                    """, (new_qty, price, now_str, trans_id))
                else:
                    cursor.execute("""
                        INSERT INTO Transactions_Log(product_id, product_name, branch_name, transaction_type, quantity, price, date)
                        VALUES(?,?,?,?,?,?,?)
                    """, (pid, product_name, self.active_branch_name, 'سحب فرع', qty, price, now_str))

                new_stock = stock - qty
                cursor.execute("UPDATE Products_Main SET stock=? WHERE id=?", (new_stock, pid))
                saved_count += 1

                entry.delete(0, tk.END)
                total_label.config(text="0.00")

            except Exception as e:
                print("خطأ أثناء الحفظ:", e)
                continue

        conn.commit()
        conn.close()

        self.update_branch_total(self.active_branch_id)
        messagebox.showinfo("نجاح", f"تم حفظ {saved_count} سحب بنجاح")
        self.load_branch_products()

    def refresh_data(self):
        if hasattr(self, 'active_branch_id') and self.active_branch_id:
            self.load_branch_products()
        else:
            self.load_branches()

def run(*args, **kwargs):
    root = tk.Tk()
    app = BranchProductWithdraw(root)
    root.mainloop()

if __name__ == "__main__":
    run()
