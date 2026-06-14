import sys
import os
import json
import requests
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from PIL import Image, ImageTk, ImageFilter

# --- Función Brújula (Para que el .exe encuentre imágenes) ---
def resolver_ruta(ruta_relativa):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, ruta_relativa)
    return os.path.join(os.path.abspath("."), ruta_relativa)

API_URL = "http://127.0.0.1:5000" # URL LOCAL PARA PRUEBAS DE LA V1.0

RESOLUCION_INICIAL = "1280x720"
ALERTA_STOCK_INICIAL = 5

CARPETA_BASE = os.path.expanduser("~")
CARPETA_RAIZ = os.path.join(CARPETA_BASE, "JorgeChavez_POS")
CARPETA_TICKETS_VENTAS = os.path.join(CARPETA_RAIZ, "Tickets_Ventas")

# Imágenes
IMG_FONDO = resolver_ruta("fondo.png")
IMG_LOGO = resolver_ruta("logo_jc.png")

# Variables Globales
sede_actual_id = None
sede_actual_nombre = None
usuario_actual_nombre = "Desconocido"
carrito = []
ROL_ACTUAL = None
CATALOGO_CACHE = []
SEDES_CACHE = []
background_image_tk = None
root = None
alerta_stock_var = None

# --- Helpers ---
def cargar_configuracion():
    os.makedirs(CARPETA_RAIZ, exist_ok=True)
    os.makedirs(CARPETA_TICKETS_VENTAS, exist_ok=True)

def api_get(ruta):
    try:
        r = requests.get(f"{API_URL}{ruta}", timeout=10)
        if r.status_code == 200:
            return r.json()
        return None
    except:
        return None

def api_post(ruta, datos, metodo="POST"):
    try:
        if metodo == "PUT":
            r = requests.put(f"{API_URL}{ruta}", json=datos, timeout=10)
        elif metodo == "DELETE":
            r = requests.delete(f"{API_URL}{ruta}", timeout=10)
        else:
            r = requests.post(f"{API_URL}{ruta}", json=datos, timeout=10)
        
        if r.status_code in [200, 201]:
            return r.json()
        return None
    except:
        return None

# --- Lógica Principal ---
def cambiar_sede(e=None):
    global carrito
    try:
        txt = cb_sedes.get()
        if txt and "ID:" in txt:
            sid = int(txt.split("ID:")[1].replace(")", "").strip())
            nombre = txt.split(" (ID")[0].strip()
            
            if sede_actual_id and sede_actual_nombre:
                sede_actual_id.set(sid)
                sede_actual_nombre.set(nombre)
                cargar_inventario()
                carrito = []
                actualizar_carrito()
    except Exception as e:
        messagebox.showerror("Error", f"No se pudo cambiar de sede: {e}")

def cargar_sedes_gui():
    global SEDES_CACHE
    try:
        data = api_get("/sedes")
        if data:
            SEDES_CACHE = data
            vals = [f"{s['nombre']} (ID:{s['id']})" for s in data]
            cb_sedes['values'] = vals
            if vals and sede_actual_id and not sede_actual_id.get():
                cb_sedes.current(0)
                cambiar_sede(None)
        else:
            if root: root.after(2000, cargar_sedes_gui)
    except:
        if root: root.after(2000, cargar_sedes_gui)

def buscar_producto(event=None):
    try:
        term = entry_buscar_inventario.get().strip()
        if not term:
            cargar_inventario()
            return
        if not sede_actual_id or not sede_actual_id.get():
            return
        
        data = api_post("/inventario/buscar", {"sede_id": sede_actual_id.get(), "termino": term})
        tree_inv.delete(*tree_inv.get_children())
        
        if data and alerta_stock_var:
            umbral = alerta_stock_var.get()
            for p in data:
                tags = ('bajo',) if p.get('cantidad', 0) <= umbral else ()
                tree_inv.insert("", "end", iid=p['id'], 
                              values=(p.get('codigo_barras', ''), p.get('id_producto', ''), 
                                      p.get('nombre', ''), p.get('cantidad', 0), 
                                      f"${p.get('precio', 0):.2f}"), tags=tags)
    except Exception as e:
        messagebox.showerror("Error", f"Error en búsqueda: {e}")

def cargar_inventario():
    try:
        if not sede_actual_id or not sede_actual_id.get(): return
        data = api_get(f"/inventario/{sede_actual_id.get()}")
        tree_inv.delete(*tree_inv.get_children())
        tree_inv_venta.delete(*tree_inv_venta.get_children())
        
        if data and alerta_stock_var:
            umbral = alerta_stock_var.get()
            for p in data:
                tags = ('bajo',) if p.get('cantidad', 0) <= umbral else ()
                tree_inv.insert("", "end", iid=p['id'], 
                              values=(p.get('codigo_barras', ''), p.get('id_producto', ''), 
                                      p.get('nombre', ''), p.get('cantidad', 0), 
                                      f"${p.get('precio', 0):.2f}"), tags=tags)
                tree_inv_venta.insert("", "end", iid=p['id'], 
                                    values=(p.get('id_producto', ''), p.get('nombre', ''), 
                                            p.get('cantidad', 0), f"${p.get('precio', 0):.2f}"))
    except Exception as e:
        messagebox.showerror("Error", f"Error al cargar inventario: {e}")

# --- SCANNER ---
def scan_codigo_inv(event):
    try:
        code = entry_codigo.get().strip()
        if not code or not sede_actual_id.get(): return
        
        res = api_post("/inventario/buscar_codigo", {"sede_id": sede_actual_id.get(), "codigo_barras": code})
        
        if res and "id" in res:
            if modo_super.get():
                api_post("/inventario/anadir_stock", {"id": res['id'], "cantidad": 1})
                cargar_inventario()
                entry_codigo.delete(0, tk.END)
            else:
                entry_id.delete(0, tk.END); entry_id.insert(0, res.get('id_producto', ''))
                entry_nombre.delete(0, tk.END); entry_nombre.insert(0, res.get('nombre', ''))
                entry_cant.delete(0, tk.END); entry_cant.insert(0, res.get('cantidad', 0))
                entry_precio.delete(0, tk.END); entry_precio.insert(0, res.get('precio', 0))
        else:
            if not modo_super.get():
                messagebox.showinfo("Nuevo Producto", "Código nuevo. Ingresa nombre y precio para guardarlo.")
                entry_id.focus()
            entry_codigo.delete(0, tk.END)
    except:
        entry_codigo.delete(0, tk.END)

def agregar_producto():
    try:
        if not sede_actual_id.get(): return
        codigo, id_prod, nombre = entry_codigo.get().strip(), entry_id.get().strip(), entry_nombre.get().strip()
        cantidad, precio = entry_cant.get().strip(), entry_precio.get().strip()
        
        if not all([codigo, id_prod, nombre, cantidad, precio]): return
        
        d = {
            "sede_id": sede_actual_id.get(), "codigo_barras": codigo, "id_producto": id_prod,
            "nombre": nombre, "cantidad": int(cantidad), "precio": float(precio)
        }
        if api_post("/inventario/agregar", d):
            messagebox.showinfo("Éxito", "Producto agregado")
            limpiar_form_inv()
            cargar_inventario()
    except Exception as e:
        messagebox.showerror("Error", f"Error: {e}")

def limpiar_form_inv():
    for e in [entry_codigo, entry_id, entry_nombre, entry_cant, entry_precio]:
        e.delete(0, tk.END)

def scan_venta(event):
    global carrito
    try:
        code = e_scan_venta.get().strip()
        if not code or not sede_actual_id.get(): return
        
        res = api_post("/inventario/buscar_codigo", {"sede_id": sede_actual_id.get(), "codigo_barras": code})
        
        if res and "id" in res and res.get('cantidad', 0) > 0:
            stock = res.get('cantidad', 0)
            cant = simpledialog.askinteger("Cantidad", f"¿Cuántas unidades de '{res.get('nombre', '')}'?", minvalue=1, maxvalue=stock)
            if not cant: return
            
            exist = next((x for x in carrito if x['id'] == res['id']), None)
            if exist: exist['cantidad'] += cant
            else:
                carrito.append({
                    "id": res['id'], "id_producto": res.get('id_producto', ''),
                    "nombre": res.get('nombre', ''), "cantidad": cant, "precio": res.get('precio', 0)
                })
            actualizar_carrito()
        e_scan_venta.delete(0, tk.END)
    except:
        e_scan_venta.delete(0, tk.END)

def anadir_manual_venta():
    global carrito
    try:
        sel = tree_inv_venta.selection()
        if not sel: return
        
        pid = int(sel[0])
        vals = tree_inv_venta.item(sel[0], "values")
        stock = int(vals[2])
        if stock <= 0: return
        
        cant = simpledialog.askinteger("Cantidad", "Cantidad a agregar:", minvalue=1, maxvalue=stock)
        if not cant: return
        
        exist = next((x for x in carrito if x['id'] == pid), None)
        if exist: exist['cantidad'] += cant
        else:
            carrito.append({
                "id": pid, "id_producto": vals[0], "nombre": vals[1],
                "cantidad": cant, "precio": float(vals[3].replace("$", ""))
            })
        actualizar_carrito()
    except Exception as e:
        messagebox.showerror("Error", f"Error: {e}")

def quitar_carrito():
    global carrito
    sel = tree_cart.selection()
    if not sel: return
    nombre_producto = tree_cart.item(sel[0], "values")[0]
    carrito = [c for c in carrito if c['nombre'] != nombre_producto]
    actualizar_carrito()

def actualizar_carrito():
    tree_cart.delete(*tree_cart.get_children())
    total = sum(i['cantidad'] * i['precio'] for i in carrito)
    for i in carrito:
        tree_cart.insert("", "end", values=(i['nombre'], i['cantidad'], f"${i['precio']:.2f}", f"${(i['cantidad'] * i['precio']):.2f}"))
    lbl_total.config(text=f"Total: ${total:.2f}")

# --- VENTA SIMPLIFICADA V1.0 ---
def finalizar_venta():
    """Finaliza la venta directamente al contado sin preguntar opciones avanzadas"""
    global carrito
    try:
        if not carrito:
            messagebox.showwarning("Carrito vacío", "Agrega productos antes de finalizar")
            return
        
        # V1.0 - Solo procesa al contado
        procesar("contado", None)
    except Exception as e:
        messagebox.showerror("Error", f"Error: {e}")

def procesar(tipo, deudor):
    global carrito
    if not sede_actual_id.get(): return
    
    datos = {
        "sede_id": sede_actual_id.get(),
        "carrito": carrito,
        "tipo_venta": tipo,
        "nombre_deudor": deudor
    }
    
    if api_post("/ventas/finalizar", datos):
        imprimir_ticket_venta(tipo, deudor)
        messagebox.showinfo("Venta Exitosa", "Venta registrada correctamente")
        carrito = []
        actualizar_carrito()
        cargar_inventario()
    else:
        messagebox.showerror("Error", "No se pudo registrar la venta")

def imprimir_ticket_venta(tipo, deudor):
    try:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        path = os.path.join(CARPETA_TICKETS_VENTAS, f"ticket_{timestamp}.pdf")
        
        c = canvas.Canvas(path, pagesize=(165, 800))
        centro_x = 165 / 2
        y = 780
        
        c.setFont("Helvetica-Bold", 12)
        c.drawCentredString(centro_x, y, "JORGE CHAVEZ")
        y -= 20
        
        c.setFont("Helvetica-Bold", 9)
        c.drawCentredString(centro_x, y, "DISTRIBUIDOR - TICKET V1.0")
        y -= 15
        
        c.setStrokeColorRGB(0.5, 0.5, 0.5)
        c.line(10, y, 155, y)
        y -= 15
        
        c.setFont("Helvetica", 9)
        c.drawString(10, y, f"Fecha: {datetime.now().strftime('%d/%m/%Y %H:%M')}")
        y -= 12
        c.drawString(10, y, f"Venta al Contado (Mostrador)")
        y -= 15
        
        c.line(10, y, 155, y)
        y -= 15
        
        c.setFont("Helvetica", 8)
        total = 0
        for i in carrito:
            sub = i['cantidad'] * i['precio']
            total += sub
            prod_nom = i['nombre'][:18] + ".." if len(i['nombre']) > 18 else i['nombre']
            c.drawString(10, y, f"{i['cantidad']} x {prod_nom}")
            c.drawRightString(155, y, f"${sub:.2f}")
            y -= 12
        
        y -= 5
        c.line(10, y, 155, y)
        y -= 15
        
        c.setFont("Helvetica-Bold", 11)
        c.drawRightString(155, y, f"TOTAL: ${total:.2f}")
        
        c.save()
        
        if messagebox.askyesno("Ticket Generado", "¿Abrir ticket de venta?"):
            os.startfile(path)
    except Exception as e:
        messagebox.showerror("Error", f"No se pudo crear el ticket: {e}")

# --- FUNCION PRINCIPAL GUI REDUCIDA V1.0 ---
def iniciar_aplicacion_principal(rol_usuario, nombre_usuario_login):
    global root, alerta_stock_var, modo_super, sede_actual_id, sede_actual_nombre
    global ROL_ACTUAL, usuario_actual_nombre
    global entry_codigo, entry_id, entry_nombre, entry_cant, entry_precio, tree_inv
    global tree_inv_venta, tree_cart, lbl_total, e_scan_venta
    global cb_sedes, entry_buscar_inventario

    try:
        ROL_ACTUAL = rol_usuario
        usuario_actual_nombre = nombre_usuario_login
        
        root = tk.Tk()
        root.geometry(RESOLUCION_INICIAL)
        root.title(f"Jorge Chavez Distribuidor V1.0 - Transaccional Base")
        
        sede_actual_id = tk.IntVar()
        sede_actual_nombre = tk.StringVar()
        alerta_stock_var = tk.IntVar(value=ALERTA_STOCK_INICIAL)
        modo_super = tk.BooleanVar()

        f_top = tk.Frame(root, bg="#333")
        f_top.pack(fill="x")
        tk.Label(f_top, text="SEDE:", fg="white", bg="#333", font=("Arial", 10, "bold")).pack(side="left", padx=5)
        cb_sedes = ttk.Combobox(f_top, textvariable=sede_actual_nombre, state="readonly", width=30)
        cb_sedes.pack(side="left", padx=5)
        cb_sedes.bind("<<ComboboxSelected>>", cambiar_sede)

        nb = ttk.Notebook(root)
        nb.pack(fill="both", expand=True, padx=5, pady=5)

        # 1. PESTAÑA INVENTARIO
        p_inv = tk.Frame(nb)
        nb.add(p_inv, text="📦 Inventario")
        
        f_bus = tk.Frame(p_inv)
        f_bus.pack(fill="x", padx=10, pady=5)
        tk.Label(f_bus, text="🔍 Buscar:").pack(side="left", padx=5)
        entry_buscar_inventario = tk.Entry(f_bus)
        entry_buscar_inventario.pack(side="left", fill="x", expand=True, padx=5)
        entry_buscar_inventario.bind("<Return>", buscar_producto)
        tk.Button(f_bus, text="Buscar", command=buscar_producto, bg="lightblue").pack(side="left", padx=5)
        
        f_form = tk.LabelFrame(p_inv, text="Datos del Producto", padx=10, pady=10)
        f_form.pack(pady=5, padx=10, fill="x")
        
        tk.Checkbutton(f_form, text="⚡ Modo Supermercado (Escanea = +1)", variable=modo_super, font=("Arial", 9, "bold")).grid(row=0, column=0, columnspan=2, pady=5)
        
        tk.Label(f_form, text="Código de Barras:").grid(row=1, column=0, sticky="e", padx=5, pady=2)
        entry_codigo = tk.Entry(f_form, width=30)
        entry_codigo.grid(row=1, column=1, padx=5, pady=2); entry_codigo.bind("<Return>", scan_codigo_inv)
        
        tk.Label(f_form, text="ID Producto:").grid(row=2, column=0, sticky="e", padx=5, pady=2)
        entry_id = tk.Entry(f_form, width=30); entry_id.grid(row=2, column=1, padx=5, pady=2)
        
        tk.Label(f_form, text="Nombre:").grid(row=3, column=0, sticky="e", padx=5, pady=2)
        entry_nombre = tk.Entry(f_form, width=30); entry_nombre.grid(row=3, column=1, padx=5, pady=2)
        
        tk.Label(f_form, text="Cantidad:").grid(row=4, column=0, sticky="e", padx=5, pady=2)
        entry_cant = tk.Entry(f_form, width=30); entry_cant.grid(row=4, column=1, padx=5, pady=2)
        
        tk.Label(f_form, text="Precio:").grid(row=5, column=0, sticky="e", padx=5, pady=2)
        entry_precio = tk.Entry(f_form, width=30); entry_precio.grid(row=5, column=1, padx=5, pady=2)
        
        f_btn = tk.Frame(p_inv)
        f_btn.pack(pady=10)
        tk.Button(f_btn, text="➕ Agregar Nuevo", bg="#90EE90", command=agregar_producto).pack(side="left", padx=5)
        tk.Button(f_btn, text="🧹 Limpiar", command=limpiar_form_inv).pack(side="left", padx=5)
        
        frame_tree_inv = tk.Frame(p_inv)
        frame_tree_inv.pack(fill="both", expand=True, padx=10, pady=5)
        scrollbar_inv = ttk.Scrollbar(frame_tree_inv)
        scrollbar_inv.pack(side="right", fill="y")
        tree_inv = ttk.Treeview(frame_tree_inv, columns=("c", "i", "n", "s", "p"), show="headings", yscrollcommand=scrollbar_inv.set)
        tree_inv.pack(fill="both", expand=True); scrollbar_inv.config(command=tree_inv.yview)
        
        for c, h, w in zip(["c", "i", "n", "s", "p"], ["Código", "ID", "Nombre", "Stock", "Precio"], [120, 100, 300, 80, 100]):
            tree_inv.heading(c, text=h); tree_inv.column(c, width=w)
        tree_inv.tag_configure('bajo', background='#FFB6C1')

        # 2. PUNTO DE VENTA
        p_pos = tk.Frame(nb)
        nb.add(p_pos, text="💰 Punto de Venta")
        
        f_scan = tk.LabelFrame(p_pos, text="🔍 Escanear Código de Barras", pady=5)
        f_scan.pack(fill="x", padx=10, pady=5)
        e_scan_venta = tk.Entry(f_scan, font=("Arial", 12))
        e_scan_venta.pack(fill="x", padx=10); e_scan_venta.bind("<Return>", scan_venta)
        
        paned = tk.PanedWindow(p_pos, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=10, pady=5)
        
        f_izq = tk.LabelFrame(paned, text="Productos Disponibles")
        paned.add(f_izq)
        tree_inv_venta = ttk.Treeview(f_izq, columns=("id", "nom", "st", "pr"), show="headings")
        tree_inv_venta.pack(fill="both", expand=True)
        tree_inv_venta.bind("<Double-1>", lambda e: anadir_manual_venta())
        for c, h in zip(["id", "nom", "st", "pr"], ["ID", "Nombre", "Stock", "Precio"]): tree_inv_venta.heading(c, text=h)
        tk.Button(f_izq, text="➕ Añadir al Carrito", command=anadir_manual_venta, bg="lightblue").pack(fill="x", padx=5, pady=5)
        
        f_der = tk.LabelFrame(paned, text="🛒 Carrito de Compra")
        paned.add(f_der)
        tree_cart = ttk.Treeview(f_der, columns=("n", "c", "p", "s"), show="headings")
        tree_cart.pack(fill="both", expand=True)
        for c, h in zip(["n", "c", "p", "s"], ["Producto", "Cant", "Precio", "Subtotal"]): tree_cart.heading(c, text=h)
        lbl_total = tk.Label(f_der, text="Total: $0.00", font=("Arial", 16, "bold"), fg="darkgreen")
        lbl_total.pack(pady=5)
        tk.Button(f_der, text="➖ Quitar del Carrito", command=quitar_carrito, bg="salmon").pack(fill="x", padx=5, pady=2)
        tk.Button(f_der, text="✅ FINALIZAR VENTA AL CONTADO", bg="lime", font=("Arial", 12, "bold"), command=finalizar_venta).pack(fill="x", padx=5, pady=5)

        root.after(500, cargar_sedes_gui)
        root.mainloop()
    except Exception as e:
        messagebox.showerror("Error Fatal", f"No se pudo iniciar la aplicación:\n{e}")

# --- LOGIN ---
def login_screen():
    try:
        login_win = tk.Tk()
        login_win.title("Iniciar Sesión - V1.0 Base")
        login_win.geometry("400x300")
        
        main_frame = tk.Frame(login_win, bg="white")
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        tk.Label(main_frame, text="JORGE CHAVEZ v1.0", font=("Arial", 18, "bold"), bg="white").pack(pady=10)
        
        tk.Label(main_frame, text="Usuario:", bg="white", font=("Arial", 10)).pack(anchor="w", padx=20)
        e_user = tk.Entry(main_frame, font=("Arial", 11), width=25)
        e_user.pack(pady=5, padx=20)
        
        tk.Label(main_frame, text="Contraseña:", bg="white", font=("Arial", 10)).pack(anchor="w", padx=20, pady=(10, 0))
        e_pass = tk.Entry(main_frame, show="●", font=("Arial", 11), width=25)
        e_pass.pack(pady=5, padx=20)
        
        def try_login():
            u, p = e_user.get().strip(), e_pass.get().strip()
            if not u or not p: return
            btn_login.config(text="Conectando...", state="disabled"); login_win.update()
            
            res = api_post("/login", {"username": u, "password": p})
            if res and res.get("mensaje") == "Login exitoso":
                login_win.destroy()
                iniciar_aplicacion_principal(res.get("rol", "vendedor"), u)
            else:
                btn_login.config(text="INICIAR SESIÓN", state="normal")
                messagebox.showerror("Error", "Usuario o contraseña incorrectos")
                
        btn_login = tk.Button(main_frame, text="INICIAR SESIÓN", command=try_login, bg="#4CAF50", fg="white", font=("Arial", 11, "bold"))
        btn_login.pack(pady=20, ipadx=20, ipady=5)
        login_win.mainloop()
    except Exception as e:
        messagebox.showerror("Error Fatal", f"No se pudo iniciar:\n{e}")

if __name__ == "__main__":
    cargar_configuracion()
    login_screen()
    