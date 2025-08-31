import tkinter as tk
from tkinter import ttk, messagebox
import pyodbc
from datetime import datetime

# ====== إعدادات الاتصال بـ SQL Server ======
DB_CONFIG = {
    "server": "DESKTOP-U7C4QKT\\SQLEXPRESS",  # غيّر اسم السيرفر بتاعك
    "database": "shop",                       # غيّر اسم الداتابيز
    "username": "sa",                         # يوزر
    "password": "010",                        # باسورد
}

def get_connection():
    """فتح اتصال بقاعدة بيانات SQL Server"""
    conn_str = (
        "DRIVER={ODBC Driver 17 for SQL Server};"
        f"SERVER={DB_CONFIG['server']};"
        f"DATABASE={DB_CONFIG['database']};"
        f"UID={DB_CONFIG['username']};"
        f"PWD={DB_CONFIG['password']}"
    )
    return pyodbc.connect(conn_str)


def run(master):
    class PriceManager:
        def __init__(self, root):
            self.root = root
            self.root.title("تعديل أسعار المنتجات (مع سجل التاريخ)")
            self.root.geometry("900x600")

            self.setup_ui()
            self.load_products()

        def setup_ui(self):
            top = tk.Frame(self.root)
            top.pack(fill=tk.X, padx=10, pady=10)

            tk.Label(top, text="القسم:", font=("Arial", 18, "bold")).pack(side=tk.LEFT)
            self.category_cb = ttk.Combobox(top, state="readonly", width=30)
            self.category_cb.pack(side=tk.LEFT, padx=8)

            tk.Button(top, text="تحديث", command=self.load_products).pack(side=tk.LEFT, padx=5)

            # جدول
            header = tk.Frame(self.root)
            header.pack(fill=tk.X, padx=10)
            for txt, w in [("م",5), ("القسم",20), ("المنتج",25), ("السعر الحالى",12), ("سعر جديد",12)]:
                tk.Label(header, text=txt, font=("Arial",18,"bold"), width=w, anchor="w").pack(side=tk.LEFT, padx=3)

            self.list_container = tk.Frame(self.root)
            self.list_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

            self.canvas = tk.Canvas(self.list_container)
            self.scroll = ttk.Scrollbar(self.list_container, orient="vertical", command=self.canvas.yview)
            self.inner = tk.Frame(self.canvas)
            self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
            self.win = self.canvas.create_window((0,0), window=self.inner, anchor="nw")
            self.canvas.configure(yscrollcommand=self.scroll.set)

            self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            self.scroll.pack(side=tk.RIGHT, fill=tk.Y)
            self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self.win, width=e.width))

            # ✅ تفعيل بكرة الماوس
            self.canvas.bind_all("<MouseWheel>", self.on_mousewheel)      # ويندوز
            self.canvas.bind_all("<Button-4>", self.on_mousewheel_linux)  # لينكس Scroll up
            self.canvas.bind_all("<Button-5>", self.on_mousewheel_linux)  # لينكس Scroll down

            bottom = tk.Frame(self.root)
            bottom.pack(pady=10)
            tk.Button(bottom, text="💾 حفظ التغييرات", bg="green", fg="white", command=self.save).pack(side=tk.LEFT, padx=10)
            tk.Button(bottom, text="إغلاق", bg="red", fg="white", command=self.root.destroy).pack(side=tk.LEFT, padx=10)

            # تعبئة الأقسام من Products_Main
            conn = get_connection()
            c = conn.cursor()
            c.execute("SELECT DISTINCT category_name FROM Products_Main WHERE deleted=0 ORDER BY category_name")
            cats = [row[0] for row in c.fetchall()]
            conn.close()

            self.category_cb["values"] = cats
            self.category_cb.bind("<<ComboboxSelected>>", lambda e: self.load_products())

            self.rows = []  # لتخزين بيانات الصفوف (product_id, old_label, new_entry)

        def on_mousewheel(self, event):
            """ سكرول بالماوس (ويندوز) """
            self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")

        def on_mousewheel_linux(self, event):
            """ سكرول بالماوس (لينكس) """
            if event.num == 4:
                self.canvas.yview_scroll(-1, "units")
            elif event.num == 5:
                self.canvas.yview_scroll(1, "units")

        def load_products(self):
            # مسح السابق
            for w in self.inner.winfo_children():
                w.destroy()
            self.rows.clear()

            sel_cat_name = self.category_cb.get()

            conn = get_connection()
            c = conn.cursor()

            if sel_cat_name:
                c.execute("""
                    SELECT id, name, category_name, price
                    FROM Products_Main
                    WHERE deleted=0 AND category_name=?
                    ORDER BY name
                """, (sel_cat_name,))
            else:
                c.execute("""
                    SELECT id, name, category_name, price
                    FROM Products_Main
                    WHERE deleted=0
                    ORDER BY category_name, name
                """)
            products = c.fetchall()
            conn.close()

            idx = 1
            for pid, pname, cname, price in products:
                row = tk.Frame(self.inner)
                row.pack(fill=tk.X, pady=2)

                tk.Label(row, text=str(idx), width=5, anchor="w").pack(side=tk.LEFT, padx=3)
                tk.Label(row, text=cname, width=20, anchor="w").pack(side=tk.LEFT, padx=3)
                tk.Label(row, text=pname, width=25, anchor="w").pack(side=tk.LEFT, padx=3)

                old_label = tk.Label(row, text=str(price), width=12, anchor="center", fg="blue")
                old_label.pack(side=tk.LEFT, padx=3)

                new_entry = tk.Entry(row, width=12, justify="right")
                new_entry.pack(side=tk.LEFT, padx=3)

                self.rows.append((pid, pname, old_label, new_entry))
                idx += 1

        def save(self):
            conn = get_connection()
            c = conn.cursor()
            saved = 0
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            for pid, pname, old_label, new_entry in self.rows:
                txt = new_entry.get().strip()
                if not txt:
                    continue
                try:
                    new_price = float(txt)
                    if new_price < 0:
                        messagebox.showerror("خطأ", "لا يمكن أن يكون السعر سالبًا")
                        continue

                    try:
                        old_price = float(old_label.cget("text"))
                    except:
                        old_price = 0.0

                    if abs(new_price - old_price) < 1e-9:
                        continue

                    # تحديث السعر في Products_Main
                    c.execute("UPDATE Products_Main SET price=? WHERE id=?", (new_price, pid))

                    # تسجيل الحركة في Transactions_Log
                    c.execute("""
                        INSERT INTO Transactions_Log (product_id, product_name, transaction_type, old_price, new_price, date)
                        VALUES (?, ?, N'تحديث سعر', ?, ?, ?)
                    """, (pid, pname, old_price, new_price, now))

                    old_label.config(text=str(new_price))
                    new_entry.delete(0, tk.END)
                    saved += 1

                except ValueError:
                    messagebox.showerror("خطأ", "قيمة السعر غير صحيحة")
                    continue

            conn.commit()
            conn.close()
            if saved:
                messagebox.showinfo("نجاح", f"تم حفظ {saved} سعر وتسجيل التاريخ.")
            else:
                messagebox.showinfo("معلومة", "لم يتم تعديل أي سعر.")

    # إنشاء نافذة فرعية من الـ Launcher
    root = tk.Toplevel(master)
    app = PriceManager(root)
