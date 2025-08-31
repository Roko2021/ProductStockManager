import tkinter as tk
from tkinter import messagebox
import pyodbc

# ---------------------------
# بيانات الاتصال بـ SQL Server
# ---------------------------
DB_CONFIG = {
    "server": "DESKTOP-U7C4QKT\\SQLEXPRESS",  # غيّر حسب اسم السيرفر عندك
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

def run(event=None, root=None):
    own_root = False
    if root is None:
        root = tk.Tk()
        own_root = True
    root.title("إدارة الأقسام والمنتجات")
    root.geometry("700x450")

    # إنشاء الجدول لو مش موجود
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
        IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='Products_Main' AND xtype='U')
        CREATE TABLE Products_Main (
            id INT IDENTITY(1,1) PRIMARY KEY,
            name NVARCHAR(255) NOT NULL,
            category_name NVARCHAR(255),
            price FLOAT DEFAULT 0,
            last_entered_price FLOAT DEFAULT 0,
            stock INT DEFAULT 0,
            updated_at DATETIME DEFAULT GETDATE(),
            deleted BIT DEFAULT 0,
            display_order INT DEFAULT 0
        )
        """)
        conn.commit()

    conn = get_connection()
    cursor = conn.cursor()

    category_map = {}
    product_map = {}
    current_category = None

    # ---------------------------
    # الدوال
    # ---------------------------
    def refresh_categories():
        nonlocal category_map
        category_listbox.delete(0, tk.END)
        category_map.clear()
        cursor.execute("SELECT DISTINCT category_name FROM Products_Main WHERE deleted=0 ORDER BY category_name")
        categories = cursor.fetchall()
        for idx, (name,) in enumerate(categories, start=1):
            category_listbox.insert(tk.END, f"{idx}: {name}")
            category_map[idx] = name
        refresh_products(None)
        disable_category_buttons()

    def refresh_products(category_name):
        nonlocal product_map, current_category
        product_listbox.delete(0, tk.END)
        product_map.clear()

        if not category_name:
            product_listbox.insert(tk.END, "اختر قسمًا لعرض منتجاته")
            disable_product_buttons()
            return

        current_category = category_name
        cursor.execute("""
            SELECT id, name FROM Products_Main
            WHERE category_name=? AND deleted=0
            ORDER BY display_order ASC, id ASC
        """, category_name)
        products = cursor.fetchall()

        if not products:
            product_listbox.insert(tk.END, "لا توجد منتجات لهذا القسم")
            disable_product_buttons()
        else:
            for idx, (product_id, name) in enumerate(products, start=1):
                product_listbox.insert(tk.END, f"{idx}: {name}")
                product_map[idx] = product_id
            disable_product_buttons()

    def disable_product_buttons():
        edit_product_button.config(state=tk.DISABLED)
        delete_product_button.config(state=tk.DISABLED)
        move_up_button.config(state=tk.DISABLED)
        move_down_button.config(state=tk.DISABLED)

    def disable_category_buttons():
        edit_category_button.config(state=tk.DISABLED)
        delete_category_button.config(state=tk.DISABLED)

    def on_category_select(event):
        selection = category_listbox.curselection()
        if not selection:
            disable_category_buttons()
            return
        index = int(category_listbox.get(selection[0]).split(":")[0])
        category_name = category_map[index]
        refresh_products(category_name)
        edit_category_button.config(state=tk.NORMAL)
        delete_category_button.config(state=tk.NORMAL)

    def on_product_select(event):
        selection = product_listbox.curselection()
        if selection:
            edit_product_button.config(state=tk.NORMAL)
            delete_product_button.config(state=tk.NORMAL)
            move_up_button.config(state=tk.NORMAL)
            move_down_button.config(state=tk.NORMAL)
        else:
            disable_product_buttons()

    def add_category():
        name = category_entry.get().strip()
        if not name:
            messagebox.showwarning("تحذير", "ادخل اسم القسم")
            return
        cursor.execute("SELECT COUNT(*) FROM Products_Main WHERE category_name=? AND deleted=0", name)
        if cursor.fetchone()[0] > 0:
            messagebox.showwarning("تحذير", "هذا القسم موجود بالفعل")
            return
        cursor.execute("""
            INSERT INTO Products_Main
            (name, category_name, price, last_entered_price, stock, updated_at, deleted, display_order)
            VALUES (?, ?, 0, 0, 0, GETDATE(), 0, 0)
        """, "untitled", name)
        conn.commit()
        category_entry.delete(0, tk.END)
        refresh_categories()
        messagebox.showinfo("نجاح", f"تم إضافة القسم '{name}'")

    def edit_category():
        selection = category_listbox.curselection()
        if not selection: return
        index = int(category_listbox.get(selection[0]).split(":")[0])
        old_name = category_map[index]
        new_name = category_entry.get().strip()
        if not new_name: return
        cursor.execute("UPDATE Products_Main SET category_name=? WHERE category_name=?", new_name, old_name)
        conn.commit()
        category_entry.delete(0, tk.END)
        refresh_categories()

    def delete_category():
        selection = category_listbox.curselection()
        if not selection: return
        index = int(category_listbox.get(selection[0]).split(":")[0])
        category_name = category_map[index]
        cursor.execute("UPDATE Products_Main SET deleted=1 WHERE category_name=?", category_name)
        conn.commit()
        refresh_categories()

    def add_product():
        selection = category_listbox.curselection()
        if not selection: return
        index = int(category_listbox.get(selection[0]).split(":")[0])
        category_name = category_map[index]
        name = product_entry.get().strip()
        if not name: return
        cursor.execute("SELECT COALESCE(MAX(display_order),0)+1 FROM Products_Main WHERE category_name=? AND deleted=0", category_name)
        order = cursor.fetchone()[0]
        cursor.execute("INSERT INTO Products_Main (name, category_name, display_order) VALUES (?,?,?)", name, category_name, order)
        conn.commit()
        product_entry.delete(0, tk.END)
        refresh_products(category_name)

    # ========================
    # الدوال المضافة (من SQLite)
    # ========================
    def edit_product():
        selection = product_listbox.curselection()
        if not selection: return
        index = int(product_listbox.get(selection[0]).split(":")[0])
        product_id = product_map[index]
        new_name = product_entry.get().strip()
        if not new_name: return
        cursor.execute("UPDATE Products_Main SET name=? WHERE id=?", new_name, product_id)
        conn.commit()
        product_entry.delete(0, tk.END)
        refresh_products(current_category)

    def delete_product():
        selection = product_listbox.curselection()
        if not selection: return
        index = int(product_listbox.get(selection[0]).split(":")[0])
        product_id = product_map[index]
        cursor.execute("UPDATE Products_Main SET deleted=1 WHERE id=?", product_id)
        conn.commit()
        refresh_products(current_category)

    def move_up():
        selection = product_listbox.curselection()
        if not selection: return
        index = int(product_listbox.get(selection[0]).split(":")[0])
        product_id = product_map[index]
        cursor.execute("SELECT id, display_order FROM Products_Main WHERE category_name=? AND deleted=0 ORDER BY display_order ASC, id ASC", current_category)
        products = cursor.fetchall()
        for i, (pid, order) in enumerate(products):
            if pid == product_id and i > 0:
                prev_pid, prev_order = products[i-1]
                cursor.execute("UPDATE Products_Main SET display_order=? WHERE id=?", prev_order, pid)
                cursor.execute("UPDATE Products_Main SET display_order=? WHERE id=?", order, prev_pid)
                conn.commit()
                refresh_products(current_category)
                product_listbox.selection_set(i-1)
                break

    def move_down():
        selection = product_listbox.curselection()
        if not selection: return
        index = int(product_listbox.get(selection[0]).split(":")[0])
        product_id = product_map[index]
        cursor.execute("SELECT id, display_order FROM Products_Main WHERE category_name=? AND deleted=0 ORDER BY display_order ASC, id ASC", current_category)
        products = cursor.fetchall()
        for i, (pid, order) in enumerate(products):
            if pid == product_id and i < len(products)-1:
                next_pid, next_order = products[i+1]
                cursor.execute("UPDATE Products_Main SET display_order=? WHERE id=?", next_order, pid)
                cursor.execute("UPDATE Products_Main SET display_order=? WHERE id=?", order, next_pid)
                conn.commit()
                refresh_products(current_category)
                product_listbox.selection_set(i+1)
                break

    # ---------------------------
    # الواجهة
    # ---------------------------
    frame1 = tk.LabelFrame(root, text="الأقسام", padx=10, pady=10)
    frame1.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)
    category_listbox = tk.Listbox(frame1, width=30, height=15)
    category_listbox.pack(pady=5, fill=tk.BOTH, expand=True)
    category_listbox.bind("<<ListboxSelect>>", on_category_select)
    category_entry = tk.Entry(frame1)
    category_entry.pack(pady=2, fill=tk.X)
    btn_frame1 = tk.Frame(frame1)
    btn_frame1.pack(pady=5)
    tk.Button(btn_frame1, text="إضافة", command=add_category, width=10).pack(side=tk.LEFT, padx=2)
    edit_category_button = tk.Button(btn_frame1, text="تعديل", command=edit_category, state=tk.DISABLED, width=10)
    edit_category_button.pack(side=tk.LEFT, padx=2)
    delete_category_button = tk.Button(btn_frame1, text="حذف", command=delete_category, state=tk.DISABLED, width=10)
    delete_category_button.pack(side=tk.LEFT, padx=2)

    frame2 = tk.LabelFrame(root, text="المنتجات", padx=10, pady=10)
    frame2.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)
    product_listbox = tk.Listbox(frame2, width=30, height=15)
    product_listbox.pack(pady=5, fill=tk.BOTH, expand=True)
    product_listbox.bind("<<ListboxSelect>>", on_product_select)
    product_entry = tk.Entry(frame2)
    product_entry.pack(pady=2, fill=tk.X)
    btn_frame2 = tk.Frame(frame2)
    btn_frame2.pack(pady=5)
    tk.Button(btn_frame2, text="إضافة", command=add_product, width=10).pack(side=tk.LEFT, padx=2)
    edit_product_button = tk.Button(btn_frame2, text="تعديل", command=edit_product, state=tk.DISABLED, width=10)
    edit_product_button.pack(side=tk.LEFT, padx=2)
    delete_product_button = tk.Button(btn_frame2, text="حذف", command=delete_product, state=tk.DISABLED, width=10)
    delete_product_button.pack(side=tk.LEFT, padx=2)
    move_frame = tk.Frame(frame2)
    move_frame.pack(pady=5)
    move_up_button = tk.Button(move_frame, text="↑ رفع", command=move_up, state=tk.DISABLED, width=10)
    move_up_button.pack(side=tk.LEFT, padx=2)
    move_down_button = tk.Button(move_frame, text="↓ إنزال", command=move_down, state=tk.DISABLED, width=10)
    move_down_button.pack(side=tk.LEFT, padx=2)

    refresh_categories()

    if own_root:
        root.mainloop()
    conn.close()

if __name__ == "__main__":
    run()
