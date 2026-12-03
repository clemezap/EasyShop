// Administración de EasyShop: productos (catálogo + inventario) e historial de compras.
"use strict";

const SERVICIOS = [["catalogo", "Catálogo"], ["carrito", "Carrito"], ["ordenes", "Órdenes"]];
const SUGERENCIAS = ["📦", "🧊", "🧺", "☕", "📺", "💻", "📱", "🎧", "👕", "👟", "🧥", "👗", "🛋️", "💡", "🍳", "🪴"];

const estado = {
  categorias: [],
  filtro: { categoria: "", min: "", max: "" },
  productos: [],          // lo que muestra la tabla (con filtros)
  existencias: {},        // { producto_id: stock } o null si órdenes no respondió
  catalogo: new Map(),    // todos los productos, para mostrar su emoji en el historial
  editando: null,         // producto que se edita, o null si es nuevo
  eliminando: null,
  cliente: null,          // cliente elegido en el historial
};

const nombreCategoria = (id) => estado.categorias.find((c) => c.id === id)?.nombre ?? id;

function avisar(mensaje, tipo = "") {
  const aviso = el("div", { class: `aviso ${tipo}`.trim() }, mensaje);
  $("#avisos").append(aviso);
  setTimeout(() => aviso.remove(), tipo === "mal" ? 7000 : 4000);
}

// Ejecuta una acción con el botón deshabilitado mientras termina.
async function conBoton(boton, accion) {
  boton.disabled = true;
  try {
    return await accion();
  } finally {
    boton.disabled = false;
  }
}

// ---------------------------------------------------------------- estado de los servicios

async function verificarServicios() {
  const chips = await Promise.all(SERVICIOS.map(async ([id, nombre]) => {
    let datos;
    try {
      const control = new AbortController();
      const reloj = setTimeout(() => control.abort(), 8000);
      const r = await fetch(`/${id}/health`, { signal: control.signal });
      clearTimeout(reloj);
      datos = await r.json();
    } catch {
      datos = {};
    }
    const estadoServicio = datos.estado ?? "no disponible";
    const clase = { ok: "ok", degradado: "degradado" }[estadoServicio] ?? "mal";
    const partes = Object.entries(datos).filter(([, v]) => typeof v === "boolean")
      .map(([base, ok]) => `${base}: ${ok ? "responde" : "no responde"}`);
    return el("span", { class: "servicio", title: partes.join(" · ") || datos.detail || "" },
      el("i", { class: `punto ${clase}`, "aria-hidden": "true" }), `${nombre}: ${estadoServicio}`);
  }));
  $("#servicios").replaceChildren(
    el("span", { class: "suave chico" }, "Servicios"),
    ...chips,
    el("button", { type: "button", class: "ligero chico", onclick: (e) => conBoton(e.currentTarget, verificarServicios) }, "Verificar"));
}

// ---------------------------------------------------------------- productos

function pintarCategorias() {
  const opciones = [{ id: "", nombre: "Todas" }, ...estado.categorias];
  $("#categorias").replaceChildren(...opciones.map((c) => el("button", {
    type: "button",
    "aria-pressed": String(estado.filtro.categoria === c.id),
    onclick: () => {
      estado.filtro.categoria = c.id;
      pintarCategorias();
      cargarProductos();
    },
  }, c.nombre)));
}

async function cargarProductos() {
  const consulta = new URLSearchParams();
  const { categoria, min, max } = estado.filtro;
  if (categoria) consulta.set("categoria", categoria);
  if (min !== "") consulta.set("precio_min", min);
  if (max !== "") consulta.set("precio_max", max);
  const aviso = $("#aviso-productos");
  aviso.replaceChildren();

  let respuesta;
  try {
    respuesta = await api("GET", `/catalogo/productos?${consulta}`);
  } catch (error) {
    $("#meta").textContent = "No se pudo consultar el catálogo";
    $("#filas").replaceChildren(el("tr", {}, el("td", { colspan: 7, class: "vacio" }, error.message)));
    return;
  }
  estado.productos = respuesta.datos;
  if (!categoria && min === "" && max === "") estado.catalogo = new Map(respuesta.datos.map((p) => [p.id, p]));

  try {
    const ids = estado.productos.map((p) => p.id);
    estado.existencias = ids.length
      ? (await api("GET", `/ordenes/inventario?ids=${ids.join(",")}`)).existencias : {};
  } catch (error) {
    estado.existencias = null;
    aviso.replaceChildren(el("p", { class: "alerta atencion" },
      `No se pudieron consultar las existencias: ${error.message}`));
  }

  const origen = respuesta.origen === "cache" ? "caché de Redis" : "MongoDB";
  const n = estado.productos.length;
  $("#meta").textContent = `${n} ${n === 1 ? "producto" : "productos"} · respuesta desde ${origen} en ${respuesta.ms} ms`;
  pintarProductos();
}

function insigniaExistencias(id) {
  if (estado.existencias === null) return el("span", { class: "insignia sin" }, "—");
  const stock = estado.existencias[id];
  if (stock === undefined) return el("span", { class: "insignia sin", title: "El producto no está en el inventario" }, "Sin registrar");
  const clase = stock <= 0 ? "agotado" : stock <= 3 ? "pocas" : "";
  return el("span", { class: `insignia ${clase}`.trim() }, stock <= 0 ? "Agotado" : String(stock));
}

function pintarProductos() {
  if (!estado.productos.length) {
    $("#filas").replaceChildren(el("tr", {}, el("td", { colspan: 7, class: "vacio" }, "No hay productos con estos filtros.")));
    return;
  }
  $("#filas").replaceChildren(...estado.productos.map((p) => {
    const c = p.calificacion ?? { cantidad: 0 };
    return el("tr", {},
      el("td", {}, el("span", { class: "emoji-celda", "aria-hidden": "true" }, p.imagen || EMOJI_POR_DEFECTO)),
      el("td", {},
        el("div", { class: "producto-nombre" }, p.nombre),
        el("div", { class: "mono suave" }, p.id)),
      el("td", {}, nombreCategoria(p.categoria)),
      el("td", { class: "num" }, dinero(p.precio)),
      el("td", { class: "num" }, insigniaExistencias(p.id)),
      el("td", {}, c.cantidad
        ? el("span", {}, estrellas(c.promedio), ` ${c.promedio.toFixed(1)} `, el("span", { class: "suave" }, `(${c.cantidad})`))
        : el("span", { class: "suave chico" }, "Sin reseñas")),
      el("td", {}, el("div", { class: "acciones" },
        el("button", { type: "button", class: "ligero chico", onclick: () => abrirProducto(p) }, "Editar"),
        el("button", { type: "button", class: "peligro chico", onclick: () => abrirEliminar(p) }, "Eliminar"))));
  }));
}

$("#filtro-precio").addEventListener("submit", (e) => {
  e.preventDefault();
  const f = e.currentTarget.elements;
  if (f.min.value !== "" && f.max.value !== "" && Number(f.min.value) > Number(f.max.value)) {
    avisar("El precio mínimo no puede ser mayor que el máximo.", "mal");
    return;
  }
  estado.filtro.min = f.min.value;
  estado.filtro.max = f.max.value;
  cargarProductos();
});

$("#limpiar").addEventListener("click", () => {
  $("#filtro-precio").reset();
  estado.filtro = { categoria: "", min: "", max: "" };
  pintarCategorias();
  cargarProductos();
});

// ---------------------------------------------------------------- agregar y editar

const dialogo = $("#dialogo-producto");
const formulario = $("#formulario-producto");

function renglonAtributo(clave = "", valor = "") {
  const fila = el("div", { class: "atributo" },
    el("input", { class: "clave", placeholder: "Nombre (ej. talla)", value: clave, "aria-label": "Nombre del atributo", maxlength: 60 }),
    el("input", { class: "valor", placeholder: "Valor (ej. M, 300, true)", value: valor, "aria-label": "Valor del atributo", maxlength: 200 }),
    el("button", { type: "button", class: "ligero", "aria-label": "Quitar atributo", onclick: () => fila.remove() }, "×"));
  return fila;
}

// "300" -> 300, "true" -> true; lo demás se guarda como texto.
function leerValor(texto) {
  const t = texto.trim();
  if (/^-?\d+(\.\d+)?$/.test(t)) return Number(t);
  if (t === "true" || t === "false") return t === "true";
  return t;
}

function leerAtributos() {
  const atributos = {};
  for (const fila of $("#atributos").children) {
    const clave = fila.querySelector(".clave").value.trim();
    const valor = fila.querySelector(".valor").value;
    if (!clave && !valor.trim()) continue;
    if (!clave) throw new Error("Cada atributo necesita un nombre.");
    if (clave.startsWith("$") || clave.includes(".")) throw new Error(`El nombre "${clave}" no puede llevar "$" ni ".".`);
    if (clave in atributos) throw new Error(`El atributo "${clave}" está repetido.`);
    atributos[clave] = leerValor(valor);
  }
  return atributos;
}

function actualizarVista() {
  $("#vista-imagen").textContent = formulario.elements.imagen.value.trim() || EMOJI_POR_DEFECTO;
}

function abrirProducto(producto = null) {
  estado.editando = producto;
  formulario.reset();
  $("#error-producto").hidden = true;
  $("#titulo-dialogo").textContent = producto ? "Editar producto" : "Agregar producto";
  const f = formulario.elements;
  f.categoria.replaceChildren(...estado.categorias.map((c) => el("option", { value: c.id }, c.nombre)));
  $("#atributos").replaceChildren();

  if (producto) {
    f.nombre.value = producto.nombre;
    f.categoria.value = producto.categoria;
    f.precio.value = producto.precio;
    f.descripcion.value = producto.descripcion ?? "";
    f.imagen.value = producto.imagen ?? "";
    const stock = estado.existencias?.[producto.id];
    f.stock.value = stock ?? "";
    for (const [k, v] of Object.entries(producto.atributos ?? {})) $("#atributos").append(renglonAtributo(k, String(v)));
  } else {
    f.stock.value = "0";
    $("#atributos").append(renglonAtributo());
  }
  actualizarVista();
  dialogo.showModal();
  f.nombre.focus();
}

function errorDialogo(mensaje) {
  const caja = $("#error-producto");
  caja.textContent = mensaje;
  caja.hidden = false;
  caja.scrollIntoView({ block: "nearest" });
}

async function guardarProducto() {
  const f = formulario.elements;
  if (!formulario.reportValidity()) return;
  let atributos;
  try {
    atributos = leerAtributos();
  } catch (error) {
    return errorDialogo(error.message);
  }
  const datos = {
    nombre: f.nombre.value.trim(),
    categoria: f.categoria.value,
    precio: Number(f.precio.value),
    descripcion: f.descripcion.value.trim(),
    imagen: f.imagen.value.trim(),
    atributos,
  };
  const stock = Number(f.stock.value);
  if (!datos.nombre) return errorDialogo("Escribe el nombre del producto.");
  if (!Number.isInteger(stock) || stock < 0) return errorDialogo("Las existencias deben ser un número entero de 0 en adelante.");

  // 1) El producto lo guarda el catálogo (MongoDB, validado con $jsonSchema).
  let id = estado.editando?.id;
  try {
    if (id) await api("PUT", `/catalogo/productos/${id}`, datos);
    else id = (await api("POST", "/catalogo/productos", datos)).id;
  } catch (error) {
    return errorDialogo(error.message);
  }

  // 2) Las existencias las guarda el servicio de órdenes (PostgreSQL).
  dialogo.close();
  try {
    await api("PUT", `/ordenes/inventario/${id}`, { stock });
    avisar(estado.editando ? `Se guardaron los cambios de "${datos.nombre}".` : `Se agregó "${datos.nombre}".`);
  } catch (error) {
    avisar(`"${datos.nombre}" se guardó en el catálogo, pero las existencias no: ${error.message}. Edítalo para intentarlo de nuevo.`, "atencion");
  }
  await cargarProductos();
  if (estado.filtro.categoria || estado.filtro.min || estado.filtro.max) refrescarCatalogo();
}

formulario.addEventListener("submit", (e) => {
  e.preventDefault();
  conBoton($("#guardar-producto"), guardarProducto);
});
formulario.elements.imagen.addEventListener("input", actualizarVista);
$("#agregar-atributo").addEventListener("click", () => {
  const fila = renglonAtributo();
  $("#atributos").append(fila);
  fila.querySelector(".clave").focus();
});
$("#sugerencias").replaceChildren(...SUGERENCIAS.map((emoji) => el("button", {
  type: "button", title: `Usar ${emoji}`,
  onclick: () => {
    formulario.elements.imagen.value = emoji;
    actualizarVista();
  },
}, emoji)));
$("#nuevo").addEventListener("click", () => abrirProducto());
document.querySelectorAll("[data-cerrar]").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close()));

// ---------------------------------------------------------------- eliminar

const dialogoEliminar = $("#dialogo-eliminar");

function abrirEliminar(producto) {
  estado.eliminando = producto;
  $("#error-eliminar").hidden = true;
  $("#texto-eliminar").replaceChildren(
    "¿Eliminar ", el("strong", {}, `${producto.imagen || ""} ${producto.nombre}`.trim()), "? ",
    "También se borran sus reseñas. Las órdenes que ya lo incluyen se conservan en el historial. ",
    "Esta acción no se puede deshacer.");
  dialogoEliminar.showModal();
}

$("#confirmar-eliminar").addEventListener("click", (e) => conBoton(e.currentTarget, async () => {
  const p = estado.eliminando;
  try {
    await api("DELETE", `/catalogo/productos/${p.id}`);
  } catch (error) {
    $("#error-eliminar").textContent = error.message;
    $("#error-eliminar").hidden = false;
    return;
  }
  dialogoEliminar.close();
  avisar(`Se eliminó "${p.nombre}".`);
  await cargarProductos();
  refrescarCatalogo();
}));

// ---------------------------------------------------------------- historial

// Mapa de todos los productos (para el emoji); no importa si falla.
async function refrescarCatalogo() {
  try {
    const r = await api("GET", "/catalogo/productos");
    estado.catalogo = new Map(r.datos.map((p) => [p.id, p]));
  } catch { /* el historial muestra un emoji genérico */ }
}

async function cargarClientes() {
  let clientes;
  try {
    clientes = await api("GET", "/ordenes/clientes");
  } catch (error) {
    $("#clientes").replaceChildren(el("tr", {}, el("td", { colspan: 4, class: "vacio" }, error.message)));
    return;
  }
  if (!clientes.length) {
    $("#clientes").replaceChildren(el("tr", {}, el("td", { colspan: 4, class: "vacio" }, "Todavía no hay clientes registrados.")));
    return;
  }
  $("#clientes").replaceChildren(...clientes.map((c) => {
    const fila = el("tr", {
      "data-id": c.id,
      tabindex: 0,
      class: estado.cliente?.id === c.id ? "activo" : null,
      onclick: () => verCliente(c),
      onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); verCliente(c); } },
    },
    el("td", {}, el("div", { class: "producto-nombre" }, c.nombre), el("div", { class: "suave chico" }, c.email)),
    el("td", { class: "num" }, String(c.num_ordenes)),
    el("td", { class: "num" }, dinero(c.total_gastado)),
    el("td", { class: "chico" }, c.ultima_compra ? fecha(c.ultima_compra) : el("span", { class: "suave" }, "Sin compras")));
    return fila;
  }));
  // Si había un cliente elegido, se actualiza su detalle.
  if (estado.cliente) {
    const actualizado = clientes.find((c) => c.id === estado.cliente.id);
    if (actualizado) verCliente(actualizado, false);
  }
}

async function verCliente(cliente, desplazar = true) {
  estado.cliente = cliente;
  document.querySelectorAll("#clientes tr")
    .forEach((tr) => tr.classList.toggle("activo", tr.dataset.id === String(cliente.id)));
  const zona = $("#detalle-cliente");
  zona.replaceChildren(el("p", { class: "suave" }, "Cargando órdenes…"));

  let ordenes;
  try {
    ordenes = await api("GET", `/ordenes/ordenes/cliente/${cliente.id}`);
  } catch (error) {
    zona.replaceChildren(el("p", { class: "alerta error" }, error.message));
    return;
  }
  if (estado.cliente !== cliente) return; // se eligió otro mientras cargaba

  zona.replaceChildren(
    el("div", {},
      el("h3", {}, cliente.nombre),
      el("p", { class: "suave chico" }, `${cliente.email} · cliente #${cliente.id} · registrado el ${fecha(cliente.creado_en, { dateStyle: "medium" })}`)),
    el("div", { class: "resumen-cliente" },
      el("div", {}, el("span", { class: "suave chico" }, "Órdenes"), el("strong", {}, String(cliente.num_ordenes))),
      el("div", {}, el("span", { class: "suave chico" }, "Total gastado"), el("strong", {}, dinero(cliente.total_gastado)))),
    ...(ordenes.length ? ordenes.map((o) => el("article", { class: "orden" },
      el("div", { class: "orden-cabecera" },
        el("span", {}, el("strong", {}, `Orden #${o.orden_id}`), el("span", { class: "suave chico" }, ` · ${fecha(o.creada_en)}`)),
        el("strong", { class: "num" }, dinero(o.total))),
      ...o.articulos.map((a) => {
        const producto = estado.catalogo.get(a.producto_id);
        return el("div", { class: "orden-renglon" },
          el("span", { class: "emoji", "aria-hidden": "true" }, producto?.imagen || EMOJI_POR_DEFECTO),
          el("span", {},
            a.nombre ?? producto?.nombre ?? el("span", { class: "mono" }, a.producto_id),
            el("br"),
            el("span", { class: "suave chico" }, `${a.cantidad} × ${dinero(a.precio_unitario)}`)),
          el("span", { class: "num" }, dinero(a.cantidad * a.precio_unitario)));
      })))
      : [el("p", { class: "suave" }, "Este cliente todavía no ha comprado nada.")]));
  if (desplazar && window.matchMedia("(max-width: 900px)").matches) zona.scrollIntoView({ behavior: "smooth" });
}

$("#recargar-historial").addEventListener("click", (e) => conBoton(e.currentTarget, async () => {
  await refrescarCatalogo();
  await cargarClientes();
}));

// ---------------------------------------------------------------- arranque

async function iniciar() {
  verificarServicios();
  try {
    estado.categorias = await api("GET", "/catalogo/categorias");
  } catch {
    estado.categorias = [];
  }
  pintarCategorias();
  await cargarProductos();
  if (!estado.catalogo.size) await refrescarCatalogo();
  cargarClientes();
}

iniciar();
