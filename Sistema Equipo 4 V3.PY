import sys
import os
import json
import requests
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# --- Función Brújula ---
def resolver_ruta(ruta_relativa):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, ruta_relativa)
    return os.path.join(os.path.abspath("."), ruta_relativa)

# --- Funciones de Validación de Entradas ---
def validar_solo_numeros_tel(P):
    if P == "": return True
    if P.isdigit() and len(P) <= 10: return True
    return False

def validar_texto_limpio(P):
    caracteres_prohibidos = "#()¿?'\"<>{}"
    for char in P:
        if char in caracteres_prohibidos: return False
    return True

def validar_entero_positivo(P):
    if P == "": return True
    if P.isdigit(): return True
    return False

def validar_decimal_positivo(P):
    if P == "": return True
    if "-" in P: return False 
    try:
        float(P)
        return True
    except ValueError:
        return False

API_URL = "https://TheIntercontinental.pythonanywhere.com"

# ==========================================
# 🌊 PALETA VAPORWAVE
# ==========================================
VP = {
    "bg_dark":      "#0D0D1A",
    "bg_mid":       "#1A0A2E",
    "bg_panel":     "#120820",
    "accent1":      "#FF2D78",
    "accent2":      "#00F5FF",
    "accent3":      "#BF5FFF",
    "accent4":      "#FFE66D",
    "text_main":    "#F0E6FF",
    "text_dim":     "#9B7FCC",
    "entry_bg":     "#1E0A3C",
    "entry_fg":     "#00F5FF",
    "btn_ok":       "#BF5FFF",
    "btn_ok_fg":    "#0D0D1A",
    "btn_danger":   "#FF2D78",
    "btn_warn":     "#FFE66D",
    "btn_warn_fg":  "#0D0D1A",
    "tree_bg":      "#0D0A1F",
    "tree_fg":      "#F0E6FF",
    "tree_sel":     "#BF5FFF",
    "separator":    "#FF2D78",
}

CONFIGURACION = {
    "resolucion": "1280x720",
    "alerta_stock": 5,
    "alerta_dias": 30,
    "ticket_header": "DISTRIBUIDOR JORGE CHAVEZ",
    "ticket_rfc": "XAXX010101000",
    "ticket_direccion": "Av. Principal, El Tejar, Veracruz",
    "ticket_footer": "¡Gracias por su compra en El Tejar!",
    "impuesto_iva": 16,
    "metodo_tarjeta": True
}

CARPETA_BASE = os.path.expanduser("~")
CARPETA_RAIZ = os.path.join(CARPETA_BASE, "JorgeChavez_POS")
CARPETA_TICKETS_VENTAS = os.path.join(CARPETA_RAIZ, "Tickets_Ventas")
CARPETA_REPORTES_CORTES = os.path.join(CARPETA_RAIZ, "Reportes_Cortes")
CONFIG_ARCHIVO = os.path.join(CARPETA_RAIZ, "config.json")

sede_actual_id = None
sede_actual_nombre = None
usuario_actual_nombre = "Desconocido"
carrito = []
ultima_venta = None  
ROL_ACTUAL = None
DEUDORES_CACHE = {}
CATALOGO_CACHE = []
USUARIOS_CACHE = []
SEDES_CACHE = []
background_image_tk = None
root = None
alerta_stock_var = None
alerta_dias_var = None
vistas = {}

btn_finalizar = None; btn_cancelar = None
e_scan_venta = None; tree_cart = None; lbl_total = None
entry_buscar_inventario = None; tree_inv = None; tree_inv_venta = None
entry_codigo = None; entry_id = None; entry_nombre = None; entry_cant = None; entry_precio = None
cb_sedes = None
entry_d_nombre = None; entry_d_dir = None; entry_d_tel = None; entry_d_credito = None; entry_d_deuda = None; combo_d_dia = None; tree_deu = None
entry_p_empresa = None; entry_p_contacto = None; entry_p_tel = None; combo_p_dia = None; tree_prov = None
cb_filtro = None; tree_rep = None; canvas_graf = None; fig = None

# --- Helpers de Configuración y API ---
def cargar_configuracion():
    global CONFIGURACION
    for carpeta in [CARPETA_RAIZ, CARPETA_TICKETS_VENTAS, CARPETA_REPORTES_CORTES]:
        os.makedirs(carpeta, exist_ok=True)
    try:
        with open(CONFIG_ARCHIVO, 'r') as f:
            c = json.load(f)
            CONFIGURACION.update(c)
    except FileNotFoundError: pass
    except Exception as e: print(f"Error al leer configuración: {e}")

def guardar_configuracion():
    try:
        if root: CONFIGURACION["resolucion"] = root.geometry()
        with open(CONFIG_ARCHIVO, 'w') as f:
            json.dump(CONFIGURACION, f, indent=4)
    except Exception as e: print(f"Error al guardar configuración: {e}")

def api_get(ruta):
    try:
        r = requests.get(f"{API_URL}{ruta}", timeout=30)
        if r.status_code == 200: return r.json()
        print(f"API Warning: GET {ruta} devolvió status {r.status_code}")
        return None
    except Exception as e: 
        print(f"API Error (GET {ruta}): {e}")
        return None

def api_post(ruta, datos, metodo="POST"):
    try:
        if metodo == "PUT": r = requests.put(f"{API_URL}{ruta}", json=datos, timeout=30)
        elif metodo == "DELETE": r = requests.delete(f"{API_URL}{ruta}", timeout=30)
        else: r = requests.post(f"{API_URL}{ruta}", json=datos, timeout=30)
        
        # 200 = OK, 201 = Creado, 204 = Sin contenido (Típico en DELETE)
        if r.status_code in [200, 201, 204]: 
            try:
                return r.json()
            except Exception:
                # Si fue exitoso pero no devolvió un JSON (pasa mucho al eliminar), 
                # regresamos un valor válido para que no devuelva None.
                return {"status": "success"}
                
        print(f"API Warning: {metodo} {ruta} devolvió status {r.status_code} - Info: {r.text}")
        return None
    except Exception as e: 
        print(f"API Error ({metodo} {ruta}): {e}")
        return None

# --- Navegación del Menú Lateral ---
def cambiar_vista(nombre_vista):
    for nombre, frame in vistas.items(): frame.pack_forget()
    if nombre_vista in vistas:
        vistas[nombre_vista].pack(fill="both", expand=True)
        if nombre_vista == 'Punto_Venta' and e_scan_venta: e_scan_venta.focus()

# --- Lógica de Negocio ---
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
                cargar_proveedores()
                cargar_deudores()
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
            cb_sedes.config(state="readonly")
            if vals and not sede_actual_id.get():
                cb_sedes.current(0)
                cambiar_sede(None)
        else:
            if root: root.after(2000, cargar_sedes_gui)
    except Exception:
        if root: root.after(2000, cargar_sedes_gui)

def buscar_producto(event=None):
    try:
        term = entry_buscar_inventario.get().strip()
        if not term:
            cargar_inventario()
            return
        if not sede_actual_id or not sede_actual_id.get(): return
        
        data = api_post("/inventario/buscar", {"sede_id": sede_actual_id.get(), "termino": term})
        tree_inv.delete(*tree_inv.get_children())
        if data:
            umbral = CONFIGURACION.get("alerta_stock", 5)
            for p in data:
                tags = ('bajo',) if p.get('cantidad', 0) <= umbral else ()
                tree_inv.insert("", "end", iid=p['id'], 
                              values=(p.get('codigo_barras', ''), p.get('id_producto', ''), 
                                      p.get('nombre', ''), p.get('cantidad', 0), f"${p.get('precio', 0):.2f}"), 
                              tags=tags)
    except Exception as e:
        messagebox.showerror("Error", f"Error en búsqueda: {e}")

def cargar_inventario():
    try:
        if not sede_actual_id or not sede_actual_id.get(): return
        data = api_get(f"/inventario/{sede_actual_id.get()}")
        tree_inv.delete(*tree_inv.get_children())
        tree_inv_venta.delete(*tree_inv_venta.get_children())
        if data:
            umbral = CONFIGURACION.get("alerta_stock", 5)
            for p in data:
                tags = ('bajo',) if p.get('cantidad', 0) <= umbral else ()
                tree_inv.insert("", "end", iid=p['id'], 
                                values=(p.get('codigo_barras', ''), p.get('id_producto', ''), 
                                        p.get('nombre', ''), p.get('cantidad', 0), f"${p.get('precio', 0):.2f}"), 
                                tags=tags)
                tree_inv_venta.insert("", "end", iid=p['id'], values=(p.get('id_producto', ''), p.get('nombre', ''), p.get('cantidad', 0), f"${p.get('precio', 0):.2f}"))
    except Exception: pass

def limpiar_form_inv():
    if entry_nombre.get() or entry_codigo.get():
        if not messagebox.askyesno("Confirmar", "¿Estás seguro de limpiar todo el formulario?"): return
    try:
        for e in [entry_codigo, entry_id, entry_nombre, entry_cant, entry_precio]: e.delete(0, tk.END)
        entry_codigo.focus()
    except Exception as e: print(f"Error al limpiar formulario: {e}")

def agregar_producto():
    try:
        if sede_actual_id is None:
            messagebox.showwarning("Aviso", "Selecciona una sede primero")
            return
        codigo = entry_codigo.get().strip()
        id_prod = entry_id.get().strip()
        nombre = entry_nombre.get().strip()
        cant = entry_cant.get().strip()
        precio = entry_precio.get().strip()

        if not nombre or not cant or not precio:
            messagebox.showwarning("Faltan datos", "Nombre, Cantidad y Precio son obligatorios")
            return

        datos = {"sede_id": sede_actual_id.get(), "codigo_barras": codigo, "id_producto": id_prod, "nombre": nombre, "cantidad": int(cant), "precio": float(precio)}
        res = api_post("/inventario/agregar", datos)
        if res:
            messagebox.showinfo("Éxito", f"Producto '{nombre}' agregado correctamente")
            limpiar_form_inv()
            cargar_inventario()
        else:
            messagebox.showerror("Error", "No se pudo agregar el producto. Verifica la conexión con el servidor.")
    except ValueError: messagebox.showerror("Error", "Cantidad debe ser número entero y Precio número decimal")
    except Exception as e: messagebox.showerror("Error", f"Error inesperado: {e}")

def editar_producto():
    try:
        sel = tree_inv.selection()
        if not sel:
            messagebox.showwarning("Advertencia", "Primero selecciona un producto de la tabla.")
            return
        vals = tree_inv.item(sel[0], "values")
        for e in [entry_codigo, entry_id, entry_nombre, entry_cant, entry_precio]: e.delete(0, tk.END)
        entry_codigo.insert(0, vals[0])
        entry_id.insert(0, vals[1])
        entry_nombre.insert(0, vals[2])
        entry_cant.insert(0, vals[3])
        entry_precio.insert(0, vals[4].replace("$", ""))
    except Exception as e: messagebox.showerror("Error", f"Error: {e}")

def actualizar_producto_inv():
    try:
        sel = tree_inv.selection()
        if not sel:
            messagebox.showwarning("Error", "Selecciona un producto de la lista para actualizar.")
            return
        codigo = entry_codigo.get().strip()
        id_prod = entry_id.get().strip()
        nombre = entry_nombre.get().strip()
        cantidad = entry_cant.get().strip()
        precio = entry_precio.get().strip()

        if not all([codigo, id_prod, nombre, cantidad, precio]):
            messagebox.showwarning("Faltan datos", "Llena todos los campos.")
            return
        
        try:
            cantidad = int(cantidad)
            precio = float(precio)
        except ValueError:
            messagebox.showerror("Error", "La Cantidad y el Precio deben ser números válidos.")
            return

        d = {"id": int(sel[0]), "codigo_barras": codigo, "id_producto": id_prod, "nombre": nombre, "cantidad": cantidad, "precio": precio}
        if api_post("/inventario/actualizar", d, metodo="PUT"):
            messagebox.showinfo("Éxito", "Producto actualizado correctamente.")
            for e in [entry_codigo, entry_id, entry_nombre, entry_cant, entry_precio]: e.delete(0, tk.END)
            cargar_inventario()
        else:
            messagebox.showerror("Error", "No se pudo actualizar el producto. Revisa tu conexión.")
    except Exception as e: messagebox.showerror("Error", f"Error: {e}")

def eliminar_producto():
    try:
        if ROL_ACTUAL != 'admin':
            messagebox.showerror("Acceso Denegado", "Solo los administradores pueden eliminar productos.")
            return
        sel = tree_inv.selection()
        if not sel:
            messagebox.showwarning("Advertencia", "Selecciona un producto para eliminar.")
            return
        if messagebox.askyesno("Confirmar", "¿Estás seguro de borrar este producto permanentemente?"):
            res = api_post(f"/inventario/eliminar/{sel[0]}", {}, metodo="DELETE")
            if res is not None:
                messagebox.showinfo("Éxito", "Producto eliminado exitosamente.")
                cargar_inventario()
                for e in [entry_codigo, entry_id, entry_nombre, entry_cant, entry_precio]: e.delete(0, tk.END)
            else:
                messagebox.showerror("Error", "No se pudo eliminar el producto.")
    except Exception as e: messagebox.showerror("Error", f"Error: {e}")

def anadir_stock():
    try:
        sel = tree_inv.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecciona un producto para añadir stock.")
            return
        pid = int(sel[0])
        vals = tree_inv.item(sel[0], "values")
        prod_nombre = vals[2]
        
        cant = simpledialog.askinteger("Añadir Stock", f"¿Cuántas unidades sumar a '{prod_nombre}'?", minvalue=1)
        if not cant: return
        
        res = api_post("/inventario/anadir_stock", {"id": pid, "cantidad": cant})
        if res:
            messagebox.showinfo("Éxito", f"Se añadieron {cant} unidades a {prod_nombre}.")
            cargar_inventario()
        else:
            messagebox.showerror("Error", "No se pudo añadir stock. Verifica la conexión o el endpoint.")
    except Exception as e: messagebox.showerror("Error", f"Error: {e}")

# --- FUNCIONES DE DEUDORES ---
def cargar_deudores():
    global DEUDORES_CACHE
    try:
        if not sede_actual_id or not sede_actual_id.get(): return
        tree_deu.delete(*tree_deu.get_children())
        data = api_get(f"/deudores/{sede_actual_id.get()}")
        DEUDORES_CACHE = {d['id']: d for d in data} if data else {}
        if data:
            for d in data:
                cred_auth = float(d.get('credito_autorizado') or 0.0)
                deuda_act = float(d.get('deuda') or 0.0)
                tree_deu.insert("", "end", iid=d['id'], 
                                values=(d.get('nombre', ''), d.get('telefono', ''), f"${cred_auth:.2f}", f"${deuda_act:.2f}"))
    except Exception as e: print(f"Error al cargar deudores: {e}")

def guardar_deudor():
    try:
        if not sede_actual_id or not sede_actual_id.get():
            messagebox.showwarning("Aviso", "Selecciona una sede primero")
            return
        nombre = entry_d_nombre.get().strip()
        if not nombre:
            messagebox.showwarning("Aviso", "Ingresa el nombre del cliente")
            return
        datos = {"sede_id": sede_actual_id.get(), "nombre": nombre, "deuda": float(entry_d_deuda.get() or 0), "direccion": entry_d_dir.get().strip(), "telefono": entry_d_tel.get().strip(), "credito_autorizado": float(entry_d_credito.get() or 0), "dia_visita": combo_d_dia.get()}
        if api_post("/deudores/agregar", datos):
            messagebox.showinfo("Éxito", "Cliente agregado correctamente")
            entry_d_nombre.delete(0, tk.END)
            entry_d_deuda.delete(0, tk.END)
            entry_d_dir.delete(0, tk.END)
            entry_d_tel.delete(0, tk.END)
            entry_d_credito.delete(0, tk.END)
            combo_d_dia.set("")
            cargar_deudores()
        else: messagebox.showerror("Error", "No se pudo agregar el cliente")
    except Exception as e: messagebox.showerror("Error", f"Error: {e}")

def abonar():
    try:
        sel = tree_deu.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecciona un cliente")
            return
        
        # Obtener la deuda actual del deudor seleccionado
        deudor_id = int(sel[0])
        vals = tree_deu.item(sel[0], "values")
        deuda_actual = float(vals[3].replace("$", ""))  # Columna 4 es la deuda
        
        abono = simpledialog.askfloat("Abono", f"Deuda actual: ${deuda_actual:.2f}\n\n¿Cuánto abonar?", minvalue=0.01)
        if not abono: 
            return
        
        # Validar que no abone más de lo que debe
        if abono > deuda_actual:
            messagebox.showwarning("Abono Inválido", f"No puedes abonar ${abono:.2f}\nLa deuda es de ${deuda_actual:.2f}")
            return
        
        if api_post("/deudores/abonar", {"id": deudor_id, "abono": abono}):
            messagebox.showinfo("Éxito", f"Abono de ${abono:.2f} registrado")
            cargar_deudores()
        else: 
            messagebox.showerror("Error", "No se pudo registrar el abono")
    except Exception as e: 
        messagebox.showerror("Error", f"Error: {e}")

def eliminar_deudor():
    try:
        if ROL_ACTUAL != 'admin':
            messagebox.showerror("Acceso Denegado", "Solo administradores pueden eliminar clientes.")
            return
        sel = tree_deu.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecciona un cliente para eliminar.")
            return
        if messagebox.askyesno("Confirmar", "¿Seguro que deseas eliminar este cliente?"):
            res = api_post(f"/deudores/eliminar/{sel[0]}", {}, metodo="DELETE")
            if res:
                messagebox.showinfo("Éxito", "Cliente eliminado.")
                cargar_deudores()
            else:
                messagebox.showerror("Error", "No se pudo eliminar.")
    except Exception as e: 
        messagebox.showerror("Error", f"Error: {e}")

# --- FUNCIONES DE PROVEEDORES ---
def cargar_proveedores():
    try:
        if not sede_actual_id or not sede_actual_id.get(): return
        data = api_get(f"/proveedores/{sede_actual_id.get()}")
        tree_prov.delete(*tree_prov.get_children())
        if data:
            for p in data:
                tree_prov.insert("", "end", iid=p['id'], values=(p.get('empresa', ''), p.get('contacto', ''), p.get('telefono', ''), p.get('dia_visita', '')))
    except Exception as e: print(f"Error al cargar proveedores: {e}")

def guardar_proveedor():
    if not sede_actual_id or not sede_actual_id.get():
        messagebox.showwarning("Aviso", "Selecciona una sede primero")
        return
    empresa = entry_p_empresa.get().strip()
    if not empresa:
        messagebox.showwarning("Faltan datos", "El nombre de la empresa es obligatorio")
        return
    datos = {"sede_id": sede_actual_id.get(), "empresa": empresa, "contacto": entry_p_contacto.get().strip(), "telefono": entry_p_tel.get().strip(), "dia_visita": combo_p_dia.get()}
    if api_post("/proveedores/agregar", datos):
        messagebox.showinfo("Éxito", "Proveedor registrado correctamente")
        entry_p_empresa.delete(0, tk.END)
        entry_p_contacto.delete(0, tk.END)
        entry_p_tel.delete(0, tk.END)
        combo_p_dia.set("")
        cargar_proveedores()
    else: messagebox.showerror("Error", "No se pudo guardar el proveedor")


def eliminar_proveedor():
    try:
        if ROL_ACTUAL != 'admin':
            messagebox.showerror("Acceso Denegado", "Solo administradores pueden eliminar proveedores.")
            return
        sel = tree_prov.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecciona un proveedor para eliminar.")
            return
        if messagebox.askyesno("Confirmar", "¿Seguro que deseas eliminar este proveedor?"):
            res = api_post(f"/proveedores/eliminar/{sel[0]}", {}, metodo="DELETE")
            if res:
                messagebox.showinfo("Éxito", "Proveedor eliminado.")
                cargar_proveedores()
            else:
                messagebox.showerror("Error", "No se pudo eliminar.")
    except Exception as e: 
        messagebox.showerror("Error", f"Error: {e}")

# --- FUNCIONES DE REPORTES ---
def cargar_reporte(e=None):
    try:
        if not sede_actual_id or not sede_actual_id.get(): return
        filtro = cb_filtro.get()
        data = api_post("/ventas", {"sede_id": sede_actual_id.get(), "filtro": filtro})
        
        tree_rep.delete(*tree_rep.get_children())
        fechas = []
        totales = []
        
        if data:
            for v in data:
                tree_rep.insert("", "end", values=(v.get('id', ''), v.get('fecha', ''), v.get('nombre_deudor', 'Mostrador'), f"${v.get('total_venta', 0):.2f}", v.get('tipo_venta', '')))
                fechas.append(v.get('fecha', '').split(" ")[1]) 
                totales.append(v.get('total_venta', 0))
            
            if fechas and totales:
                fig.clear()
                ax = fig.add_subplot(111)
                ax.plot(fechas, totales, marker='o')
                ax.set_xlabel('Hora')
                ax.set_ylabel('Total Venta')
                ax.set_title('Evolución de Ventas')
                plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, fontsize=8)
                fig.tight_layout()
                canvas_graf.draw()
    except Exception as e: print(f"Error al cargar reporte: {e}")

def corte_caja():
    messagebox.showinfo("Corte de Caja", "Función de corte de caja en construcción...\n(Aquí podrás generar el PDF del cierre del día)")

# --- FUNCIONES DE PUNTO DE VENTA Y ATAJOS ---
def scan_venta(event=None):
    global carrito
    try:
        code = e_scan_venta.get().strip()
        if not code: return
        if not sede_actual_id.get(): return
        res = api_post("/inventario/buscar_codigo", {"sede_id": sede_actual_id.get(), "codigo_barras": code})
        if res and "id" in res:
            if res.get('cantidad', 0) > 0:
                cant = simpledialog.askinteger("Cantidad", f"¿Cuántas unidades de '{res.get('nombre', '')}'?", minvalue=1, maxvalue=res.get('cantidad', 0))
                if not cant:
                    e_scan_venta.delete(0, tk.END); e_scan_venta.focus()
                    return
                exist = next((x for x in carrito if x['id'] == res['id']), None)
                if exist: exist['cantidad'] += cant
                else: carrito.append({"id": res['id'], "id_producto": res.get('id_producto', ''), "nombre": res.get('nombre', ''), "cantidad": cant, "precio": res.get('precio', 0)})
                actualizar_carrito()
            else: messagebox.showwarning("Sin Stock", "No hay unidades disponibles")
        e_scan_venta.delete(0, tk.END); e_scan_venta.focus()
    except Exception: e_scan_venta.delete(0, tk.END); e_scan_venta.focus()

def anadir_manual_venta():
    global carrito
    try:
        sel = tree_inv_venta.selection()
        if not sel: return
        pid = int(sel[0])
        vals = tree_inv_venta.item(sel[0], "values")
        cant = simpledialog.askinteger("Cantidad", "Cantidad:", minvalue=1, maxvalue=int(vals[2]))
        if not cant: 
            e_scan_venta.focus()
            return
        exist = next((x for x in carrito if x['id'] == pid), None)
        if exist: exist['cantidad'] += cant
        else: carrito.append({"id": pid, "id_producto": vals[0], "nombre": vals[1], "cantidad": cant, "precio": float(vals[3].replace("$", ""))})
        actualizar_carrito()
        e_scan_venta.focus()
    except Exception: e_scan_venta.focus()

def quitar_carrito(event=None):
    global carrito
    sel = tree_cart.selection()
    if not sel: return
    nombre_producto = tree_cart.item(sel[0], "values")[0]
    carrito = [c for c in carrito if c['nombre'] != nombre_producto]
    actualizar_carrito()
    e_scan_venta.focus()

def modificar_cantidad_atajo(event=None):
    global carrito
    sel = tree_cart.selection()
    if not sel:
        messagebox.showwarning("Aviso", "Selecciona un producto del carrito primero.")
        return
    nombre_producto = tree_cart.item(sel[0], "values")[0]
    
    for i, prod in enumerate(carrito):
        if prod['nombre'] == nombre_producto:
            nueva_cant = simpledialog.askinteger("Modificar Cantidad", f"Nueva cantidad para {nombre_producto}:", minvalue=1)
            if nueva_cant:
                carrito[i]['cantidad'] = nueva_cant
                actualizar_carrito()
            break
    e_scan_venta.focus()

def busqueda_manual_atajo(event=None):
    if not sede_actual_id.get(): return
    win_busqueda = tk.Toplevel(root)
    win_busqueda.title("Búsqueda Rápida de Productos [F3]")
    win_busqueda.geometry("600x400")
    win_busqueda.transient(root) 
    win_busqueda.grab_set() 
    tk.Label(win_busqueda, text="Escribe para buscar (Nombre o ID):").pack(pady=5)
    e_busqueda = tk.Entry(win_busqueda, font=("Arial", 12))
    e_busqueda.pack(fill="x", padx=10, pady=5)
    e_busqueda.focus()

    tree_res = ttk.Treeview(win_busqueda, columns=("id", "nom", "st", "pr"), show="headings")
    tree_res.pack(fill="both", expand=True, padx=10, pady=5)
    for c, h in zip(["id", "nom", "st", "pr"], ["ID", "Nombre", "Stock", "Precio"]):
        tree_res.heading(c, text=h)

    def buscar_rapido(event=None):
        term = e_busqueda.get().strip()
        if not term: return
        data = api_post("/inventario/buscar", {"sede_id": sede_actual_id.get(), "termino": term})
        tree_res.delete(*tree_res.get_children())
        if data:
            for p in data: tree_res.insert("", "end", iid=p['id'], values=(p.get('id_producto', ''), p.get('nombre', ''), p.get('cantidad', 0), f"${p.get('precio', 0):.2f}"))
                
    def agregar_desde_busqueda(event=None):
        global carrito
        sel = tree_res.selection()
        if not sel: return
        pid = int(sel[0])
        vals = tree_res.item(sel[0], "values")
        cant = simpledialog.askinteger("Cantidad", f"Cantidad de {vals[1]}:", minvalue=1, maxvalue=int(vals[2]))
        if cant:
            exist = next((x for x in carrito if x['id'] == pid), None)
            if exist: exist['cantidad'] += cant
            else: carrito.append({"id": pid, "id_producto": vals[0], "nombre": vals[1], "cantidad": cant, "precio": float(vals[3].replace("$", ""))})
            actualizar_carrito()
            win_busqueda.destroy()

    e_busqueda.bind("<Return>", buscar_rapido)
    tree_res.bind("<Double-1>", agregar_desde_busqueda)
    tree_res.bind("<Return>", agregar_desde_busqueda)
    win_busqueda.bind("<Escape>", lambda e: win_busqueda.destroy())
    win_busqueda.protocol("WM_DELETE_WINDOW", lambda: [win_busqueda.destroy(), e_scan_venta.focus()])

def mostrar_ayuda_atajos(event=None):
    ayuda = """
    ATAJOS DE TECLADO (Punto de Venta):
    [F1] - Mostrar esta ayuda
    [F2] - Enfocar el lector de Código de Barras
    [F3] - Búsqueda Manual de Productos
    [F4] - Modificar Cantidad del producto seleccionado
    [F5] - Cancelar Venta / Vaciar Carrito
    [F8] - Reimprimir último Ticket emitido
    [F12]- Finalizar Venta / Ir a Cobro
    
    [Supr] - Quitar el producto seleccionado del carrito
    [Esc] - Cerrar ventanas emergentes
    """
    messagebox.showinfo("Ayuda de Atajos Rápidos", ayuda.strip())
    if e_scan_venta: e_scan_venta.focus()

def actualizar_carrito():
    global btn_finalizar, btn_cancelar
    tree_cart.delete(*tree_cart.get_children())
    total = 0
    for i in carrito:
        sub = i['cantidad'] * i['precio']
        total += sub
        tree_cart.insert("", "end", values=(i['nombre'], i['cantidad'], f"${i['precio']:.2f}", f"${sub:.2f}"))
    lbl_total.config(text=f"Total: ${total:.2f}")

    if btn_finalizar and btn_cancelar:
        if carrito:
            btn_finalizar.config(state="normal", bg="lime")
            btn_cancelar.config(state="normal", bg="salmon")
        else:
            btn_finalizar.config(state="disabled", bg="gray")
            btn_cancelar.config(state="disabled", bg="gray")

def cancelar_venta_atajo(event=None):
    global carrito
    if carrito:
        if messagebox.askyesno("Cancelar Venta", "¿Estás seguro de vaciar el carrito?"):
            carrito = []
            actualizar_carrito()
            e_scan_venta.focus()

def finalizar_venta(event=None):
    global carrito
    if not carrito: return
    tipo = messagebox.askyesnocancel("Tipo de Pago", "¿Venta a Crédito?\n\nSí = Crédito\nNo = Contado")
    if tipo is None: 
        e_scan_venta.focus()
        return
    
    if tipo:
        win = tk.Toplevel(root)
        win.title("Cliente")
        win.geometry("300x400")
        lb = tk.Listbox(win)
        lb.pack(fill="both", expand=True)
        data = api_get(f"/deudores/{sede_actual_id.get()}")
        if data:
            for d in data: lb.insert(tk.END, d['nombre'])
        
        def procesar_credito():
            sel = lb.curselection()
            if sel:
                procesar("credito", lb.get(sel[0]))
                win.destroy()
        tk.Button(win, text="Confirmar", command=procesar_credito).pack()
    else:
        procesar("contado", None)

def procesar(tipo, deudor):
    global carrito, ultima_venta
    datos = {"sede_id": sede_actual_id.get(), "carrito": carrito, "tipo_venta": tipo, "nombre_deudor": deudor}
    if api_post("/ventas/finalizar", datos):
        ultima_venta = {"tipo": tipo, "deudor": deudor, "carrito": list(carrito)}
        imprimir_ticket_venta(tipo, deudor, carrito)
        messagebox.showinfo("Venta Exitosa", "Registrada")
        carrito = []
        actualizar_carrito()
        cargar_inventario()
        e_scan_venta.focus()

def reimprimir_ticket_atajo(event=None):
    global ultima_venta
    if ultima_venta: imprimir_ticket_venta(ultima_venta['tipo'], ultima_venta['deudor'], ultima_venta['carrito'], es_reimpresion=True)
    else: messagebox.showinfo("Reimpresión", "No hay ventas previas registradas en esta sesión.")
    if e_scan_venta: e_scan_venta.focus()

def imprimir_ticket_venta(tipo, deudor, items_venta, es_reimpresion=False):
    try:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        sufijo = "_COPIA" if es_reimpresion else ""
        path = os.path.join(CARPETA_TICKETS_VENTAS, f"ticket_{timestamp}{sufijo}.pdf")
        
        c = canvas.Canvas(path, pagesize=(165, 800))
        centro_x = 165 / 2
        y = 780
        
        c.setFont("Helvetica-Bold", 11)
        c.drawCentredString(centro_x, y, CONFIGURACION.get("ticket_header", "MI NEGOCIO"))
        y -= 15
        
        c.setFont("Helvetica", 8)
        c.drawCentredString(centro_x, y, f"RFC: {CONFIGURACION.get('ticket_rfc', 'XAXX010101000')}")
        y -= 12
        c.drawCentredString(centro_x, y, CONFIGURACION.get("ticket_direccion", ""))
        y -= 20
        
        if es_reimpresion:
            c.setFont("Helvetica-Bold", 10)
            c.drawCentredString(centro_x, y, "*** REIMPRESIÓN ***")
            y -= 15
            c.setFont("Helvetica", 8)
            
        c.line(10, y, 155, y)
        y -= 15
        
        c.drawString(10, y, f"Fecha: {datetime.now().strftime('%d/%m/%Y %H:%M')}")
        y -= 12
        c.drawString(10, y, f"Cliente: {deudor or 'Mostrador'}")
        y -= 15
        
        c.line(10, y, 155, y)
        y -= 15
        
        total = 0
        for i in items_venta:
            sub = i['cantidad'] * i['precio']
            total += sub
            prod_nom = i['nombre'][:18] + ".." if len(i['nombre']) > 18 else i['nombre']
            c.drawString(10, y, f"{i['cantidad']} x {prod_nom}")
            c.drawRightString(155, y, f"${sub:.2f}")
            y -= 12
            if y < 50:
                c.showPage()
                y = 780
        
        y -= 5
        c.line(10, y, 155, y)
        y -= 15
        
        c.setFont("Helvetica-Bold", 10)
        c.drawRightString(155, y, f"SUBTOTAL: ${total:.2f}")
        y -= 12
        iva = total * (CONFIGURACION.get("impuesto_iva", 0) / 100)
        c.drawRightString(155, y, f"IVA: ${iva:.2f}")
        y -= 15
        c.drawRightString(155, y, f"TOTAL: ${(total + iva):.2f}")
        
        y -= 30
        c.setFont("Helvetica-Oblique", 8)
        c.drawCentredString(centro_x, y, CONFIGURACION.get("ticket_footer", "¡Gracias!"))
        
        c.save()
        os.startfile(path) if sys.platform == 'win32' else os.system(f'xdg-open "{path}"')
    except Exception as e:
        messagebox.showerror("Error", f"No se pudo crear el ticket: {e}")

# --- GESTION USUARIOS Y SEDES (Completa y Vaporwave) ---
def abrir_gestion_usuarios():
    try:
        win = tk.Toplevel(root)
        win.title("Gestión de Usuarios y Sedes")
        win.geometry("600x500")
        win.configure(bg=VP["bg_dark"])
        
        nb_gest = ttk.Notebook(win)
        nb_gest.pack(fill="both", expand=True, padx=10, pady=10)
        
        # ========== PESTAÑA USUARIOS ==========
        f_users = tk.Frame(nb_gest, bg=VP["bg_dark"])
        nb_gest.add(f_users, text="Usuarios")
        
        tk.Label(f_users, text="Usuarios Existentes:", bg=VP["bg_dark"], fg=VP["accent2"], font=("Courier", 10, "bold")).pack(pady=5)
        lb_u = tk.Listbox(f_users, width=50, height=10, bg=VP["entry_bg"], fg=VP["entry_fg"], font=("Courier", 10))
        lb_u.pack(pady=5, padx=10, fill="both", expand=True)
        
        def cargar_users():
            try:
                lb_u.delete(0, tk.END)
                global USUARIOS_CACHE
                data = api_get("/usuarios")
                USUARIOS_CACHE = data if data else []
                for u in USUARIOS_CACHE:
                    lb_u.insert(tk.END, f"{u.get('username', '')} ({u.get('rol', '')})")
            except Exception as e: print(e)

        def eliminar_user():
            try:
                sel = lb_u.curselection()
                if not sel:
                    messagebox.showwarning("Advertencia", "Selecciona un usuario")
                    return
                uid = USUARIOS_CACHE[sel[0]]['id']
                username = USUARIOS_CACHE[sel[0]]['username']
                if messagebox.askyesno("Confirmar", f"¿Eliminar usuario '{username}'?"):
                    # REST API Standard: /usuarios/{id}
                    requests.delete(f"{API_URL}/usuarios/eliminar/{uid}", timeout=10)
                    messagebox.showinfo("Éxito", "Usuario eliminado")
                    cargar_users()
            except Exception as e: messagebox.showerror("Error", f"Error: {e}")

        cargar_users()
        tk.Button(f_users, text="🗑️ ELIMINAR SELECCIONADO", bg=VP["btn_danger"], fg="white", font=("Courier", 9, "bold"), relief="flat", command=eliminar_user).pack(pady=5, ipady=4)
        
        f_add = tk.LabelFrame(f_users, text="Agregar Nuevo Usuario", bg=VP["bg_mid"], fg=VP["accent3"], font=("Courier", 9, "bold"), padx=10, pady=10)
        f_add.pack(fill="x", pady=10, padx=10)
        
        tk.Label(f_add, text="Usuario:", bg=VP["bg_mid"], fg=VP["text_dim"]).grid(row=0, column=0, padx=5, pady=5)
        e_u = tk.Entry(f_add, width=15, bg=VP["entry_bg"], fg=VP["entry_fg"])
        e_u.grid(row=0, column=1, padx=5, pady=5)
        
        tk.Label(f_add, text="Contraseña:", bg=VP["bg_mid"], fg=VP["text_dim"]).grid(row=0, column=2, padx=5, pady=5)
        e_p = tk.Entry(f_add, width=15, show="*", bg=VP["entry_bg"], fg=VP["entry_fg"])
        e_p.grid(row=0, column=3, padx=5, pady=5)
        
        cb_rol = ttk.Combobox(f_add, values=["vendedor", "admin"], width=10, state="readonly")
        cb_rol.set("vendedor")
        cb_rol.grid(row=0, column=4, padx=5, pady=5)
        
        def agregar_u():
            try:
                username = e_u.get().strip()
                password = e_p.get().strip()
                rol = cb_rol.get()
                if not username or not password:
                    messagebox.showwarning("Advertencia", "Completa todos los campos")
                    return
                if api_post("/usuarios/agregar", {"username": username, "password": password, "rol": rol}):
                    messagebox.showinfo("Éxito", "Usuario creado correctamente")
                    e_u.delete(0, tk.END)
                    e_p.delete(0, tk.END)
                    cargar_users()
                else: messagebox.showerror("Error", "No se pudo crear el usuario")
            except Exception as e: messagebox.showerror("Error", f"Error: {e}")
        
        tk.Button(f_add, text="➕ CREAR USUARIO", command=agregar_u, bg=VP["accent3"], fg=VP["bg_dark"], font=("Courier", 8, "bold"), relief="flat").grid(row=1, column=0, columnspan=5, pady=10, ipady=4)

        # ========== PESTAÑA SEDES ==========
        f_sedes = tk.Frame(nb_gest, bg=VP["bg_dark"])
        nb_gest.add(f_sedes, text="Sedes")
        
        tk.Label(f_sedes, text="Sedes Existentes:", bg=VP["bg_dark"], fg=VP["accent2"], font=("Courier", 10, "bold")).pack(pady=5)
        lb_s = tk.Listbox(f_sedes, width=50, height=10, bg=VP["entry_bg"], fg=VP["entry_fg"], font=("Courier", 10))
        lb_s.pack(pady=5, padx=10, fill="both", expand=True)

        def cargar_sedes_list():
            try:
                lb_s.delete(0, tk.END)
                global SEDES_CACHE
                data = api_get("/sedes")
                SEDES_CACHE = data if data else []
                for s in SEDES_CACHE: lb_s.insert(tk.END, f"{s.get('nombre', '')} (ID: {s.get('id', '')})")
            except Exception as e: print(e)

        def eliminar_sede():
            try:
                sel = lb_s.curselection()
                if not sel:
                    messagebox.showwarning("Advertencia", "Selecciona una sede")
                    return
                sid = SEDES_CACHE[sel[0]]['id']
                nombre_sede = SEDES_CACHE[sel[0]]['nombre']
                if messagebox.askyesno("⚠️ PELIGRO ⚠️", f"Si borras la sede '{nombre_sede}', SE BORRARÁ TODO SU INVENTARIO.\n\n¿Estás COMPLETAMENTE seguro?"):
                    # REST API Standard: /sedes/{id}
                    requests.delete(f"{API_URL}/sedes/eliminar/{sid}", timeout=10)
                    messagebox.showinfo("Éxito", "Sede eliminada")
                    cargar_sedes_list()
                    cargar_sedes_gui()
            except Exception as e: messagebox.showerror("Error", f"Error: {e}")

        cargar_sedes_list()
        tk.Button(f_sedes, text="⚠️ ELIMINAR SEDE (PELIGRO)", bg="red", fg="white", font=("Courier", 9, "bold"), relief="flat", command=eliminar_sede).pack(pady=5, ipady=4)
        
        f_adds = tk.LabelFrame(f_sedes, text="Agregar Nueva Sede", bg=VP["bg_mid"], fg=VP["accent3"], font=("Courier", 9, "bold"), padx=10, pady=10)
        f_adds.pack(fill="x", pady=10, padx=10)
        
        tk.Label(f_adds, text="Nombre de la sede:", bg=VP["bg_mid"], fg=VP["text_dim"]).pack(side="left", padx=5)
        e_s = tk.Entry(f_adds, width=30, bg=VP["entry_bg"], fg=VP["entry_fg"])
        e_s.pack(side="left", padx=5)
        
        def crear_sede():
            try:
                nombre = e_s.get().strip()
                if not nombre:
                    messagebox.showwarning("Advertencia", "Ingresa el nombre de la sede")
                    return
                if api_post("/sedes/agregar", {"nombre": nombre}):
                    messagebox.showinfo("Éxito", "Sede creada correctamente")
                    e_s.delete(0, tk.END)
                    cargar_sedes_list()
                    cargar_sedes_gui()
                else: messagebox.showerror("Error", "No se pudo crear la sede")
            except Exception as e: messagebox.showerror("Error", f"Error: {e}")
        
        tk.Button(f_adds, text="➕ CREAR SEDE", command=crear_sede, bg=VP["accent2"], fg=VP["bg_dark"], font=("Courier", 8, "bold"), relief="flat").pack(side="left", padx=5, ipady=4)
    
    except Exception as e: print(f"Error al abrir gestión: {e}")

def realizar_respaldo(): pass

def guardar_ajustes_ui(entries):
    CONFIGURACION["ticket_header"] = entries['header'].get()
    CONFIGURACION["ticket_rfc"] = entries['rfc'].get()
    CONFIGURACION["ticket_direccion"] = entries['dir'].get()
    CONFIGURACION["ticket_footer"] = entries['footer'].get()
    try: CONFIGURACION["impuesto_iva"] = float(entries['iva'].get())
    except: CONFIGURACION["impuesto_iva"] = 0
    guardar_configuracion()
    messagebox.showinfo("Éxito", "Ajustes guardados correctamente.")

# --- INTERFAZ GRÁFICA PRINCIPAL ---
def iniciar_aplicacion_principal(rol_usuario, nombre_usuario_login):
    global root, ROL_ACTUAL, usuario_actual_nombre
    global e_scan_venta, tree_cart, lbl_total, btn_finalizar, btn_cancelar
    global entry_buscar_inventario, tree_inv, tree_inv_venta, cb_sedes
    global entry_codigo, entry_id, entry_nombre, entry_cant, entry_precio
    global entry_p_empresa, entry_p_contacto, entry_p_tel, combo_p_dia, tree_prov
    global entry_d_nombre, entry_d_dir, entry_d_tel, entry_d_credito, entry_d_deuda, combo_d_dia, tree_deu
    global cb_filtro, tree_rep, canvas_graf, fig, vistas
    global sede_actual_id, sede_actual_nombre

    ROL_ACTUAL = rol_usuario
    usuario_actual_nombre = nombre_usuario_login
    
    root = tk.Tk()
    root.geometry(CONFIGURACION.get("resolucion", "1280x720"))
    root.title(f"✦ JORGE CHAVEZ POS ✦ {usuario_actual_nombre} [{ROL_ACTUAL.upper()}]")
    root.configure(bg=VP["bg_dark"])

    # Registrar comandos de validación
    vcmd_tel = (root.register(validar_solo_numeros_tel), '%P')
    vcmd_texto = (root.register(validar_texto_limpio), '%P')
    vcmd_entero_pos = (root.register(validar_entero_positivo), '%P')
    vcmd_decimal_pos = (root.register(validar_decimal_positivo), '%P')

    # TTK Style vaporwave
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Treeview", background=VP["tree_bg"], foreground=VP["tree_fg"], fieldbackground=VP["tree_bg"], rowheight=24, font=("Courier", 9))
    style.configure("Treeview.Heading", background=VP["bg_mid"], foreground=VP["accent2"], font=("Courier", 9, "bold"), relief="flat")
    style.map("Treeview", background=[("selected", VP["tree_sel"])], foreground=[("selected", VP["bg_dark"])])
    style.configure("TCombobox", fieldbackground=VP["entry_bg"], background=VP["bg_mid"], foreground=VP["entry_fg"], selectbackground=VP["accent3"], arrowcolor=VP["accent2"])
    style.map("TCombobox", fieldbackground=[("readonly", VP["entry_bg"])], foreground=[("readonly", VP["entry_fg"])])
    style.configure("TNotebook", background=VP["bg_dark"], tabmargins=[2, 4, 0, 0])
    style.configure("TNotebook.Tab", background=VP["bg_mid"], foreground=VP["accent3"], font=("Courier", 9, "bold"), padding=[10, 4])
    style.map("TNotebook.Tab", background=[("selected", VP["accent3"])], foreground=[("selected", VP["bg_dark"])])
    style.configure("TPanedwindow", background=VP["bg_dark"])
    style.configure("Sash", sashrelief="flat", sashthickness=4)

    # Bindeos de teclado
    root.bind('<F1>', mostrar_ayuda_atajos)
    root.bind('<F2>', lambda event: e_scan_venta.focus() if e_scan_venta else None)
    root.bind('<F3>', busqueda_manual_atajo)
    root.bind('<F4>', modificar_cantidad_atajo)
    root.bind('<F5>', cancelar_venta_atajo)
    root.bind('<F8>', reimprimir_ticket_atajo)
    root.bind('<F12>', lambda event: finalizar_venta() if carrito else messagebox.showwarning("Aviso", "El carrito está vacío"))
    root.bind('<Control-Key-1>', lambda event: cambiar_vista('Punto_Venta'))
    root.bind('<Control-Key-2>', lambda event: cambiar_vista('Inventario'))
    root.bind('<Control-Key-3>', lambda event: cambiar_vista('Deudores'))

    if ROL_ACTUAL == 'admin':
        root.bind('<Control-Key-5>', lambda event: cambiar_vista('Reportes'))
        root.bind('<Control-Key-6>', lambda event: cambiar_vista('Facturacion'))
        root.bind('<Control-Key-7>', lambda event: cambiar_vista('Proveedores'))
        root.bind('<Control-Key-8>', lambda event: cambiar_vista('Configuracion'))

    contenedor_principal = tk.Frame(root, bg=VP["bg_dark"])
    contenedor_principal.pack(fill="both", expand=True)

    sidebar = tk.Frame(contenedor_principal, bg=VP["bg_panel"], width=230)
    sidebar.pack(side="left", fill="y")
    sidebar.pack_propagate(False)

    # Franja decorativa top sidebar
    tk.Frame(sidebar, bg=VP["accent1"], height=3).pack(fill="x")
    tk.Label(sidebar, text="ＰＯＳ ＳＹＳＴＥＭ", bg=VP["bg_panel"], fg=VP["accent1"], font=("Courier", 11, "bold")).pack(pady=(14, 0))
    tk.Label(sidebar, text="JORGE CHAVEZ", bg=VP["bg_panel"], fg=VP["accent2"], font=("Courier", 13, "bold")).pack()
    tk.Frame(sidebar, bg=VP["accent3"], height=1).pack(fill="x", padx=14, pady=6)
    tk.Label(sidebar, text=f"◈ {usuario_actual_nombre}", bg=VP["bg_panel"], fg=VP["text_main"], font=("Courier", 9)).pack()
    tk.Label(sidebar, text=f"ROL: {ROL_ACTUAL.upper()}", bg=VP["bg_panel"], fg=VP["accent4"], font=("Courier", 8, "bold")).pack(pady=(0, 14))

    def make_sidebar_btn(parent, text, cmd, color=None):
        c = color or VP["bg_mid"]
        b = tk.Button(parent, text=text, bg=c, fg=VP["text_main"], bd=0, font=("Courier", 9, "bold"), cursor="hand2",
                      activebackground=VP["accent3"], activeforeground=VP["bg_dark"], command=cmd, anchor="w", padx=10)
        b.pack(fill="x", pady=2, padx=10, ipady=7)
        return b

    for texto, vista in [("💰 Punto de Venta [1]", "Punto_Venta"), ("📦 Inventario [2]", "Inventario"), ("💳 Clientes/Crédito [3]","Deudores")]:
        make_sidebar_btn(sidebar, texto, lambda v=vista: cambiar_vista(v))

    btn_pedidos_sidebar = make_sidebar_btn(sidebar, "📬 Pedidos Web [4]", lambda: None)  

    if ROL_ACTUAL == 'admin':
        tk.Frame(sidebar, bg=VP["accent1"], height=1).pack(fill="x", padx=14, pady=8)
        for texto, vista in [("📊 Reportes [5]", "Reportes"), ("🧾 Facturas [6]", "Facturacion"), ("🚚 Proveedores [7]", "Proveedores")]:
            make_sidebar_btn(sidebar, texto, lambda v=vista: cambiar_vista(v), VP["bg_mid"])
        make_sidebar_btn(sidebar, "⚙️ Ajustes [8]", lambda: cambiar_vista('Configuracion'), VP["accent1"])

    area_trabajo = tk.Frame(contenedor_principal, bg=VP["bg_dark"])
    area_trabajo.pack(side="right", fill="both", expand=True)

    f_top = tk.Frame(area_trabajo, bg=VP["bg_mid"], highlightbackground=VP["accent1"], highlightthickness=1)
    f_top.pack(fill="x", pady=(0,2), padx=0)
    sede_actual_id = tk.IntVar()
    sede_actual_nombre = tk.StringVar()
    tk.Label(f_top, text="SEDE ACTIVA:", bg=VP["bg_mid"], fg=VP["accent2"], font=("Courier", 9, "bold")).pack(side="left", padx=(10,4), pady=6)
    cb_sedes = ttk.Combobox(f_top, textvariable=sede_actual_nombre, width=28)
    cb_sedes.pack(side="left", padx=6, pady=6)
    cb_sedes.bind("<<ComboboxSelected>>", cambiar_sede)
    tk.Button(f_top, text="❓ ATAJOS [F1]", bg=VP["accent4"], fg=VP["bg_dark"], font=("Courier", 8, "bold"), relief="flat", command=mostrar_ayuda_atajos).pack(side="right", padx=10, pady=6, ipady=2)
    tk.Frame(area_trabajo, bg=VP["accent1"], height=2).pack(fill="x")

    for nombre_v in ['Punto_Venta','Inventario','Deudores','Pedidos','Reportes','Facturacion','Proveedores','Configuracion']:
        vistas[nombre_v] = tk.Frame(area_trabajo, bg=VP["bg_dark"])

    # ========== 1. PUNTO DE VENTA ==========
    p_pos = vistas['Punto_Venta']
    
    f_scan_head = tk.Frame(p_pos, bg=VP["bg_dark"])
    f_scan_head.pack(fill="x", padx=10, pady=5)
    tk.Label(f_scan_head, text="▸ Presiona [F2] para enfocar el escáner", font=("Courier", 8, "italic"), fg=VP["text_dim"], bg=VP["bg_dark"]).pack(side="right")
    
    f_scan = tk.LabelFrame(p_pos, text="⬡ ESCÁNER DE CÓDIGO DE BARRAS [F2]", pady=5, bg=VP["bg_mid"], fg=VP["accent2"], font=("Courier", 9, "bold"), highlightbackground=VP["accent2"], bd=1)
    f_scan.pack(fill="x", padx=10)
    e_scan_venta = tk.Entry(f_scan, font=("Courier", 12), bg=VP["entry_bg"], fg=VP["entry_fg"], insertbackground=VP["accent2"], relief="flat", bd=4)
    e_scan_venta.pack(fill="x", padx=10, pady=4)
    e_scan_venta.bind("<Return>", scan_venta)
    
    paned = tk.PanedWindow(p_pos, orient="horizontal", bg=VP["bg_dark"], sashwidth=5)
    paned.pack(fill="both", expand=True, padx=10, pady=5)

    f_izq = tk.LabelFrame(paned, text="⬡ PRODUCTOS DISPONIBLES [F3]", bg=VP["bg_mid"], fg=VP["accent2"], font=("Courier", 9, "bold"), bd=1)
    paned.add(f_izq)
    tree_inv_venta = ttk.Treeview(f_izq, columns=("id", "nom", "st", "pr"), show="headings")
    tree_inv_venta.pack(fill="both", expand=True)
    tree_inv_venta.bind("<Double-1>", lambda e: anadir_manual_venta())
    for c, h in zip(["id", "nom", "st", "pr"], ["ID", "Nombre", "Stock", "Precio"]): tree_inv_venta.heading(c, text=h)
        
    f_der = tk.LabelFrame(paned, text="🛒 CARRITO [F4 = CAMBIAR CANTIDAD]", bg=VP["bg_mid"], fg=VP["accent1"], font=("Courier", 9, "bold"), bd=1)
    paned.add(f_der)
    tree_cart = ttk.Treeview(f_der, columns=("n", "c", "p", "s"), show="headings")
    tree_cart.pack(fill="both", expand=True)
    tree_cart.bind('<Delete>', quitar_carrito)
    for c, h in zip(["n", "c", "p", "s"], ["Producto", "Cant", "Precio", "Subtotal"]): tree_cart.heading(c, text=h)

    lbl_total = tk.Label(f_der, text="Total: $0.00", font=("Courier", 16, "bold"), fg=VP["accent4"], bg=VP["bg_mid"])
    lbl_total.pack(pady=5)
    
    tk.Button(f_der, text="➖ QUITAR [Supr]", command=quitar_carrito, bg=VP["bg_dark"], fg=VP["accent1"], font=("Courier", 9, "bold"), relief="flat").pack(fill="x", padx=5, pady=2, ipady=3)
    btn_cancelar = tk.Button(f_der, text="❌ CANCELAR VENTA [F5]", bg=VP["bg_dark"], fg=VP["text_dim"], state="disabled", font=("Courier", 9, "bold"), relief="flat", command=cancelar_venta_atajo)
    btn_cancelar.pack(fill="x", padx=5, pady=2, ipady=4)
    btn_finalizar = tk.Button(f_der, text="✅ FINALIZAR VENTA [F12]", bg=VP["accent3"], fg=VP["bg_dark"], state="disabled", font=("Courier", 11, "bold"), relief="flat", command=finalizar_venta)
    btn_finalizar.pack(fill="x", padx=5, pady=5, ipady=6)

    # ========== 2. INVENTARIO ==========
    p_inv = vistas['Inventario']
    f_bus = tk.Frame(p_inv, bg=VP["bg_dark"])
    f_bus.pack(fill="x", padx=10, pady=8)
    tk.Label(f_bus, text="⬡ BUSCAR:", bg=VP["bg_dark"], fg=VP["accent2"], font=("Courier", 9, "bold")).pack(side="left")
             
    entry_buscar_inventario = tk.Entry(f_bus, bg=VP["entry_bg"], fg=VP["entry_fg"], insertbackground=VP["accent2"], font=("Courier", 10), relief="flat", bd=3)
    entry_buscar_inventario.pack(side="left", fill="x", expand=True, padx=6)
    tk.Button(f_bus, text="BUSCAR", command=buscar_producto, bg=VP["accent2"], fg=VP["bg_dark"], font=("Courier", 9, "bold"), relief="flat").pack(side="left", padx=4, ipady=3)

    f_form = tk.LabelFrame(p_inv, text="⬡ DATOS DEL PRODUCTO", bg=VP["bg_mid"], fg=VP["accent3"], font=("Courier", 9, "bold"), bd=1)
    f_form.pack(fill="x", padx=10, pady=4)

    def vp_label(parent, text, row): tk.Label(parent, text=text, bg=VP["bg_mid"], fg=VP["text_dim"], font=("Courier", 9)).grid(row=row, column=0, sticky="e", padx=6, pady=3)
                 
    def vp_entry(parent, row, vcmd=None):
        e = tk.Entry(parent, bg=VP["entry_bg"], fg=VP["entry_fg"], insertbackground=VP["accent2"], font=("Courier", 10), relief="flat", bd=3, width=26, validate="key", validatecommand=vcmd) if vcmd else tk.Entry(parent, bg=VP["entry_bg"], fg=VP["entry_fg"], insertbackground=VP["accent2"], font=("Courier", 10), relief="flat", bd=3, width=26)
        e.grid(row=row, column=1, pady=3, padx=4, sticky="w")
        return e

    vp_label(f_form, "Código:", 0)
    entry_codigo = vp_entry(f_form, 0)
    vp_label(f_form, "ID Producto:", 1)
    entry_id = vp_entry(f_form, 1)
    vp_label(f_form, "Nombre:", 2)
    entry_nombre = vp_entry(f_form, 2, vcmd_texto)
    vp_label(f_form, "Cantidad:", 3)
    entry_cant = vp_entry(f_form, 3, vcmd_entero_pos)
    vp_label(f_form, "Precio:", 4)
    entry_precio = vp_entry(f_form, 4, vcmd_decimal_pos)
    
    # --- BOTONES DE ACCIÓN DEL INVENTARIO ---
    f_btn_inv = tk.Frame(f_form, bg=VP["bg_mid"])
    f_btn_inv.grid(row=5, column=0, columnspan=2, pady=12)

    tk.Button(f_btn_inv, text="🧹 LIMPIAR", command=limpiar_form_inv, bg=VP["bg_dark"], fg=VP["text_dim"], font=("Courier", 8, "bold"), relief="flat").pack(side="left", padx=3, ipady=3)
    tk.Button(f_btn_inv, text="✏️ CARGAR", command=editar_producto, bg=VP["bg_dark"], fg=VP["accent4"], font=("Courier", 8, "bold"), relief="flat").pack(side="left", padx=3, ipady=3)
    tk.Button(f_btn_inv, text="➕ AGREGAR", command=agregar_producto, bg=VP["accent3"], fg=VP["bg_dark"], font=("Courier", 8, "bold"), relief="flat").pack(side="left", padx=3, ipady=3)
    tk.Button(f_btn_inv, text="💾 ACTUALIZAR", command=actualizar_producto_inv, bg=VP["accent2"], fg=VP["bg_dark"], font=("Courier", 8, "bold"), relief="flat").pack(side="left", padx=3, ipady=3)
    tk.Button(f_btn_inv, text="📦 AÑADIR STOCK", command=anadir_stock, bg=VP["accent4"], fg=VP["bg_dark"], font=("Courier", 8, "bold"), relief="flat").pack(side="left", padx=3, ipady=3)
    tk.Button(f_btn_inv, text="🗑️ ELIMINAR", command=eliminar_producto, bg=VP["btn_danger"], fg="#fff", font=("Courier", 8, "bold"), relief="flat").pack(side="left", padx=3, ipady=3)

    # --- TABLA INVENTARIO ---
    tree_inv = ttk.Treeview(p_inv, columns=("c", "i", "n", "s", "p"), show="headings")
    tree_inv.pack(fill="both", expand=True, padx=10, pady=5)
    for c, h, w in zip(["c", "i", "n", "s", "p"], ["Código", "ID", "Nombre", "Stock", "Precio"], [100, 80, 200, 70, 80]):
        tree_inv.heading(c, text=h)
        tree_inv.column(c, width=w, minwidth=w)

    # ========== 3. DEUDORES / CLIENTES ========
    p_deu = vistas['Deudores']

    def vp_form_label(parent, text): tk.Label(parent, text=text, bg=VP["bg_mid"], fg=VP["text_dim"], font=("Courier", 9)).pack(anchor="w", pady=(4,0))
                 
    def vp_form_entry(parent, width=30, vcmd=None):
        e = tk.Entry(parent, width=width, bg=VP["entry_bg"], fg=VP["entry_fg"], insertbackground=VP["accent2"], font=("Courier", 10), relief="flat", bd=3, validate="key", validatecommand=vcmd) if vcmd else tk.Entry(parent, width=width, bg=VP["entry_bg"], fg=VP["entry_fg"], insertbackground=VP["accent2"], font=("Courier", 10), relief="flat", bd=3)
        e.pack(fill="x", pady=2)
        return e

    paned_deu = tk.PanedWindow(p_deu, orient="horizontal", bg=VP["bg_dark"], sashwidth=5)
    paned_deu.pack(fill="both", expand=True, padx=10, pady=10)

    f_d_form = tk.LabelFrame(paned_deu, text="⬡ NUEVO CLIENTE / CRÉDITO", padx=10, pady=10, bg=VP["bg_mid"], fg=VP["accent3"], font=("Courier", 9, "bold"), bd=1)
    paned_deu.add(f_d_form, minsize=300)

    vp_form_label(f_d_form, "Nombre del Cliente:")
    entry_d_nombre = vp_form_entry(f_d_form, vcmd=vcmd_texto)
    vp_form_label(f_d_form, "Dirección:")
    entry_d_dir = vp_form_entry(f_d_form, vcmd=vcmd_texto)
    vp_form_label(f_d_form, "Teléfono:")
    entry_d_tel = vp_form_entry(f_d_form, vcmd=vcmd_tel)
    vp_form_label(f_d_form, "Límite de Crédito Autorizado ($):")
    entry_d_credito = vp_form_entry(f_d_form, vcmd=vcmd_decimal_pos)
    vp_form_label(f_d_form, "Deuda Inicial ($):")
    entry_d_deuda = vp_form_entry(f_d_form, vcmd=vcmd_decimal_pos)
    entry_d_deuda.insert(0, "0")
    vp_form_label(f_d_form, "Día de Visita:")
    combo_d_dia = ttk.Combobox(f_d_form, values=["Lunes","Martes","Miércoles","Jueves","Viernes","Sábado","Domingo"], state="readonly")
    combo_d_dia.pack(fill="x", pady=2)

    tk.Button(f_d_form, text="💾 GUARDAR CLIENTE", bg=VP["accent3"], fg=VP["bg_dark"], font=("Courier", 10, "bold"), relief="flat", command=guardar_deudor).pack(fill="x", pady=14, ipady=6)

    f_d_tabla = tk.LabelFrame(paned_deu, text="⬡ DIRECTORIO DE CLIENTES", bg=VP["bg_mid"], fg=VP["accent2"], font=("Courier", 9, "bold"), bd=1)
    paned_deu.add(f_d_tabla)

    tree_deu = ttk.Treeview(f_d_tabla, columns=("n", "tel", "cred", "d"), show="headings")
    tree_deu.pack(fill="both", expand=True, padx=5, pady=5)
    for c, h in zip(["n", "tel", "cred", "d"], ["Nombre", "Teléfono", "Límite Crédito", "Deuda Actual"]): tree_deu.heading(c, text=h)

    f_d_acciones = tk.Frame(f_d_tabla, bg=VP["bg_mid"])
    f_d_acciones.pack(fill="x", padx=5, pady=5)
    tk.Button(f_d_acciones, text="🗑️ ELIMINAR", bg=VP["btn_danger"], fg="white", font=("Courier", 9, "bold"), relief="flat", command=eliminar_deudor).pack(side="left", ipady=5, padx=5)
    tk.Button(f_d_acciones, text="💵 REGISTRAR ABONO", bg=VP["accent4"], fg=VP["bg_dark"], font=("Courier", 9, "bold"), relief="flat", command=abonar).pack(side="right", ipady=5, padx=5)
    tk.Button(f_d_acciones, text="🔄 ACTUALIZAR", bg=VP["bg_dark"], fg=VP["accent2"], font=("Courier", 9, "bold"), relief="flat", command=cargar_deudores).pack(side="right", ipady=5, padx=5)

    # ========== 4. PEDIDOS WEB ==========
    p_ped = vistas['Pedidos']
    p_ped.configure(bg=VP["bg_dark"])
    pedido_sel_id = tk.IntVar(value=0)

    f_ped_top = tk.Frame(p_ped, bg=VP["bg_mid"], highlightbackground=VP["accent2"], highlightthickness=1)
    f_ped_top.pack(fill="x", padx=10, pady=(10, 4))
    tk.Label(f_ped_top, text="📬  PEDIDOS DE LA TIENDA ONLINE", bg=VP["bg_mid"], fg=VP["accent2"], font=("Courier", 12, "bold")).pack(side="left", padx=14, pady=8)
    lbl_badge_pedidos = tk.Label(f_ped_top, text="● 0 pendientes", bg=VP["bg_mid"], fg=VP["accent1"], font=("Courier", 9, "bold"))
    lbl_badge_pedidos.pack(side="left", padx=6)

    def cargar_pedidos(solo_pendientes=False):
        tree_pedidos.delete(*tree_pedidos.get_children())
        lbl_detalle_ped.config(text="Selecciona un pedido para ver el detalle.")
        try:
            ruta = "/pedidos?estado=pendiente" if solo_pendientes else "/pedidos"
            data = api_get(ruta)
            if data is None:
                lbl_badge_pedidos.config(text="● Sin conexión", fg=VP["accent4"])
                return
            if len(data) == 0:
                lbl_badge_pedidos.config(text="● 0 pedidos", fg=VP["text_dim"])
                return
            
            # Contamos los pedidos pendientes para el badge
            pendientes = sum(1 for p in data if p.get("estado") == "pendiente")
            lbl_badge_pedidos.config(text=f"● {pendientes} pendiente(s)", fg=VP["accent1"] if pendientes > 0 else VP["text_dim"])
            
            for p in data:
                estado = p.get("estado", "?").upper()
                prods = p.get("productos", [])
                
                # --- AQUÍ ESTÁ LA CORRECCIÓN CLAVE ---
                # Sumamos la cantidad solo si el nombre NO contiene la palabra "NOTA"
                n_prods = 0
                if isinstance(prods, list):
                    for item in prods:
                        nombre_p = str(item.get("nombre", ""))
                        if "** NOTA" not in nombre_p:
                            n_prods += int(item.get("cantidad", 0))
                
                tree_pedidos.insert("", "end", iid=str(p["id"]), 
                                  values=(f"#{p['id']}", p.get("nombre_cliente", "—"), 
                                          p.get("fecha", "—")[:16], f"${p.get('total', 0):.2f}", 
                                          f"{n_prods} prod.", estado))
        except Exception as e: 
            print(f"Error cargando pedidos: {e}")
            lbl_badge_pedidos.config(text=f"Error: {e}", fg=VP["accent1"])

    def on_select_pedido(event=None):
        sel = tree_pedidos.selection()
        if not sel: return
        pid = int(sel[0])
        pedido_sel_id.set(pid)
        try:
            data = api_get(f"/pedidos")
            if not data: return
            pedido = next((p for p in data if p["id"] == pid), None)
            if not pedido: return
            prods = pedido.get("productos", [])
            if isinstance(prods, str):
                import json as _j
                prods = _j.loads(prods)
            lineas = [f"  Cliente : {pedido.get('nombre_cliente', '—')}", f"  Dirección: {pedido.get('direccion', '—')}", f"  Teléfono : {pedido.get('telefono', '—') or '(no proporcionado)'}", f"  Fecha    : {pedido.get('fecha', '—')}", f"  Estado   : {pedido.get('estado', '—').upper()}", "", "  ── PRODUCTOS ──"]
            for item in prods:
                nom = item.get("nombre", "?")
                cant = item.get("cantidad", "?")
                precio = item.get("precio_unitario", item.get("precio", 0))
                sub = item.get("subtotal", cant * precio if isinstance(cant, int) else "?")
                lineas.append(f"    • {nom}  ×{cant}  @ ${precio:.2f}  = ${sub:.2f}" if isinstance(sub, (int, float)) else f"    • {nom}  ×{cant}")
            lineas.append("")
            lineas.append(f"  TOTAL : ${pedido.get('total', 0):.2f}")
            lbl_detalle_ped.config(text="\n".join(lineas))
        except Exception as ex: lbl_detalle_ped.config(text=f"Error al cargar detalle: {ex}")

    def accion_entregar():
        pid = pedido_sel_id.get()
        if not pid:
            messagebox.showwarning("Aviso", "Selecciona un pedido primero")
            return
        if not messagebox.askyesno("Confirmar", f"¿Marcar pedido #{pid} como ENTREGADO?"): return
        res = api_post(f"/pedidos/entregar/{pid}", {})
        if res:
            messagebox.showinfo("Éxito", f"Pedido #{pid} marcado como entregado ✓")
            cargar_pedidos()
        else: messagebox.showerror("Error", "No se pudo actualizar el pedido.")

    def accion_denegar():
        pid = pedido_sel_id.get()
        if not pid:
            messagebox.showwarning("Aviso", "Selecciona un pedido primero")
            return
        if not messagebox.askyesno("Confirmar", f"¿DENEGAR el pedido #{pid}?"): return
        res = api_post(f"/pedidos/denegar/{pid}", {})
        if res:
            messagebox.showinfo("Pedido denegado", f"Pedido #{pid} denegado.")
            cargar_pedidos()
        else: messagebox.showerror("Error", "No se pudo denegar el pedido.")

    def accion_eliminar_pedido():
        pid = pedido_sel_id.get()
        if not pid:
            messagebox.showwarning("Aviso", "Selecciona un pedido primero")
            return
        if not messagebox.askyesno("Eliminar", f"¿Eliminar el pedido #{pid} del historial?"): return
        res = api_post(f"/pedidos/eliminar/{pid}", {}, metodo="DELETE")
        if res: cargar_pedidos()
        else: messagebox.showerror("Error", "No se pudo eliminar.")

    f_ped_filtros = tk.Frame(p_ped, bg=VP["bg_dark"])
    f_ped_filtros.pack(fill="x", padx=10, pady=2)
    tk.Button(f_ped_filtros, text="🔄 TODOS", command=lambda: cargar_pedidos(False), bg=VP["bg_mid"], fg=VP["accent2"], font=("Courier", 9, "bold"), relief="flat").pack(side="left", padx=4, ipady=3)
    tk.Button(f_ped_filtros, text="⏳ SOLO PENDIENTES", command=lambda: cargar_pedidos(True), bg=VP["bg_mid"], fg=VP["accent4"], font=("Courier", 9, "bold"), relief="flat").pack(side="left", padx=4, ipady=3)
    tk.Button(f_ped_filtros, text="↺ ACTUALIZAR", command=lambda: cargar_pedidos(False), bg=VP["accent3"], fg=VP["bg_dark"], font=("Courier", 9, "bold"), relief="flat").pack(side="right", padx=4, ipady=3)

    paned_ped = tk.PanedWindow(p_ped, orient="horizontal", bg=VP["bg_dark"], sashwidth=5)
    paned_ped.pack(fill="both", expand=True, padx=10, pady=6)

    f_ped_tabla = tk.LabelFrame(paned_ped, text="⬡ LISTA DE PEDIDOS", bg=VP["bg_mid"], fg=VP["accent2"], font=("Courier", 9, "bold"), bd=1)
    paned_ped.add(f_ped_tabla, minsize=420)

    tree_pedidos = ttk.Treeview(f_ped_tabla, columns=("id", "cliente", "fecha", "total", "prods", "estado"), show="headings")
    tree_pedidos.pack(fill="both", expand=True, padx=5, pady=5)
    tree_pedidos.tag_configure("pendiente", foreground=VP["accent4"])
    tree_pedidos.tag_configure("entregado", foreground=VP["accent2"])
    tree_pedidos.tag_configure("denegado",  foreground=VP["text_dim"])

    for col, head, w in [("id", "# Pedido", 70), ("cliente", "Cliente", 160), ("fecha", "Fecha", 120), ("total", "Total", 80), ("prods", "Productos", 70), ("estado", "Estado", 90)]:
        tree_pedidos.heading(col, text=head)
        tree_pedidos.column(col, width=w, minwidth=w)
    tree_pedidos.bind("<<TreeviewSelect>>", on_select_pedido)

    f_ped_der = tk.Frame(paned_ped, bg=VP["bg_dark"])
    paned_ped.add(f_ped_der, minsize=260)
    f_detalle = tk.LabelFrame(f_ped_der, text="⬡ DETALLE DEL PEDIDO", bg=VP["bg_mid"], fg=VP["accent3"], font=("Courier", 9, "bold"), bd=1)
    f_detalle.pack(fill="both", expand=True, padx=4, pady=(0, 6))
    lbl_detalle_ped = tk.Label(f_detalle, text="Selecciona un pedido para ver el detalle.", bg=VP["bg_mid"], fg=VP["text_main"], font=("Courier", 9), justify="left", anchor="nw", wraplength=260)
    lbl_detalle_ped.pack(fill="both", expand=True, padx=10, pady=10)

    f_ped_botones = tk.LabelFrame(f_ped_der, text="⬡ ACCIONES", bg=VP["bg_mid"], fg=VP["accent3"], font=("Courier", 9, "bold"), bd=1, padx=8, pady=8)
    f_ped_botones.pack(fill="x", padx=4, pady=(0, 4))
    tk.Button(f_ped_botones, text="✅ MARCAR ENTREGADO", bg=VP["accent2"], fg=VP["bg_dark"], font=("Courier", 10, "bold"), relief="flat", command=accion_entregar).pack(fill="x", pady=4, ipady=6)
    tk.Button(f_ped_botones, text="❌ DENEGAR PEDIDO", bg=VP["btn_danger"], fg="#fff", font=("Courier", 10, "bold"), relief="flat", command=accion_denegar).pack(fill="x", pady=4, ipady=6)
    tk.Button(f_ped_botones, text="🗑 ELIMINAR DEL HISTORIAL", bg=VP["bg_dark"], fg=VP["text_dim"], font=("Courier", 9, "bold"), relief="flat", command=accion_eliminar_pedido).pack(fill="x", pady=4, ipady=4)

    btn_pedidos_sidebar.config(command=lambda: [cambiar_vista('Pedidos'), cargar_pedidos()])
    root.bind('<Control-Key-4>', lambda event: [cambiar_vista('Pedidos'), cargar_pedidos()])

    # ========== 5. REPORTES Y CORTES ==========
    p_rep = vistas['Reportes']
    f_rep_top = tk.Frame(p_rep, bg=VP["bg_mid"])
    f_rep_top.pack(fill="x", padx=10, pady=10)
    tk.Label(f_rep_top, text="FILTRO:", bg=VP["bg_mid"], fg=VP["accent2"], font=("Courier", 9, "bold")).pack(side="left", padx=5)
    cb_filtro = ttk.Combobox(f_rep_top, values=["Hoy", "Ayer", "Últimos 7 días", "Este Mes"], state="readonly")
    cb_filtro.set("Hoy")
    cb_filtro.pack(side="left", padx=5)
    tk.Button(f_rep_top, text="⬡ FILTRAR", bg=VP["accent2"], fg=VP["bg_dark"], font=("Courier", 9, "bold"), relief="flat", command=cargar_reporte).pack(side="left", padx=5, ipady=3)
    tk.Button(f_rep_top, text="💰 CORTE DE CAJA", bg=VP["accent1"], fg=VP["bg_dark"], font=("Courier", 10, "bold"), relief="flat", command=corte_caja).pack(side="right", padx=10, ipady=5)
    tree_rep = ttk.Treeview(p_rep, columns=("id", "f", "c", "t", "m"), show="headings", height=8)
    tree_rep.pack(fill="x", padx=10, pady=5)
    for c, h in zip(["id", "f", "c", "t", "m"], ["ID Venta", "Fecha/Hora", "Cliente", "Total", "Método Pago"]): tree_rep.heading(c, text=h)
    fig = plt.Figure(figsize=(5, 3), dpi=100, facecolor=VP["bg_dark"])
    canvas_graf = FigureCanvasTkAgg(fig, master=p_rep)
    canvas_graf.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=5)

    # ====== 5. FACTURACIÓN Y COTIZACIONES =====
    p_fac = vistas['Facturacion']
    nb_fac = ttk.Notebook(p_fac)
    nb_fac.pack(fill="both", expand=True, padx=10, pady=10)
    tab_coti = tk.Frame(nb_fac, bg=VP["bg_dark"])
    nb_fac.add(tab_coti, text="📄 Crear Cotización")
    tk.Label(tab_coti, text="Herramienta para crear presupuestos sin descontar del inventario.", fg=VP["text_dim"], bg=VP["bg_dark"], font=("Courier", 9)).pack(pady=10)
    tk.Button(tab_coti, text="Generar Cotización PDF (En construcción)", bg=VP["accent4"], fg=VP["bg_dark"], font=("Courier", 11), relief="flat").pack(pady=20, ipady=6)
    tab_cfdi = tk.Frame(nb_fac, bg=VP["bg_dark"])
    nb_fac.add(tab_cfdi, text="🏛️ Timbrado CFDI (SAT)")
    f_cfdi = tk.LabelFrame(tab_cfdi, text="⬡ DATOS FISCALES DEL CLIENTE", padx=20, pady=20, bg=VP["bg_mid"], fg=VP["accent3"], font=("Courier", 9, "bold"), bd=1)
    f_cfdi.pack(fill="x", padx=20, pady=20)
    for row, lbl, width in [(0,"RFC:",30),(1,"Razón Social:",40)]:
        tk.Label(f_cfdi, text=lbl, bg=VP["bg_mid"], fg=VP["text_dim"], font=("Courier", 9)).grid(row=row, column=0, sticky="e", pady=5)
        tk.Entry(f_cfdi, width=width, bg=VP["entry_bg"], fg=VP["entry_fg"], insertbackground=VP["accent2"], relief="flat", bd=3).grid(row=row, column=1, pady=5, padx=10)
    tk.Label(f_cfdi, text="Uso CFDI:", bg=VP["bg_mid"], fg=VP["text_dim"], font=("Courier", 9)).grid(row=2, column=0, sticky="e", pady=5)
    ttk.Combobox(f_cfdi, values=["G01 - Adquisición de mercancias","G03 - Gastos en general"], width=37).grid(row=2, column=1, pady=5, padx=10)
    tk.Button(f_cfdi, text="TIMBRAR FACTURA", bg=VP["accent3"], fg=VP["bg_dark"], font=("Courier", 10, "bold"), relief="flat").grid(row=3, column=0, columnspan=2, pady=15, ipady=5)

    # ============ 6. PROVEEDORES ==============
    p_prov = vistas['Proveedores']
    paned_prov = tk.PanedWindow(p_prov, orient="horizontal", bg=VP["bg_dark"], sashwidth=5)
    paned_prov.pack(fill="both", expand=True, padx=10, pady=10)
    f_p_form = tk.LabelFrame(paned_prov, text="⬡ REGISTRAR PROVEEDOR", padx=10, pady=10, bg=VP["bg_mid"], fg=VP["accent3"], font=("Courier", 9, "bold"), bd=1)
    paned_prov.add(f_p_form, minsize=300)

    vp_form_label(f_p_form, "Empresa/Marca:")
    entry_p_empresa = vp_form_entry(f_p_form, vcmd=vcmd_texto)
    vp_form_label(f_p_form, "Nombre Contacto:")
    entry_p_contacto = vp_form_entry(f_p_form, vcmd=vcmd_texto)
    vp_form_label(f_p_form, "Teléfono/WhatsApp:")
    entry_p_tel = vp_form_entry(f_p_form, vcmd=vcmd_tel)
    vp_form_label(f_p_form, "Día de Visita:")
    combo_p_dia = ttk.Combobox(f_p_form, values=["Lunes","Martes","Miércoles","Jueves","Viernes"], state="readonly")
    combo_p_dia.pack(fill="x", pady=2)

    tk.Button(f_p_form, text="💾 GUARDAR PROVEEDOR", bg=VP["accent3"], fg=VP["bg_dark"], font=("Courier", 10, "bold"), relief="flat", command=guardar_proveedor).pack(fill="x", pady=14, ipady=6)

    f_p_tabla = tk.LabelFrame(paned_prov, text="⬡ DIRECTORIO ACTIVO", bg=VP["bg_mid"], fg=VP["accent2"], font=("Courier", 9, "bold"), bd=1)
    paned_prov.add(f_p_tabla)
    
    # Botonera superior de Proveedores
    f_p_acciones = tk.Frame(f_p_tabla, bg=VP["bg_mid"])
    f_p_acciones.pack(fill="x", padx=5, pady=5)
    tk.Button(f_p_acciones, text="🗑️ ELIMINAR", bg=VP["btn_danger"], fg="white", font=("Courier", 9, "bold"), relief="flat", command=eliminar_proveedor).pack(side="left", ipady=5, padx=5)
    tk.Button(f_p_acciones, text="🔄 ACTUALIZAR", bg=VP["bg_dark"], fg=VP["accent2"], font=("Courier", 9, "bold"), relief="flat", command=cargar_proveedores).pack(side="right", ipady=5, padx=5)

    tree_prov = ttk.Treeview(f_p_tabla, columns=("emp", "cont", "tel", "dia"), show="headings")
    tree_prov.pack(fill="both", expand=True, padx=5, pady=5)
    for c, h in zip(["emp","cont","tel","dia"], ["Empresa","Contacto","Teléfono","Día Visita"]): tree_prov.heading(c, text=h)

    # ============ 7. CONFIGURACIÓN ============
    p_conf = vistas['Configuracion']
    p_conf.configure(bg=VP["bg_dark"])
    tk.Label(p_conf, text="⚙️  AJUSTES DEL SISTEMA", font=("Courier", 14, "bold"), fg=VP["accent1"], bg=VP["bg_dark"]).pack(pady=12)

    nb_conf = ttk.Notebook(p_conf)
    nb_conf.pack(fill="both", expand=True, padx=20, pady=10)

    f_ticket = tk.Frame(nb_conf, padx=20, pady=20, bg=VP["bg_dark"])
    nb_conf.add(f_ticket, text="Diseño de Ticket")

    campos_ticket = {}
    conf_fields = [("Encabezado del Negocio:", "ticket_header", 0), ("RFC Fiscal:", "ticket_rfc", 1), ("Dirección:", "ticket_direccion", 2), ("Mensaje de Despedida:", "ticket_footer", 3)]
    for lbl_text, key, row in conf_fields:
        tk.Label(f_ticket, text=lbl_text, bg=VP["bg_dark"], fg=VP["text_dim"], font=("Courier", 9)).grid(row=row, column=0, sticky="w", pady=5)
        e = tk.Entry(f_ticket, width=40, bg=VP["entry_bg"], fg=VP["entry_fg"], insertbackground=VP["accent2"], font=("Courier", 10), relief="flat", bd=3)
        e.grid(row=row, column=1, pady=5, padx=10)
        e.insert(0, CONFIGURACION.get(key, ""))
        campos_ticket[key.replace("ticket_", "")] = e

    tk.Label(f_ticket, text="Tasa de IVA (%):", bg=VP["bg_dark"], fg=VP["text_dim"], font=("Courier", 9)).grid(row=4, column=0, sticky="w", pady=5)
    e_iva = tk.Entry(f_ticket, width=10, bg=VP["entry_bg"], fg=VP["entry_fg"], insertbackground=VP["accent2"], font=("Courier", 10), relief="flat", bd=3)
    e_iva.grid(row=4, column=1, sticky="w", pady=5, padx=10)
    e_iva.insert(0, CONFIGURACION.get("impuesto_iva", "16"))
    campos_ticket['iva'] = e_iva

    tk.Button(f_ticket, text="💾 GUARDAR CAMBIOS DEL TICKET", bg=VP["accent3"], fg=VP["bg_dark"], font=("Courier", 10, "bold"), relief="flat", command=lambda: guardar_ajustes_ui(campos_ticket)).grid(row=5, column=0, columnspan=2, pady=20, ipady=5, sticky="ew")

    f_mant = tk.Frame(nb_conf, padx=20, pady=20, bg=VP["bg_dark"])
    nb_conf.add(f_mant, text="Sistema y Respaldo")
    tk.Button(f_mant, text="👥 GESTIONAR USUARIOS Y SEDES", bg=VP["accent4"], fg=VP["bg_dark"], font=("Courier", 10, "bold"), relief="flat", command=abrir_gestion_usuarios).pack(fill="x", pady=10, ipady=8)
    tk.Button(f_mant, text="💾 DESCARGAR RESPALDO DE BASE DE DATOS", bg=VP["accent2"], fg=VP["bg_dark"], font=("Courier", 10, "bold"), relief="flat", command=realizar_respaldo).pack(fill="x", pady=10, ipady=8)

    # Iniciar App
    root.protocol("WM_DELETE_WINDOW", lambda: [guardar_configuracion(), root.destroy()])
    root.after(500, cargar_sedes_gui)
    cambiar_vista("Punto_Venta") 
    root.mainloop()

# --- LOGIN ---
def login_screen():
    login_win = tk.Tk()
    login_win.title("✦ JORGE CHAVEZ POS ✦")
    login_win.geometry("420x320")
    login_win.configure(bg=VP["bg_dark"])
    login_win.resizable(False, False)

    tk.Label(login_win, text="▓▓ JORGE CHAVEZ POS ▓▓", bg=VP["bg_dark"], fg=VP["accent1"], font=("Courier", 15, "bold")).pack(pady=(28, 2))
    tk.Label(login_win, text="ａｅｓｔｈｅｔｉｃ ｓｔｏｒｅ ｓｙｓｔｅｍ", bg=VP["bg_dark"], fg=VP["accent3"], font=("Courier", 8)).pack(pady=(0, 18))

    f_form = tk.Frame(login_win, bg=VP["bg_mid"], padx=24, pady=18, highlightbackground=VP["accent3"], highlightthickness=1)
    f_form.pack(padx=30, fill="x")

    tk.Label(f_form, text="USUARIO", bg=VP["bg_mid"], fg=VP["accent2"], font=("Courier", 9, "bold")).pack(anchor="w")
    e_user = tk.Entry(f_form, bg=VP["entry_bg"], fg=VP["entry_fg"], insertbackground=VP["accent2"], font=("Courier", 11), relief="flat", bd=4)
    e_user.pack(fill="x", pady=(2, 10))

    tk.Label(f_form, text="CONTRASEÑA", bg=VP["bg_mid"], fg=VP["accent2"], font=("Courier", 9, "bold")).pack(anchor="w")
    e_pass = tk.Entry(f_form, show="●", bg=VP["entry_bg"], fg=VP["entry_fg"], insertbackground=VP["accent2"], font=("Courier", 11), relief="flat", bd=4)
    e_pass.pack(fill="x", pady=(2, 0))

    def intentar_login(event=None):
        u = e_user.get().strip()
        p = e_pass.get().strip()
        res = api_post("/login", {"username": u, "password": p})
        if res and "mensaje" in res and res["mensaje"] == "Login exitoso":
            rol = res.get("rol", "vendedor")
            login_win.destroy()
            iniciar_aplicacion_principal(rol, u)
        else:
            messagebox.showerror("Error", "Credenciales incorrectas o sin conexión")

    login_win.bind("<Return>", intentar_login)
    tk.Button(login_win, text="► ACCEDER AL SISTEMA ◄", bg=VP["accent1"], fg=VP["bg_dark"], font=("Courier", 11, "bold"), relief="flat", activebackground=VP["accent3"], activeforeground=VP["bg_dark"], command=intentar_login).pack(pady=18, padx=30, fill="x", ipady=6)
    tk.Label(login_win, text="▀▄▀▄▀▄▀▄▀▄▀▄▀▄▀▄▀▄▀▄▀▄▀▄", bg=VP["bg_dark"], fg=VP["accent3"], font=("Courier", 7)).pack(pady=(0, 4))

    e_user.focus()
    login_win.mainloop()

if __name__ == "__main__":
    cargar_configuracion()
    login_screen()