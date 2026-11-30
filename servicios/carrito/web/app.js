// --- Carrito ---

let cliente = 1; // cliente cuyo carrito se está mostrando

function mostrarCarrito({ articulos, ttl }) {
  const etiqueta = $("#ttl-carrito");
  etiqueta.hidden = ttl === null;
  if (ttl !== null) etiqueta.textContent = `Expira en ${duracion(ttl)}`;

  const lista = Object.entries(articulos);
  $("#articulos").replaceChildren(...lista.map(([id, cantidad]) => {
    const ruta = `carrito/${cliente}/${encodeURIComponent(id)}`;
    const campo = el("input", { type: "number", value: cantidad, "aria-label": "Cantidad", style: "width:80px" });
    return el("li", { class: "fila entre" },
      el("span", { class: "mono" }, id),
      el("span", { class: "fila" }, campo,
        boton("Cambiar", "ligero", async () =>
          mostrarCarrito(await api("PUT", ruta, { cantidad: Number(campo.value) }, "Cantidad modificada"))),
        boton("Quitar", "peligro", async () =>
          mostrarCarrito(await api("DELETE", ruta, null, "Producto eliminado del carrito")))));
  }));
  if (!lista.length) $("#articulos").append(el("li", { class: "suave" }, `El carrito del cliente ${cliente} está vacío.`));
  $("#acciones").replaceChildren(...(lista.length ? [botonConfirmar("Vaciar carrito", async () =>
    mostrarCarrito(await api("DELETE", `carrito/${cliente}`, null, "Carrito vaciado")))] : []));
}

async function cargarCarrito() {
  mostrarCarrito(await api("GET", `carrito/${cliente}`, null, `Carrito del cliente ${cliente}`));
}

const leerCliente = () => { cliente = Number($("#cliente").elements.cliente_id.value); };

alEnviar($("#cliente"), async () => { leerCliente(); await cargarCarrito(); });
alEnviar($("#agregar"), async (d) => {
  if (!$("#cliente").reportValidity()) return;
  leerCliente();
  mostrarCarrito(await api("POST", `carrito/${cliente}`,
    { producto_id: d.producto_id.trim(), cantidad: Number(d.cantidad) }, "Producto agregado"));
});

// --- Sesiones ---

async function consultarSesion(token, mensaje = "Sesión válida") {
  const zona = $("#sesion");
  let s;
  try {
    s = await api("GET", `sesiones/${encodeURIComponent(token)}`, null, mensaje);
  } catch (error) {
    zona.replaceChildren(el("p", { class: "suave espacio" }, error.message));
    throw error;
  }
  zona.replaceChildren(
    el("dl", {},
      el("dt", {}, "cliente"), el("dd", {}, s.cliente_id),
      el("dt", {}, "creada"), el("dd", {}, new Date(s.creada_en).toLocaleString("es-MX")),
      el("dt", {}, "expira en"), el("dd", {}, duracion(s.ttl)),
      el("dt", {}, "token"), el("dd", { class: "mono" }, token)),
    el("div", { class: "fila espacio" }, botonConfirmar("Cerrar sesión", async () => {
      await api("DELETE", `sesiones/${encodeURIComponent(token)}`, null, "Sesión cerrada");
      zona.replaceChildren(el("p", { class: "suave espacio" }, "Sesión cerrada. Consulta el token para comprobarlo."));
    })));
}

alEnviar($("#crear-sesion"), async (d) => {
  const { token } = await api("POST", "sesiones", { cliente_id: Number(d.cliente_id) });
  $("#consultar-sesion").elements.token.value = token;
  await consultarSesion(token, "Sesión creada");
});
alEnviar($("#consultar-sesion"), (d) => consultarSesion(d.token.trim()));

verEstado();
cargarCarrito().catch(() => {});
