// Funciones comunes de la interfaz (misma copia en cada módulo)
const $ = (selector) => document.querySelector(selector);

// Crea un elemento. El texto siempre se inserta como texto, nunca como HTML.
function el(etiqueta, atributos = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  for (const [clave, valor] of Object.entries(atributos)) {
    if (clave.startsWith("on")) nodo.addEventListener(clave.slice(2), valor);
    else if (valor !== null && valor !== undefined) nodo.setAttribute(clave, valor);
  }
  nodo.append(...hijos.filter((h) => h !== null && h !== undefined));
  return nodo;
}

const dinero = (n) => Number(n).toLocaleString("es-MX", { style: "currency", currency: "MXN" });
const fecha = (iso) => new Date(iso.endsWith("Z") ? iso : iso + "Z").toLocaleString("es-MX");

function duracion(segundos) {
  if (segundos === null) return "sin expiración";
  const h = Math.floor(segundos / 3600), m = Math.floor((segundos % 3600) / 60), s = segundos % 60;
  return [h && `${h} h`, m && `${m} min`, `${s} s`].filter(Boolean).join(" ");
}

function avisar(mensaje, bien = true) {
  $("#mensaje").textContent = mensaje;
  $("#mensaje").className = bien ? "bien" : "mal";
}

// Llama a la API y muestra el resultado en la barra inferior.
async function api(metodo, ruta, cuerpo, mensaje = "Listo") {
  const inicio = performance.now();
  let respuesta;
  try {
    respuesta = await fetch(ruta, {
      method: metodo,
      // globalThis.encabezados permite que un módulo agregue, por ejemplo, el token de sesión.
      headers: { ...(cuerpo ? { "Content-Type": "application/json" } : {}), ...globalThis.encabezados },
      body: cuerpo ? JSON.stringify(cuerpo) : undefined,
    });
  } catch {
    $("#tecnico").textContent = `${metodo} /${ruta}`;
    avisar("El servicio no responde. ¿Está ejecutándose api.py?", false);
    throw new Error("sin respuesta");
  }
  const ms = Math.round(performance.now() - inicio);
  $("#tecnico").textContent = `${metodo} /${decodeURIComponent(ruta)} · ${respuesta.status} · ${ms} ms`;
  const datos = respuesta.status === 204 ? null : await respuesta.json().catch(() => null);
  if (!respuesta.ok) {
    avisar(datos?.detail ?? "Error interno del servicio", false);
    const error = new Error(datos?.detail);
    error.codigo = respuesta.status;
    throw error;
  }
  avisar(mensaje);
  return datos;
}

// Ejecuta una acción con el botón deshabilitado; api() ya mostró el error si lo hubo.
async function ejecutar(boton, accion) {
  boton.disabled = true;
  try {
    await accion();
  } catch (error) {
    console.warn(error.message);
  } finally {
    boton.disabled = false;
  }
}

function alEnviar(formulario, accion) {
  formulario.addEventListener("submit", (evento) => {
    evento.preventDefault();
    const datos = Object.fromEntries(new FormData(formulario));
    ejecutar(evento.submitter ?? formulario.querySelector("button"), () => accion(datos));
  });
}

function boton(texto, clase, accion) {
  return el("button", { type: "button", class: clase, onclick: (e) => ejecutar(e.currentTarget, accion) }, texto);
}

// Botón que pide un segundo clic antes de ejecutar.
function botonConfirmar(texto, accion) {
  const b = el("button", { type: "button", class: "peligro" }, texto);
  let armado = false;
  b.addEventListener("click", () => {
    if (armado) return ejecutar(b, accion);
    armado = true;
    b.textContent = "¿Confirmar?";
    setTimeout(() => { armado = false; b.textContent = texto; }, 3000);
  });
  return b;
}

// Estado del servicio en el encabezado.
async function verEstado() {
  const zona = $("#estado");
  let estado;
  try {
    estado = await (await fetch("health")).json();
  } catch {
    estado = { estado: "no disponible" };
  }
  const bases = Object.entries(estado).filter(([, v]) => typeof v === "boolean");
  zona.replaceChildren(
    ...(bases.length ? bases : [["servicio", false]]).map(([nombre, ok]) =>
      el("span", { class: "chico" }, el("i", { class: `punto ${ok ? "ok" : "mal"}` }), nombre)),
    el("span", { class: "etiqueta" }, estado.estado),
    boton("Verificar", "ligero", verEstado),
  );
}
