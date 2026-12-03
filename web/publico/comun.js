// Funciones compartidas por la tienda y la página del administrador.
"use strict";

const $ = (selector, raiz = document) => raiz.querySelector(selector);

// Crea un elemento. El texto siempre se inserta como texto, nunca como HTML.
function el(etiqueta, atributos = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  for (const [clave, valor] of Object.entries(atributos)) {
    if (valor === null || valor === undefined || valor === false) continue;
    if (clave.startsWith("on")) nodo.addEventListener(clave.slice(2), valor);
    else if (clave === "value") nodo.value = valor;
    else nodo.setAttribute(clave, valor === true ? "" : valor);
  }
  nodo.append(...hijos.flat().filter((h) => h !== null && h !== undefined && h !== false));
  return nodo;
}

const dinero = (n) => Number(n).toLocaleString("es-MX", { style: "currency", currency: "MXN" });

// Las fechas de PostgreSQL llegan sin zona horaria (UTC); las de MongoDB, con zona.
function fecha(iso, opciones = { dateStyle: "medium", timeStyle: "short" }) {
  if (!iso) return "—";
  const conZona = /([zZ]|[+-]\d\d:\d\d)$/.test(iso) ? iso : `${iso}Z`;
  return new Date(conZona).toLocaleString("es-MX", opciones);
}

class ErrorApi extends Error {
  constructor(mensaje, codigo = 0) {
    super(mensaje);
    this.codigo = codigo; // 0 = no hubo respuesta
  }
}

// Llama a un servicio a través del servidor web (/catalogo, /carrito, /ordenes).
// Si el servicio falla o tarda, lanza ErrorApi con un mensaje para mostrar.
async function api(metodo, ruta, cuerpo = null, token = null, limiteMs = 15000) {
  const control = new AbortController();
  const reloj = setTimeout(() => control.abort(), limiteMs);
  const encabezados = {};
  if (cuerpo !== null) encabezados["Content-Type"] = "application/json";
  if (token) encabezados.Authorization = `Bearer ${token}`;
  let respuesta;
  try {
    respuesta = await fetch(ruta, {
      method: metodo,
      headers: encabezados,
      body: cuerpo === null ? undefined : JSON.stringify(cuerpo),
      signal: control.signal,
    });
  } catch (error) {
    throw new ErrorApi(error.name === "AbortError"
      ? "El servidor tardó demasiado en responder. Intenta de nuevo."
      : "No se pudo conectar con EasyShop. Revisa que el servidor esté encendido.");
  } finally {
    clearTimeout(reloj);
  }
  const datos = respuesta.status === 204 ? null : await respuesta.json().catch(() => null);
  if (!respuesta.ok) {
    throw new ErrorApi(datos?.detail ?? `Error ${respuesta.status} del servidor`, respuesta.status);
  }
  return datos;
}

// Estrellas de calificación (0 a 5), con relleno parcial.
function estrellas(promedio, clase = "") {
  const valor = Math.max(0, Math.min(5, Number(promedio) || 0));
  return el("span", {
    class: `estrellas ${clase}`.trim(),
    role: "img",
    "aria-label": `${valor.toFixed(1)} de 5 estrellas`,
    style: `--relleno:${(valor / 5) * 100}%`,
  });
}

const EMOJI_POR_DEFECTO = "📦";

// Lectura y escritura segura de localStorage (puede no estar disponible).
const memoria = {
  leer(clave) {
    try { return localStorage.getItem(clave); } catch { return null; }
  },
  guardar(clave, valor) {
    try {
      if (valor === null) localStorage.removeItem(clave);
      else localStorage.setItem(clave, valor);
    } catch { /* sin almacenamiento: la sesión dura lo que la pestaña */ }
  },
};

// "capacidad_litros" -> "Capacidad litros"; true -> "Sí"
const nombreAtributo = (clave) => {
  const texto = clave.replaceAll("_", " ");
  return texto.charAt(0).toUpperCase() + texto.slice(1);
};
const valorAtributo = (v) => (v === true ? "Sí" : v === false ? "No" : String(v));
