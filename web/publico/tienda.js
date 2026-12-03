// Tienda EasyShop (página del cliente).
// Catálogo -> /catalogo · Carrito y sesión -> /carrito · Cuentas y existencias -> /ordenes
"use strict";

const estado = {
  token: memoria.leer("easyshop.token"),
  cliente: null,        // { cliente_id, nombre }
  carrito: null,        // último resumen que devolvió el servicio de carrito
  categorias: [],       // [{ id, nombre }]
  ultimaOrden: null,    // para la página de confirmación
  mensajeEntrar: null,  // por qué se pidió iniciar sesión
  turno: 0,             // evita que una página lenta tape a la siguiente
};

const RANGOS = [
  ["", "500", "Hasta $500"],
  ["500", "1500", "$500 a $1,500"],
  ["1500", "5000", "$1,500 a $5,000"],
  ["5000", "10000", "$5,000 a $10,000"],
  ["10000", "", "Más de $10,000"],
];

const pagina = $("#pagina");
const nombreCategoria = (id) => estado.categorias.find((c) => c.id === id)?.nombre ?? id;

// ---------------------------------------------------------------- navegación

function rutaActual() {
  const [ruta, consulta = ""] = location.hash.replace(/^#/, "").split("?");
  return { ruta: ruta || "/", params: new URLSearchParams(consulta) };
}

const ir = (hash) => { location.hash = hash; };
const hashSeguro = (hash) => (hash && hash.startsWith("#/") ? hash : "#/");

function nuevoTurno() {
  estado.turno += 1;
  return estado.turno;
}

// Pinta la página solo si el usuario no se fue a otra mientras cargaba.
function pintar(turno, ...nodos) {
  if (turno !== estado.turno) return false;
  pagina.replaceChildren(...nodos.filter(Boolean));
  return true;
}

async function enrutar() {
  const { ruta, params } = rutaActual();
  ocultarAviso();
  pintarCuenta();
  pintarDepartamentos(params.get("categoria") ?? (ruta === "/" ? "" : null));
  window.scrollTo(0, 0);
  let m;
  if (ruta === "/") return mostrarInicio(params);
  if ((m = ruta.match(/^\/producto\/([A-Za-z0-9_-]+)$/))) return mostrarProducto(m[1]);
  if (ruta === "/carrito") return mostrarCarrito();
  if (ruta === "/entrar") return mostrarEntrar(params);
  if (ruta === "/registro") return mostrarRegistro(params);
  if (ruta === "/pedido") return mostrarPedido();
  ir("#/");
}

// ---------------------------------------------------------------- avisos

function mostrarAviso(mensaje) {
  const aviso = $("#aviso");
  aviso.replaceChildren(
    el("span", {}, mensaje),
    el("button", { type: "button", "aria-label": "Cerrar aviso", onclick: ocultarAviso }, "×"));
  aviso.hidden = false;
}

function ocultarAviso() {
  $("#aviso").hidden = true;
}

const cargando = () => el("div", { class: "cargando" }, el("div", { class: "giro", "aria-label": "Cargando" }));

function errorPagina(error, reintentar, titulo = "No pudimos cargar esta página") {
  return el("div", { class: "contenedor" }, el("div", { class: "caja error-pagina" },
    el("span", { class: "emoji" }, "🔌"),
    el("h1", {}, titulo),
    el("p", { class: "alerta error" }, error.message),
    reintentar && el("button", { type: "button", class: "boton amarillo", onclick: reintentar }, "Reintentar"),
    el("a", { href: "#/" }, "Volver al inicio")));
}

let relojNotificacion;
function notificar(producto, cantidad, articulo) {
  const caja = $("#notificacion");
  const excede = articulo && articulo.existencias !== null && articulo.cantidad > articulo.existencias;
  caja.replaceChildren(...[
    el("span", { class: "emoji" }, producto.imagen || EMOJI_POR_DEFECTO),
    el("span", { class: "bien" }, "✓ Agregado al carrito"),
    el("span", { class: "chico" }, `${cantidad} × ${producto.nombre}`),
    excede && el("span", { class: "atencion", style: "grid-column:1/-1" },
      `Solo hay ${articulo.existencias} en existencia y tienes ${articulo.cantidad} en el carrito.`),
    el("div", { class: "acciones" },
      el("a", { class: "boton amarillo", href: "#/carrito", onclick: () => { caja.hidden = true; } }, "Ir al carrito"),
      el("button", { type: "button", class: "boton", onclick: () => { caja.hidden = true; } }, "Seguir comprando")),
  ].filter(Boolean));
  caja.hidden = false;
  clearTimeout(relojNotificacion);
  relojNotificacion = setTimeout(() => { caja.hidden = true; }, 5000);
}

// ---------------------------------------------------------------- sesión

function guardarSesion(token, cliente) {
  estado.token = token;
  estado.cliente = cliente;
  memoria.guardar("easyshop.token", token);
  pintarCuenta();
}

function olvidarSesion() {
  estado.token = null;
  estado.cliente = null;
  estado.carrito = null;
  memoria.guardar("easyshop.token", null);
  pintarCuenta();
  pintarContador();
}

// Devuelve un mensaje si no se pudo comprobar la sesión (por ejemplo, el carrito no responde).
async function cargarSesion() {
  if (!estado.token) return null;
  try {
    const s = await api("GET", "/carrito/sesiones/actual", null, estado.token);
    estado.cliente = { cliente_id: s.cliente_id, nombre: s.nombre };
  } catch (error) {
    if (error.codigo === 401) olvidarSesion();
    else return `No se pudo comprobar tu sesión: ${error.message}`;
  }
  return null;
}

// Manda a iniciar sesión y, al terminar, regresa a donde estaba.
function pedirSesion(mensaje) {
  estado.mensajeEntrar = mensaje;
  ir(`#/entrar?volver=${encodeURIComponent(location.hash || "#/")}`);
}

// Llamada que requiere sesión: si expiró, se pide iniciar sesión de nuevo.
async function apiSesion(metodo, ruta, cuerpo = null) {
  try {
    return await api(metodo, ruta, cuerpo, estado.token);
  } catch (error) {
    if (error.codigo === 401) {
      olvidarSesion();
      pedirSesion("Tu sesión expiró. Vuelve a iniciar sesión.");
    }
    throw error;
  }
}

async function cerrarSesion() {
  try {
    await api("DELETE", "/carrito/sesiones/actual", null, estado.token);
  } catch { /* aunque falle, se olvida en este navegador */ }
  olvidarSesion();
  ir("#/");
}

async function cargarContador() {
  if (!estado.token) return pintarContador();
  try {
    estado.carrito = await api("GET", "/carrito/carrito", null, estado.token);
  } catch (error) {
    if (error.codigo === 401) olvidarSesion(); // el contador no es crítico: no se interrumpe al cliente
  }
  pintarContador();
}

// ---------------------------------------------------------------- encabezado

function pintarCuenta() {
  const zona = $("#cuenta");
  if (!estado.cliente) {
    const volver = location.hash.startsWith("#/entrar") || location.hash.startsWith("#/registro")
      ? "#/" : (location.hash || "#/");
    zona.replaceChildren(el("a", { class: "cuenta-enlace", href: `#/entrar?volver=${encodeURIComponent(volver)}` },
      el("small", {}, "Hola, identifícate"), el("strong", {}, "Cuenta")));
    return;
  }
  const primerNombre = estado.cliente.nombre.split(" ")[0] || "cliente";
  const menu = el("div", { class: "menu-cuenta", hidden: true },
    el("p", {}, `Sesión iniciada como ${estado.cliente.nombre}`),
    el("button", { type: "button", class: "boton amarillo ancho", onclick: cerrarSesion }, "Cerrar sesión"));
  const boton = el("button", {
    type: "button", class: "cuenta-enlace", "aria-expanded": "false", "aria-haspopup": "true",
    "aria-label": `Cuenta de ${estado.cliente.nombre}`,
    onclick: (e) => {
      e.stopPropagation();
      menu.hidden = !menu.hidden;
      boton.setAttribute("aria-expanded", String(!menu.hidden));
    },
  }, el("small", {}, `Hola, ${primerNombre}`), el("strong", {}, "Cuenta ▾"));
  zona.replaceChildren(boton, menu);
}

document.addEventListener("click", (e) => {
  const menu = $(".menu-cuenta");
  if (menu && !menu.hidden && !menu.contains(e.target)) menu.hidden = true;
});

function pintarContador() {
  $("#contador").textContent = estado.carrito?.cantidad_total ?? 0;
}

function pintarDepartamentos(activa) {
  $("#departamentos").replaceChildren(
    el("a", { href: "#/", class: activa === "" ? "activo" : null }, "☰ Todo"),
    ...estado.categorias.map((c) => el("a", {
      href: `#/?categoria=${c.id}`, class: activa === c.id ? "activo" : null,
    }, c.nombre)));
}

// ---------------------------------------------------------------- piezas comunes

function precio(n, clase = "") {
  const [entero, centavos] = Number(n).toFixed(2).split(".");
  return el("span", { class: `precio ${clase}`.trim(), "aria-label": dinero(n) },
    el("span", { class: "precio-signo" }, "$"),
    Number(entero).toLocaleString("es-MX"),
    el("span", { class: "precio-centavos" }, centavos));
}

// alClic: si se indica, el número de calificaciones es un botón (por ejemplo, para bajar a las opiniones)
function calificacion(c, alClic = null) {
  if (!c || !c.cantidad) return el("span", { class: "calificacion categoria-etiqueta" }, "Sin opiniones todavía");
  const texto = `${c.cantidad} ${c.cantidad === 1 ? "calificación" : "calificaciones"}`;
  return el("span", { class: "calificacion" },
    el("span", {}, c.promedio.toFixed(1)), estrellas(c.promedio),
    alClic ? el("button", { type: "button", class: "boton-enlace", style: "font-size:14px", onclick: alClic }, texto)
      : el("span", { style: "color:var(--enlace)" }, `(${c.cantidad})`));
}

// stock: número, o null si el servicio de órdenes no respondió
function existencia(stock, grande = false) {
  if (stock === null || stock === undefined) return null;
  if (stock <= 0) return el("span", { class: "existencia agotado" }, "Agotado");
  if (stock <= 3) {
    return el("span", { class: "existencia pocas" },
      stock === 1 ? "Solo queda 1 en existencia" : `Solo quedan ${stock} en existencia`);
  }
  return grande ? el("span", { class: "existencia disponible" }, "Disponible") : null;
}

async function existenciasDe(ids) {
  if (!ids.length) return {};
  try {
    const r = await api("GET", `/ordenes/inventario?ids=${ids.map(encodeURIComponent).join(",")}`);
    return r.existencias;
  } catch {
    return null; // sin datos de existencias: la tienda sigue funcionando
  }
}

async function agregarAlCarrito(producto, cantidad, boton) {
  if (!estado.token) {
    pedirSesion("Inicia sesión o crea una cuenta para agregar productos a tu carrito.");
    return false;
  }
  boton.disabled = true;
  try {
    estado.carrito = await apiSesion("POST", "/carrito/carrito", { producto_id: producto.id, cantidad });
    pintarContador();
    notificar(producto, cantidad, estado.carrito.articulos.find((a) => a.producto_id === producto.id));
    return true;
  } catch (error) {
    if (error.codigo !== 401) mostrarAviso(error.message);
    return false;
  } finally {
    boton.disabled = false;
  }
}

// ---------------------------------------------------------------- inicio

function enlaceFiltros(filtros) {
  const p = new URLSearchParams();
  for (const [clave, valor] of Object.entries(filtros)) if (valor) p.set(clave, valor);
  const consulta = p.toString();
  return consulta ? `#/?${consulta}` : "#/";
}

function panelFiltros(f) {
  const rango = el("form", { class: "rango-precio" },
    el("input", { name: "min", type: "number", min: 0, step: "any", placeholder: "Mín", value: f.min, "aria-label": "Precio mínimo" }),
    el("input", { name: "max", type: "number", min: 0, step: "any", placeholder: "Máx", value: f.max, "aria-label": "Precio máximo" }),
    el("button", { class: "boton" }, "Ir"));
  rango.addEventListener("submit", (e) => {
    e.preventDefault();
    ir(enlaceFiltros({ ...f, min: rango.elements.min.value, max: rango.elements.max.value }));
  });
  const hayFiltros = f.categoria || f.min || f.max;
  return el("aside", { class: "filtros", "aria-label": "Filtros" },
    el("section", {},
      el("h3", {}, "Departamento"),
      el("ul", {},
        el("li", {}, el("a", { href: enlaceFiltros({ ...f, categoria: "" }), class: f.categoria ? null : "activo" }, "Todos")),
        ...estado.categorias.map((c) => el("li", {}, el("a", {
          href: enlaceFiltros({ ...f, categoria: c.id }), class: f.categoria === c.id ? "activo" : null,
        }, c.nombre))))),
    el("section", {},
      el("h3", {}, "Precio"),
      el("ul", {}, ...RANGOS.map(([min, max, texto]) => el("li", {}, el("a", {
        href: enlaceFiltros({ ...f, min, max }), class: f.min === min && f.max === max ? "activo" : null,
      }, texto)))),
      rango),
    hayFiltros ? el("a", { href: "#/" }, "‹ Borrar filtros") : null);
}

function tarjetaProducto(p, stock) {
  const agotado = stock !== null && stock !== undefined && stock <= 0;
  const enlace = `#/producto/${p.id}`;
  const boton = el("button", { type: "button", class: "boton amarillo", disabled: agotado }, "Agregar al carrito");
  boton.addEventListener("click", () => agregarAlCarrito(p, 1, boton));
  return el("article", { class: "tarjeta-producto" },
    el("a", { class: "foto", href: enlace, "aria-label": p.nombre }, p.imagen || EMOJI_POR_DEFECTO),
    el("div", { class: "cuerpo" },
      el("span", { class: "categoria-etiqueta" }, nombreCategoria(p.categoria)),
      el("a", { class: "nombre", href: enlace }, p.nombre),
      calificacion(p.calificacion),
      precio(p.precio, "chico"),
      existencia(stock),
      boton));
}

async function mostrarInicio(params) {
  const turno = nuevoTurno();
  const f = { categoria: params.get("categoria") ?? "", min: params.get("min") ?? "", max: params.get("max") ?? "" };
  pagina.replaceChildren(cargando());

  const consulta = new URLSearchParams();
  if (f.categoria) consulta.set("categoria", f.categoria);
  if (f.min) consulta.set("precio_min", f.min);
  if (f.max) consulta.set("precio_max", f.max);
  let productos;
  try {
    productos = (await api("GET", `/catalogo/productos?${consulta}`)).datos;
  } catch (error) {
    return pintar(turno, errorPagina(error, () => mostrarInicio(params)));
  }
  const existencias = await existenciasDe(productos.map((p) => p.id));

  const partes = [];
  if (f.categoria) partes.push(` en `, el("strong", {}, `"${nombreCategoria(f.categoria)}"`));
  if (f.min || f.max) {
    const texto = f.min && f.max ? `${dinero(f.min)} a ${dinero(f.max)}`
      : f.min ? `desde ${dinero(f.min)}` : `hasta ${dinero(f.max)}`;
    partes.push(` · precio `, el("strong", {}, texto));
  }
  const total = `${productos.length} ${productos.length === 1 ? "resultado" : "resultados"}`;

  pintar(turno,
    el("div", { class: "resultados-encabezado" }, total, ...partes),
    el("div", { class: "contenedor" },
      existencias === null && el("div", { class: "alerta atencion" },
        "El servicio de órdenes no responde: por ahora no podemos mostrar las existencias."),
      el("div", { class: "resultados" },
        panelFiltros(f),
        productos.length
          ? el("section", { class: "cuadricula", "aria-label": "Productos" },
            ...productos.map((p) => tarjetaProducto(p, existencias ? (existencias[p.id] ?? 0) : null)))
          : el("div", { class: "caja sin-resultados" },
            el("span", { style: "font-size:48px" }, "🔎"),
            el("p", {}, "No hay productos con estos filtros."),
            el("a", { class: "boton", href: "#/" }, "Ver todo el catálogo")))));
}

// ---------------------------------------------------------------- producto

async function mostrarProducto(id, irAOpiniones = false) {
  const turno = nuevoTurno();
  pagina.replaceChildren(cargando());
  let p;
  try {
    p = (await api("GET", `/catalogo/productos/${encodeURIComponent(id)}`)).datos;
  } catch (error) {
    return pintar(turno, errorPagina(error, error.codigo === 404 ? null : () => mostrarProducto(id),
      error.codigo === 404 ? "Este producto no existe o ya no está a la venta" : undefined));
  }
  const existencias = await existenciasDe([id]);
  const stock = existencias ? (existencias[id] ?? 0) : null;
  const opiniones = el("section", { class: "opiniones", id: "opiniones" }, cargando());

  if (!pintar(turno, el("div", { class: "contenedor" }, fichaProducto(p, stock), opiniones))) return;
  cargarOpiniones(p, opiniones, turno, irAOpiniones);
}

function fichaProducto(p, stock) {
  const atributos = Object.entries(p.atributos ?? {});
  const maximo = stock === null ? 10 : Math.min(stock, 10);
  const cantidad = el("select", { class: "cantidad", id: "cantidad", disabled: stock !== null && stock <= 0 },
    ...Array.from({ length: Math.max(maximo, 1) }, (_, i) => el("option", { value: i + 1 }, String(i + 1))));
  const confirmacion = el("p", { class: "agregado", hidden: true }, "✓ Agregado al carrito");
  const agotado = stock !== null && stock <= 0;

  const agregar = el("button", { type: "button", class: "boton amarillo ancho", disabled: agotado }, "Agregar al carrito");
  agregar.addEventListener("click", async () => {
    confirmacion.hidden = !(await agregarAlCarrito(p, Number(cantidad.value), agregar));
  });
  const comprar = el("button", { type: "button", class: "boton naranja ancho", disabled: agotado }, "Comprar ahora");
  comprar.addEventListener("click", async () => {
    if (await agregarAlCarrito(p, Number(cantidad.value), comprar)) ir("#/carrito");
  });

  return el("div", {},
    el("nav", { class: "migas", "aria-label": "Ruta" },
      el("button", { type: "button", class: "boton-enlace", onclick: () => history.back() }, "‹ Volver"), "·",
      el("a", { href: `#/?categoria=${p.categoria}` }, nombreCategoria(p.categoria)), "›",
      el("span", {}, p.nombre)),
    el("div", { class: "ficha" },
      el("div", { class: "ficha-foto", role: "img", "aria-label": p.nombre }, p.imagen || EMOJI_POR_DEFECTO),
      el("div", { class: "ficha-info" },
        el("h1", {}, p.nombre),
        el("a", { href: `#/?categoria=${p.categoria}` }, `Visita la sección de ${nombreCategoria(p.categoria)}`),
        calificacion(p.calificacion, () => $("#opiniones")?.scrollIntoView()),
        el("hr"),
        precio(p.precio),
        el("hr"),
        p.descripcion && el("p", {}, p.descripcion),
        atributos.length > 0 && el("h2", {}, "Acerca de este artículo"),
        atributos.length > 0 && el("table", { class: "atributos" }, el("tbody", {},
          ...atributos.map(([k, v]) => el("tr", {}, el("th", { scope: "row" }, nombreAtributo(k)), el("td", {}, valorAtributo(v))))))),
      el("aside", { class: "compra", "aria-label": "Comprar" },
        precio(p.precio),
        existencia(stock, true) ?? el("span", { class: "categoria-etiqueta" }, "Existencias no disponibles por el momento"),
        !agotado && el("label", { class: "fila-cantidad" }, "Cantidad:", cantidad),
        agregar,
        comprar,
        confirmacion,
        el("hr"),
        el("span", { class: "vendido" }, "Vendido y enviado por EasyShop"))));
}

async function cargarOpiniones(p, zona, turno, irAOpiniones) {
  let lista;
  try {
    lista = await api("GET", `/catalogo/productos/${p.id}/resenas`);
  } catch (error) {
    zona.replaceChildren(el("p", { class: "alerta error" }, `No se pudieron cargar las opiniones: ${error.message}`));
    return;
  }
  if (turno !== estado.turno) return;

  const conteo = [5, 4, 3, 2, 1].map((n) => [n, lista.filter((r) => r.calificacion === n).length]);
  const promedio = lista.length ? lista.reduce((t, r) => t + r.calificacion, 0) / lista.length : 0;

  zona.replaceChildren(
    el("div", {},
      el("h2", {}, "Opiniones de clientes"),
      el("div", { class: "calificacion" }, estrellas(promedio, "grande"),
        el("strong", { style: "font-size:17px" }, lista.length ? `${promedio.toFixed(1)} de 5` : "Sin opiniones")),
      el("p", { class: "categoria-etiqueta", style: "margin-top:6px" },
        `${lista.length} ${lista.length === 1 ? "calificación" : "calificaciones"}`),
      el("div", { class: "histograma" }, ...conteo.map(([n, c]) => {
        const pct = lista.length ? Math.round((c / lista.length) * 100) : 0;
        return el("div", { class: "histograma-fila" },
          el("span", {}, `${n} ${n === 1 ? "estrella" : "estrellas"}`),
          el("span", { class: "histograma-barra" }, el("span", { style: `width:${pct}%` })),
          el("span", {}, `${pct}%`));
      })),
      formularioOpinion(p)),
    el("div", { class: "lista-opiniones" },
      lista.length
        ? lista.map((r) => el("article", { class: "opinion" },
          el("div", { class: "opinion-autor" },
            el("span", { class: "avatar", "aria-hidden": "true" }, (r.cliente_nombre || "?").charAt(0).toUpperCase()),
            el("strong", {}, r.cliente_nombre)),
          el("div", { class: "calificacion" }, estrellas(r.calificacion),
            el("strong", {}, ["", "Muy malo", "Malo", "Regular", "Bueno", "Excelente"][r.calificacion])),
          el("span", { class: "opinion-fecha" }, `Opinión del ${fecha(r.fecha, { dateStyle: "long" })}`),
          r.comentario && el("p", {}, r.comentario)))
        : el("p", { class: "categoria-etiqueta" }, "Todavía no hay opiniones. ¡Sé el primero en opinar!")));
  if (irAOpiniones) zona.scrollIntoView();
}

function formularioOpinion(p) {
  if (!estado.cliente) {
    return el("div", { class: "escribir" },
      el("h3", {}, "Opina sobre este producto"),
      el("p", {}, "Comparte tu opinión con otros clientes."),
      el("button", {
        type: "button", class: "boton ancho",
        onclick: () => pedirSesion("Inicia sesión para escribir una opinión."),
      }, "Inicia sesión para escribir una opinión"));
  }
  let elegida = 0;
  const botones = [1, 2, 3, 4, 5].map((n) => el("button", {
    type: "button", "aria-label": `${n} ${n === 1 ? "estrella" : "estrellas"}`,
    onclick: () => {
      elegida = n;
      botones.forEach((b, i) => b.classList.toggle("encendida", i < n));
    },
  }, "★"));
  const comentario = el("textarea", { name: "comentario", maxlength: 500, placeholder: "¿Qué te gustó o no te gustó?" });
  const error = el("p", { class: "alerta error", hidden: true });
  const enviar = el("button", { class: "boton amarillo" }, "Enviar opinión");
  const formulario = el("form", { class: "escribir" },
    el("h3", {}, "Escribe tu opinión"),
    el("fieldset", { class: "selector-estrellas" }, el("legend", {}, "Calificación general"), ...botones),
    el("label", {}, "Comentario", comentario),
    error,
    enviar);
  formulario.addEventListener("submit", async (e) => {
    e.preventDefault();
    error.hidden = true;
    if (!elegida) return mostrarError(error, "Elige de 1 a 5 estrellas.");
    enviar.disabled = true;
    try {
      await api("POST", `/catalogo/productos/${p.id}/resenas`, {
        cliente_id: estado.cliente.cliente_id,
        cliente_nombre: estado.cliente.nombre,
        calificacion: elegida,
        comentario: comentario.value.trim(),
      });
      mostrarProducto(p.id, true);
    } catch (err) {
      mostrarError(error, err.message);
      enviar.disabled = false;
    }
  });
  return formulario;
}

// ---------------------------------------------------------------- carrito

async function mostrarCarrito(mensajeError = null) {
  if (!estado.token) return pedirSesion("Inicia sesión para ver tu carrito.");
  const turno = nuevoTurno();
  pagina.replaceChildren(cargando());
  try {
    estado.carrito = await apiSesion("GET", "/carrito/carrito");
  } catch (error) {
    if (error.codigo === 401) return;
    return pintar(turno, errorPagina(error, () => mostrarCarrito()));
  }
  pintarContador();
  pintar(turno, vistaCarrito(estado.carrito, mensajeError));
}

// Ejecuta un cambio en el carrito y vuelve a pintar con el resumen que devuelve el servicio.
async function cambiarCarrito(metodo, ruta, cuerpo = null) {
  try {
    estado.carrito = await apiSesion(metodo, ruta, cuerpo);
    pintarContador();
    pagina.replaceChildren(vistaCarrito(estado.carrito));
  } catch (error) {
    if (error.codigo !== 401) mostrarAviso(error.message);
  }
}

function problemaArticulo(a) {
  if (a.en_catalogo === false) return "Este producto ya no está a la venta. Elimínalo para continuar.";
  if (a.existencias !== null && a.existencias <= 0) return "Agotado. Elimínalo para continuar.";
  if (a.existencias !== null && a.cantidad > a.existencias) {
    return a.existencias === 1 ? "Solo queda 1 en existencia." : `Solo quedan ${a.existencias} en existencia.`;
  }
  return null;
}

function renglonCarrito(a) {
  const ruta = `/carrito/carrito/${encodeURIComponent(a.producto_id)}`;
  const tope = Math.max(10, a.cantidad);
  const selector = el("select", { class: "cantidad", "aria-label": "Cantidad" },
    ...Array.from({ length: tope }, (_, i) => el("option", { value: i + 1 }, `Cant.: ${i + 1}`)));
  selector.value = String(a.cantidad);
  selector.addEventListener("change", () => cambiarCarrito("PUT", ruta, { cantidad: Number(selector.value) }));
  const problema = problemaArticulo(a);
  const enlace = `#/producto/${a.producto_id}`;
  return el("div", { class: "renglon-carrito" },
    el("a", { class: "foto", href: enlace, "aria-label": a.nombre ?? "Producto" }, a.imagen || EMOJI_POR_DEFECTO),
    el("div", { class: "detalle" },
      a.nombre ? el("a", { class: "nombre", href: enlace }, a.nombre)
        : el("span", { class: "nombre" }, a.en_catalogo === false ? "Producto no disponible" : "Producto"),
      problema ? el("span", { class: "existencia agotado" }, problema)
        : a.existencias !== null ? el("span", { class: "existencia", style: "color:var(--verde)" }, "Disponible") : null,
      a.precio !== null && el("span", { class: "categoria-etiqueta" }, `${dinero(a.precio)} c/u`),
      el("div", { class: "controles" },
        selector,
        el("span", { class: "separador" }),
        el("button", { type: "button", class: "boton-enlace", onclick: () => cambiarCarrito("DELETE", ruta) }, "Eliminar"))),
    el("div", { class: "precio-renglon" }, a.subtotal === null ? "—" : dinero(a.subtotal)));
}

function vistaCarrito(c, mensajeError = null) {
  const productos = `${c.cantidad_total} ${c.cantidad_total === 1 ? "producto" : "productos"}`;
  const avisos = c.avisos.map((a) => el("p", { class: "alerta atencion" }, a));
  const error = mensajeError && el("p", { class: "alerta error" }, `No se pudo confirmar la compra: ${mensajeError}`);

  if (!c.articulos.length) {
    return el("div", { class: "contenedor" }, error, ...avisos, el("div", { class: "caja vacio" },
      el("span", { class: "emoji" }, "🛒"),
      el("h1", { style: "font-size:24px;font-weight:700" }, "Tu carrito de EasyShop está vacío"),
      el("a", { class: "boton amarillo", href: "#/" }, "Seguir comprando")));
  }

  const conProblemas = c.articulos.some(problemaArticulo);
  const confirmar = el("button", { type: "button", class: "boton amarillo ancho", disabled: conProblemas }, "Confirmar compra");
  confirmar.addEventListener("click", () => confirmarCompra(confirmar));
  const expira = c.ttl === null ? null
    : el("p", { class: "categoria-etiqueta" }, `Tu carrito se guarda ${Math.max(1, Math.round(c.ttl / 3600))} h más sin cambios.`);

  return el("div", { class: "contenedor" }, error, ...avisos,
    el("div", { class: "carrito" },
      el("section", { class: "caja" },
        el("div", { class: "carrito-cabecera" }, el("h1", {}, "Carrito"), el("span", {}, "Precio")),
        ...c.articulos.map(renglonCarrito),
        el("p", { class: "subtotal" }, `Subtotal (${productos}): `, el("strong", {}, dinero(c.total)))),
      el("aside", { class: "caja resumen" },
        el("p", { class: "subtotal" }, `Subtotal (${productos}): `, el("strong", {}, dinero(c.total))),
        conProblemas && el("p", { class: "existencia agotado" }, "Corrige los productos marcados para continuar."),
        confirmar,
        expira,
        el("p", { class: "categoria-etiqueta" },
          "Al confirmar se crea tu orden, se descuenta el inventario y se vacía el carrito."))));
}

async function confirmarCompra(boton) {
  boton.disabled = true;
  boton.textContent = "Procesando tu compra…";
  try {
    estado.ultimaOrden = await apiSesion("POST", "/carrito/carrito/confirmar");
  } catch (error) {
    if (error.codigo === 401) return;
    // Se vuelve a cargar el carrito (las existencias pudieron cambiar) y se muestra el motivo.
    return mostrarCarrito(error.message);
  }
  estado.carrito = null;
  await cargarContador();
  ir("#/pedido");
}

function mostrarPedido() {
  nuevoTurno();
  const o = estado.ultimaOrden;
  if (!o) return ir("#/");
  pagina.replaceChildren(el("div", { class: "contenedor" }, el("div", { class: "caja pedido" },
    el("h1", {}, "✓ Pedido realizado, gracias."),
    el("p", {}, `Tu orden número `, el("strong", {}, `#${o.orden_id}`), ` quedó registrada el ${fecha(o.creada_en)}.`),
    o.aviso && el("p", { class: "alerta atencion" }, o.aviso),
    el("div", {}, ...o.articulos.map((a) => el("div", { class: "pedido-renglon" },
      el("span", { class: "emoji" }, a.imagen || EMOJI_POR_DEFECTO),
      el("span", {}, el("strong", {}, a.nombre), el("br"),
        el("span", { class: "categoria-etiqueta" }, `${a.cantidad} × ${dinero(a.precio_unitario)}`)),
      el("strong", {}, dinero(a.subtotal))))),
    el("p", { class: "subtotal" }, "Total del pedido: ", el("strong", {}, dinero(o.total))),
    el("a", { class: "boton amarillo", href: "#/", style: "justify-self:start" }, "Seguir comprando"))));
}

// ---------------------------------------------------------------- acceso

function mostrarError(nodo, mensaje) {
  nodo.textContent = mensaje;
  nodo.hidden = false;
  nodo.scrollIntoView({ block: "center", behavior: "smooth" });
}

function campo(etiqueta, atributos, pista = null) {
  return el("label", {}, etiqueta, el("input", atributos), pista && el("span", { class: "pista" }, pista));
}

function marcoAcceso(...contenido) {
  return el("div", { class: "contenedor" }, el("div", { class: "acceso" },
    el("a", { class: "logo", href: "#/" }, "easy", el("span", {}, "shop"), el("small", {}, ".mx")),
    ...contenido));
}

async function terminarAcceso(email, password, volver) {
  const s = await api("POST", "/carrito/sesiones", { email, password });
  guardarSesion(s.token, { cliente_id: s.cliente_id, nombre: s.nombre });
  estado.mensajeEntrar = null;
  await cargarContador();
  ir(volver);
}

function mostrarEntrar(params) {
  nuevoTurno();
  const volver = hashSeguro(params.get("volver"));
  if (estado.cliente) return ir(volver);

  const error = el("p", { class: "alerta error", hidden: true });
  const boton = el("button", { class: "boton amarillo ancho" }, "Continuar");
  const formulario = el("form", { class: "caja" },
    el("h1", {}, "Iniciar sesión"),
    estado.mensajeEntrar && el("p", { class: "alerta info" }, estado.mensajeEntrar),
    error,
    campo("Correo electrónico", { name: "email", type: "email", required: true, autocomplete: "email" }),
    campo("Contraseña", { name: "password", type: "password", required: true, autocomplete: "current-password" }),
    boton,
    el("p", { class: "legal" }, "Tu sesión dura 30 minutos sin actividad."));
  formulario.addEventListener("submit", async (e) => {
    e.preventDefault();
    error.hidden = true;
    boton.disabled = true;
    try {
      await terminarAcceso(formulario.elements.email.value, formulario.elements.password.value, volver);
    } catch (err) {
      mostrarError(error, err.message);
      boton.disabled = false;
    }
  });
  pagina.replaceChildren(marcoAcceso(
    formulario,
    el("div", { class: "divisor" }, "¿Eres nuevo en EasyShop?"),
    el("a", { class: "boton ancho", href: `#/registro?volver=${encodeURIComponent(volver)}` }, "Crea tu cuenta de EasyShop")));
  formulario.elements.email.focus();
}

function mostrarRegistro(params) {
  nuevoTurno();
  const volver = hashSeguro(params.get("volver"));
  if (estado.cliente) return ir(volver);

  const error = el("p", { class: "alerta error", hidden: true });
  const boton = el("button", { class: "boton amarillo ancho" }, "Crear tu cuenta de EasyShop");
  const formulario = el("form", { class: "caja" },
    el("h1", {}, "Crear cuenta"),
    error,
    campo("Tu nombre", { name: "nombre", required: true, maxlength: 100, autocomplete: "name", placeholder: "Nombre y apellido" }),
    campo("Correo electrónico", { name: "email", type: "email", required: true, maxlength: 150, autocomplete: "email" }),
    campo("Contraseña", { name: "password", type: "password", required: true, minlength: 6, maxlength: 100, autocomplete: "new-password", placeholder: "Al menos 6 caracteres" },
      "ⓘ Las contraseñas deben tener al menos seis caracteres."),
    campo("Vuelve a escribir la contraseña", { name: "repetir", type: "password", required: true, autocomplete: "new-password" }),
    boton);
  formulario.addEventListener("submit", async (e) => {
    e.preventDefault();
    const d = Object.fromEntries(new FormData(formulario));
    error.hidden = true;
    if (d.password !== d.repetir) return mostrarError(error, "Las contraseñas no coinciden.");
    boton.disabled = true;
    try {
      // La cuenta la guarda el servicio de órdenes (PostgreSQL); la sesión, el de carrito (Redis).
      await api("POST", "/ordenes/clientes", { nombre: d.nombre.trim(), email: d.email, password: d.password });
      await terminarAcceso(d.email, d.password, volver);
    } catch (err) {
      mostrarError(error, err.message);
      boton.disabled = false;
    }
  });
  pagina.replaceChildren(marcoAcceso(
    formulario,
    el("div", { class: "divisor" }, "¿Ya tienes una cuenta?"),
    el("a", { class: "boton ancho", href: `#/entrar?volver=${encodeURIComponent(volver)}` }, "Iniciar sesión")));
  formulario.elements.nombre.focus();
}

// ---------------------------------------------------------------- arranque

async function iniciar() {
  pagina.replaceChildren(cargando());
  try {
    estado.categorias = await api("GET", "/catalogo/categorias");
  } catch {
    estado.categorias = []; // la página de inicio mostrará el error del catálogo
  }
  const problemaSesion = await cargarSesion();
  await cargarContador();
  window.addEventListener("hashchange", enrutar);
  enrutar();
  if (problemaSesion) mostrarAviso(problemaSesion);
}

iniciar();
