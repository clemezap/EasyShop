// --- Clientes ---

function usarCliente(id) {
  for (const f of ["#consultar-cliente", "#compra", "#historial"]) $(f).elements.cliente_id.value = id;
}

async function consultarCliente(id, mensaje = "Cliente consultado") {
  $("#datos-cliente").replaceChildren();
  const c = await api("GET", `clientes/${id}`, null, mensaje);
  $("#datos-cliente").replaceChildren(el("dl", {},
    el("dt", {}, "id"), el("dd", {}, c.id),
    el("dt", {}, "nombre"), el("dd", {}, c.nombre),
    el("dt", {}, "correo"), el("dd", {}, c.email),
    el("dt", {}, "registro"), el("dd", {}, fecha(c.creado_en))));
}

alEnviar($("#registrar"), async (d) => {
  const { id } = await api("POST", "clientes", d);
  usarCliente(id);
  await consultarCliente(id, `Cliente registrado con el ID ${id}`);
});
alEnviar($("#consultar-cliente"), async (d) => {
  await consultarCliente(d.cliente_id);
  usarCliente(d.cliente_id);
});

// --- Inventario ---

$("#inventario").addEventListener("submit", (evento) => {
  evento.preventDefault();
  const f = evento.currentTarget;
  ejecutar(evento.submitter ?? f.querySelector("button"), async () => {
    const ruta = `inventario/${encodeURIComponent(f.elements.producto_id.value.trim())}`;
    const guardar = evento.submitter?.value !== "consultar";
    if (guardar && f.elements.stock.value === "") return avisar("Escribe las existencias", false);
    $("#datos-inventario").replaceChildren();
    const r = guardar
      ? await api("PUT", ruta, { stock: Number(f.elements.stock.value) }, "Existencias guardadas")
      : await api("GET", ruta, null, "Existencias consultadas");
    $("#datos-inventario").replaceChildren(el("dl", {},
      el("dt", {}, "producto"), el("dd", { class: "mono" }, r.producto_id),
      el("dt", {}, "existencias"), el("dd", { class: "precio num" }, r.stock)));
  });
});

// --- Compra ---

function renglon() {
  const campo = (texto, clase, extra) => el("label", {}, texto, el("input", { class: clase, required: "", ...extra }));
  const fila = el("div", { class: "fila", style: "align-items:flex-end;margin-bottom:12px" },
    campo("ID del producto", "producto", { list: "productos", maxlength: 24 }),
    campo("Cantidad", "cantidad", { type: "number", value: 1 }),
    campo("Precio unitario", "unitario", { type: "number", step: "0.01" }));
  fila.children[0].style.flex = "2 1 150px";
  fila.children[1].style.flex = "0 1 90px";
  fila.children[2].style.flex = "1 1 110px";
  if ($("#renglones").children.length) fila.append(boton("Quitar", "ligero", async () => { fila.remove(); sumar(); }));
  $("#renglones").append(fila);
}

const leerArticulos = () => [...$("#renglones").children].map((fila) => ({
  producto_id: fila.querySelector(".producto").value.trim(),
  cantidad: Number(fila.querySelector(".cantidad").value),
  precio_unitario: Number(fila.querySelector(".unitario").value),
}));

function sumar() {
  $("#total").textContent = dinero(leerArticulos().reduce((t, a) => t + a.cantidad * a.precio_unitario, 0));
}

$("#otro").addEventListener("click", () => { renglon(); sumar(); });
$("#compra").addEventListener("input", sumar);
alEnviar($("#compra"), async (d) => {
  const zona = $("#resultado");
  zona.replaceChildren();
  try {
    const o = await api("POST", "ordenes",
      { cliente_id: Number(d.cliente_id), articulos: leerArticulos() }, "Compra confirmada");
    zona.replaceChildren(el("p", { class: "espacio" }, `Orden ${o.orden_id} creada por ${dinero(o.total)}.`));
  } catch (error) {
    if (error.codigo) {
      zona.replaceChildren(el("p", { class: "espacio" }, `Compra rechazada: ${error.message}. No se guardó nada.`));
    }
    throw error;
  }
  $("#historial").elements.cliente_id.value = d.cliente_id;
  await cargarHistorial(d.cliente_id, "Compra confirmada");
});

// --- Historial ---

async function cargarHistorial(id, mensaje = "Historial consultado") {
  $("#ordenes").replaceChildren();
  const ordenes = await api("GET", `ordenes/cliente/${id}`, null, mensaje);
  $("#ordenes").replaceChildren(...ordenes.map((o) => el("li", {},
    el("div", { class: "fila entre" },
      el("strong", {}, `Orden ${o.orden_id}`), el("span", { class: "num" }, dinero(o.total))),
    el("p", { class: "suave chico" }, fecha(o.creada_en)),
    ...o.articulos.map((a) => el("p", { class: "chico" },
      `${a.cantidad} × ${dinero(a.precio_unitario)} `, el("span", { class: "mono suave" }, a.producto_id))))));
  if (!ordenes.length) $("#ordenes").append(el("li", { class: "suave" }, "El cliente no tiene compras."));
}

alEnviar($("#historial"), (d) => cargarHistorial(d.cliente_id));

renglon();
sumar();
verEstado();
