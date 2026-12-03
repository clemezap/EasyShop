// Administración de EasyShop: historial de compras de los clientes.
// Clientes y órdenes -> servicio de órdenes · Emoji de cada producto -> catálogo (opcional)
"use strict";

const SERVICIOS = [["catalogo", "Catálogo"], ["carrito", "Carrito"], ["ordenes", "Órdenes"]];

const estado = {
  clientes: [],
  catalogo: new Map(),   // producto_id -> producto, solo para mostrar su emoji
  cliente: null,         // cliente elegido
};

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
  const boton = el("button", { type: "button", class: "ligero chico" }, "Verificar");
  boton.addEventListener("click", async () => {
    boton.disabled = true;
    await verificarServicios();
  });
  $("#servicios").replaceChildren(el("span", { class: "suave chico" }, "Servicios"), ...chips, boton);
}

// ---------------------------------------------------------------- historial

// Mapa de productos para mostrar su emoji; si el catálogo no responde, se usa uno genérico.
async function cargarCatalogo() {
  try {
    const r = await api("GET", "/catalogo/productos");
    estado.catalogo = new Map(r.datos.map((p) => [p.id, p]));
  } catch {
    estado.catalogo = new Map();
  }
}

function pintarTotales() {
  const c = estado.clientes;
  const ordenes = c.reduce((t, x) => t + x.num_ordenes, 0);
  const vendido = c.reduce((t, x) => t + Number(x.total_gastado), 0);
  const conCompras = c.filter((x) => x.num_ordenes > 0).length;
  const dato = (titulo, valor) => el("div", {}, el("span", { class: "suave chico" }, titulo), el("strong", {}, valor));
  $("#totales").replaceChildren(
    dato("Clientes registrados", String(c.length)),
    dato("Clientes con compras", String(conCompras)),
    dato("Órdenes", String(ordenes)),
    dato("Total vendido", dinero(vendido)));
}

function pintarClientes() {
  const texto = $("#buscar").value.trim().toLowerCase();
  const lista = estado.clientes.filter((c) =>
    !texto || c.nombre.toLowerCase().includes(texto) || c.email.toLowerCase().includes(texto));
  if (!lista.length) {
    const mensaje = estado.clientes.length ? "Ningún cliente coincide con la búsqueda." : "Todavía no hay clientes registrados.";
    $("#clientes").replaceChildren(el("tr", {}, el("td", { colspan: 4, class: "vacio" }, mensaje)));
    return;
  }
  $("#clientes").replaceChildren(...lista.map((c) => el("tr", {
    "data-id": c.id,
    tabindex: 0,
    class: estado.cliente?.id === c.id ? "activo" : null,
    onclick: () => verCliente(c),
    onkeydown: (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        verCliente(c);
      }
    },
  },
  el("td", {}, el("div", { class: "nombre" }, c.nombre), el("div", { class: "suave chico" }, c.email)),
  el("td", { class: "num" }, String(c.num_ordenes)),
  el("td", { class: "num" }, dinero(c.total_gastado)),
  el("td", { class: "chico" }, c.ultima_compra ? fecha(c.ultima_compra) : el("span", { class: "suave" }, "Sin compras")))));
}

async function cargarClientes() {
  try {
    estado.clientes = await api("GET", "/ordenes/clientes");
  } catch (error) {
    estado.clientes = [];
    $("#totales").replaceChildren();
    $("#clientes").replaceChildren(el("tr", {}, el("td", { colspan: 4, class: "vacio" },
      `No se pudo consultar el historial: ${error.message}`)));
    return;
  }
  pintarTotales();
  pintarClientes();
  // Si había un cliente elegido, se actualiza su detalle.
  const elegido = estado.cliente && estado.clientes.find((c) => c.id === estado.cliente.id);
  if (elegido) verCliente(elegido, false);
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
      el("p", { class: "suave chico" },
        `${cliente.email} · cliente #${cliente.id} · registrado el ${fecha(cliente.creado_en, { dateStyle: "medium" })}`)),
    el("div", { class: "resumen-cliente" },
      el("div", {}, el("span", { class: "suave chico" }, "Órdenes"), el("strong", {}, String(cliente.num_ordenes))),
      el("div", {}, el("span", { class: "suave chico" }, "Total gastado"), el("strong", {}, dinero(cliente.total_gastado)))),
    ...(ordenes.length
      ? ordenes.map((o) => el("article", { class: "orden" },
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

$("#buscar").addEventListener("input", pintarClientes);
$("#recargar-historial").addEventListener("click", async (e) => {
  const boton = e.currentTarget;
  boton.disabled = true;
  try {
    await Promise.all([cargarCatalogo(), verificarServicios()]);
    await cargarClientes();
  } finally {
    boton.disabled = false;
  }
});

// ---------------------------------------------------------------- arranque

verificarServicios();
cargarCatalogo().then(cargarClientes);
