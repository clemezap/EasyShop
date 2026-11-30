const panel = $("#panel");
let seleccionado = null;

// --- Atributos variables: una línea por atributo, "nombre: valor" ---

function leerValor(texto) {
  try { return JSON.parse(texto); } catch { return texto; }
}

function escribirValor(valor) {
  // Un texto que parece número se guarda entre comillas para conservar su tipo.
  return typeof valor === "string" && typeof leerValor(valor) === "string" ? valor : JSON.stringify(valor);
}

function leerAtributos(texto) {
  const atributos = {};
  for (const linea of texto.split("\n").map((l) => l.trim()).filter(Boolean)) {
    const corte = linea.indexOf(":");
    if (corte < 1) {
      avisar(`Atributo sin valor: "${linea}". Escribe nombre: valor`, false);
      throw new Error("atributo no válido");
    }
    atributos[linea.slice(0, corte).trim()] = leerValor(linea.slice(corte + 1).trim());
  }
  return atributos;
}

const escribirAtributos = (atributos) =>
  Object.entries(atributos).map(([k, v]) => `${k}: ${escribirValor(v)}`).join("\n");

function mostrarOrigen(etiqueta, { origen, ms }) {
  etiqueta.textContent = `${origen === "cache" ? "Caché (Redis)" : "MongoDB"} · ${ms} ms`;
  etiqueta.className = `etiqueta ${origen}`;
}

// --- Lista ---

async function cargarLista(mensaje = "Catálogo cargado") {
  const filtros = new URLSearchParams();
  for (const [clave, valor] of new FormData($("#filtros"))) if (valor !== "") filtros.set(clave, valor);
  const consulta = filtros.toString();
  const r = await api("GET", consulta ? `productos?${consulta}` : "productos", null, mensaje);
  mostrarOrigen($("#origen-lista"), r);
  $("#lista").replaceChildren(...r.datos.map((p) => {
    const renglon = boton("", "renglon", () => verDetalle(p.id));
    renglon.dataset.id = p.id;
    renglon.append(
      el("span", {}, p.nombre, el("small", {}, p.categoria)),
      el("span", { class: "num" }, dinero(p.precio)));
    return el("li", { class: "elegible" }, renglon);
  }));
  if (!r.datos.length) $("#lista").append(el("li", { class: "suave" }, "No hay productos con estos filtros."));
  marcar();
}

function marcar() {
  document.querySelectorAll(".renglon").forEach((r) => r.classList.toggle("activo", r.dataset.id === seleccionado));
}

// --- Detalle y reseñas ---

async function verDetalle(id, mensaje = "Producto consultado") {
  seleccionado = id;
  marcar();
  const r = await api("GET", `productos/${id}`, null, mensaje);
  if (seleccionado !== id) return; // se eligió otro mientras cargaba
  const p = r.datos;
  const origen = el("span");
  mostrarOrigen(origen, r);

  const lista = el("ul", { class: "lista" });
  const formulario = el("form", { class: "linea espacio" },
    el("label", {}, "Cliente", el("input", { name: "cliente_id", type: "number", value: 1, required: "" })),
    el("label", {}, "Calificación", el("input", { name: "calificacion", type: "number", value: 5, required: "" })),
    el("label", { style: "flex-basis:100%" }, "Comentario", el("input", { name: "comentario" })),
    el("button", {}, "Publicar reseña"));
  alEnviar(formulario, async (d) => {
    await api("POST", `productos/${id}/resenas`, {
      cliente_id: Number(d.cliente_id), calificacion: Number(d.calificacion), comentario: d.comentario,
    });
    formulario.elements.comentario.value = "";
    await cargarResenas(id, lista, "Reseña registrada");
  });

  panel.replaceChildren(
    el("div", { class: "fila entre" }, el("h2", {}, p.nombre), origen),
    el("p", { class: "precio num espacio" }, dinero(p.precio)),
    el("p", { class: "suave" }, p.descripcion || "Sin descripción"),
    el("dl", {},
      el("dt", {}, "categoría"), el("dd", {}, p.categoria),
      ...Object.entries(p.atributos).flatMap(([k, v]) => [
        el("dt", {}, k), el("dd", {}, typeof v === "string" ? v : JSON.stringify(v))]),
      el("dt", {}, "id"), el("dd", { class: "mono" }, p.id),
      el("dt", {}, "expira en"), el("dd", {}, r.ttl === null ? "no está en caché" : duracion(r.ttl))),
    el("div", { class: "fila espacio" },
      boton("Consultar de nuevo", "ligero", () => verDetalle(id)),
      boton("Editar", "ligero", async () => editar(p)),
      botonConfirmar("Eliminar", () => eliminar(id))),
    el("div", { class: "separado" }, el("h2", {}, "Reseñas"), formulario, lista));
  await cargarResenas(id, lista, mensaje);
}

async function cargarResenas(id, lista, mensaje) {
  const resenas = await api("GET", `productos/${id}/resenas`, null, mensaje);
  lista.replaceChildren(...resenas.map((r) => el("li", {},
    el("div", { class: "fila entre" },
      el("strong", {}, `${r.calificacion} de 5`),
      el("span", { class: "suave chico" }, `Cliente ${r.cliente_id} · ${fecha(r.fecha)}`)),
    r.comentario ? el("p", {}, r.comentario) : null)));
  if (!resenas.length) lista.append(el("li", { class: "suave" }, "Todavía no hay reseñas."));
}

async function eliminar(id) {
  await api("DELETE", `productos/${id}`);
  seleccionado = null;
  panel.replaceChildren(el("p", { class: "suave" }, "Producto eliminado junto con sus reseñas."));
  await cargarLista("Producto eliminado");
}

// --- Crear y editar ---

function editar(p) {
  const formulario = el("form", { class: "espacio" },
    el("label", {}, "Nombre", el("input", { name: "nombre", value: p?.nombre ?? "" })),
    el("label", {}, "Categoría", el("input", { name: "categoria", list: "categorias", value: p?.categoria ?? "" })),
    el("label", {}, "Precio", el("input", { name: "precio", type: "number", step: "any", required: "", value: p?.precio ?? "" })),
    el("label", {}, "Descripción", el("input", { name: "descripcion", value: p?.descripcion ?? "" })),
    el("label", {}, "Atributos, uno por línea (nombre: valor)",
      el("textarea", { name: "atributos", rows: 4, placeholder: "talla: M\ncolor: azul" },
        p ? escribirAtributos(p.atributos) : "")),
    el("div", { class: "fila" }, el("button", {}, p ? "Guardar cambios" : "Crear producto"),
      boton("Cancelar", "ligero", async () => {
        if (p) return verDetalle(p.id);
        panel.replaceChildren(el("p", { class: "suave" }, "Elige un producto para ver su detalle o crea uno nuevo."));
      })));
  alEnviar(formulario, async (d) => {
    const datos = { ...d, precio: Number(d.precio), atributos: leerAtributos(d.atributos) };
    const mensaje = p ? "Producto actualizado: se invalidó su caché" : "Producto creado";
    const { id } = p
      ? await api("PUT", `productos/${p.id}`, datos)
      : await api("POST", "productos", datos);
    await cargarLista(mensaje);
    await verDetalle(id, mensaje);
  });
  panel.replaceChildren(el("h2", {}, p ? "Editar producto" : "Nuevo producto"), formulario);
}

$("#nuevo").addEventListener("click", () => { seleccionado = null; marcar(); editar(null); });
alEnviar($("#filtros"), () => cargarLista());
verEstado();
cargarLista().catch(() => {});
