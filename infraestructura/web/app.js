const NOMBRES = { catalogo: "Catálogo", carrito: "Carrito", ordenes: "Órdenes e inventario" };
const CLASES = { ok: "ok", degradado: "degradado" };

async function verificar() {
  const servicios = await api("GET", "estado", null, "Verificación terminada");
  $("#servicios").replaceChildren(...servicios.map((s) => el("li", { class: "fila entre" },
    el("span", {}, el("i", { class: `punto ${CLASES[s.estado] ?? "mal"}` }), NOMBRES[s.servicio]),
    el("span", { class: "fila" },
      ...Object.entries(s).filter(([, v]) => typeof v === "boolean").map(([base, ok]) =>
        el("span", { class: "chico suave" }, `${base}: ${ok ? "responde" : "no responde"}`)),
      el("span", { class: "etiqueta" }, s.estado)))));
}

const actualizar = boton("Verificar", "ligero", verificar);
$("#accion").append(actualizar);
actualizar.click();
