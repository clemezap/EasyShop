// --- Sesión: el token viaja en el encabezado Authorization ---

let token = null;

function usarToken(nuevo) {
  token = nuevo;
  globalThis.encabezados = token ? { Authorization: `Bearer ${token}` } : {};
}

async function verSesion(mensaje = "Sesión válida") {
  const s = await api("GET", "sesiones/actual", null, mensaje);
  $("#sesion").replaceChildren(
    el("dl", {},
      el("dt", {}, "cliente"), el("dd", {}, `${s.nombre} (ID ${s.cliente_id})`),
      el("dt", {}, "creada"), el("dd", {}, new Date(s.creada_en).toLocaleString("es-MX")),
      el("dt", {}, "expira en"), el("dd", {}, duracion(s.ttl)),
      el("dt", {}, "token"), el("dd", { class: "mono" }, token)),
    el("div", { class: "fila espacio" },
      boton("Consultar", "ligero", () => verSesion()),
      botonConfirmar("Cerrar sesión", async () => {
        await api("DELETE", "sesiones/actual", null, "Sesión cerrada");
        usarToken(null);
        $("#sesion").replaceChildren(el("p", { class: "suave espacio" }, "Sesión cerrada."));
        mostrarCarrito(null);
      })));
}

alEnviar($("#entrar"), async (d) => {
  const s = await api("POST", "sesiones", d, "Sesión iniciada");
  usarToken(s.token);
  await verSesion("Sesión iniciada");
  await cargarCarrito();
});

// --- Carrito ---

function mostrarCarrito(c) {
  const etiqueta = $("#ttl-carrito");
  etiqueta.hidden = !c || c.ttl === null;
  if (c && c.ttl !== null) etiqueta.textContent = `Expira en ${duracion(c.ttl)}`;
  $("#acciones").replaceChildren();
  if (!c) {
    $("#articulos").replaceChildren(el("li", { class: "suave" }, "Inicia sesión para ver tu carrito."));
    return;
  }

  $("#articulos").replaceChildren(...c.articulos.map((a) => {
    const ruta = `carrito/${encodeURIComponent(a.producto_id)}`;
    const campo = el("input", { type: "number", value: a.cantidad, "aria-label": "Cantidad", style: "width:80px" });
    return el("li", { class: "fila entre" },
      el("span", {}, `${a.imagen ?? ""} ${a.nombre ?? "Producto no disponible"}`,
        el("small", { class: "mono suave", style: "display:block" }, a.producto_id)),
      el("span", { class: "fila" },
        el("span", { class: "num" }, a.subtotal === null ? "—" : dinero(a.subtotal)),
        campo,
        boton("Cambiar", "ligero", async () =>
          mostrarCarrito(await api("PUT", ruta, { cantidad: Number(campo.value) }, "Cantidad modificada"))),
        boton("Quitar", "peligro", async () =>
          mostrarCarrito(await api("DELETE", ruta, null, "Producto eliminado del carrito")))));
  }));
  if (!c.articulos.length) $("#articulos").append(el("li", { class: "suave" }, "El carrito está vacío."));
  for (const aviso of c.avisos) $("#articulos").append(el("li", { class: "chico" }, aviso));
  if (c.articulos.length) {
    $("#acciones").append(
      el("span", { class: "precio num" }, dinero(c.total)),
      boton("Confirmar compra", "", confirmar),
      botonConfirmar("Vaciar carrito", async () =>
        mostrarCarrito(await api("DELETE", "carrito", null, "Carrito vaciado"))));
  }
}

async function cargarCarrito() {
  mostrarCarrito(await api("GET", "carrito", null, "Carrito consultado"));
}

async function confirmar() {
  const zona = $("#resultado");
  zona.replaceChildren();
  try {
    const o = await api("POST", "carrito/confirmar", null, "Compra confirmada");
    zona.replaceChildren(el("p", { class: "espacio" }, `Orden ${o.orden_id} creada por ${dinero(o.total)}.`));
  } catch (error) {
    if (error.codigo) zona.replaceChildren(el("p", { class: "espacio" }, `Compra rechazada: ${error.message}`));
    throw error;
  }
  await cargarCarrito();
}

alEnviar($("#agregar"), async (d) => {
  if (!token) return avisar("Primero inicia sesión", false);
  mostrarCarrito(await api("POST", "carrito",
    { producto_id: d.producto_id.trim(), cantidad: Number(d.cantidad) }, "Producto agregado"));
});

usarToken(null);
mostrarCarrito(null);
verEstado();
