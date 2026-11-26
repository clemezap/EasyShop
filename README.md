# EasyShop

## Objetivo 

Diseñar, implementar y desplegar en AWS una versión mejorada de la tienda departamental, dividida en servicios independientes, en la que cada tipo de base de datos (relacional, de documentos y clave-valor) resuelva el problema para el que es más adecuado. El proyecto integra lo visto en el curso: gestores en la nube, creación, manipulación y administración de bases de datos, validación de esquema, caché, seguridad y despliegue.

## Descripción

1. Servicio de catálogo
- Base de datos de documentos (MongoDB): productos con atributos  variables según su tipo (por ejemplo, un refrigerador y una camisa no comparten campos) y reseñas.
- Validación con $jsonSchema en al menos dos colecciones e índices que respalden las consultas.
- Caché con el patrón cache-aside en Redis, con TTL e invalidación cuando un producto se actualiza.
2. Servicio de carrito
- Base de datos clave-valor (Redis): carrito de compra y sesiones de usuario, con expiración.
3. Servicio de órdenes e inventario
- Base de datos relacional (RDS PostgreSQL o MySQL)
- Al confirmar una compra se registra la orden y se descuenta el inventario dentro de una transacción. Si no hay existencias, la compra debe rechazarse sin dejar datos a medias.

## Reglas de Arquitectura
- Cada servicio es dueño de su base de datos. Un servicio no consulta directamente la base de datos de otro; se comunican por su API.
- Cada servicio debe tener un endpoint de verificación de estado (health check).
- Si un servicio falla (por ejemplo, Redis o el catálogo), el sistema debe responder con un error controlado y no quedarse colgado.

## Requerimientos de Infraestructura
- Aplicación desplegada en AWS, cada servicio estar desplegado en instancias EC2 (la más pequeña)
- VPC con subredes pública y privada, o en su defecto Security Groups que expongan únicamente el puerto de la API pública. Las bases de datos no deben ser accesibles desde internet.
- Acceso administrativo mediante bastión y túnel SSH, o acceso restringido a su IP.
- RDS es opcional; MongoDB, Redis y el servicio relacional pueden correr en EC2

## Funcionalidades Mínimas
- Listar el catálogo, consultar el detalle de un producto y filtrar por categoría y precio.
- Registrar y consultar reseñas de un producto.
- Agregar, modificar y eliminar productos del carrito.
- Confirmar la compra: crea la orden, descuenta el inventario y vacía el carrito.
- Consultar el historial de compras de un cliente.
- API probada con Swagger/Postman o una interfaz mínima.

## Extras Opcionales
- Recomendaciones simples de productos ("quienes compraron esto también compraron").
- Uso de ElastiCache, DocumentDB o DynamoDB. Es su responsabilidad vigilar los costos.

## Pruebas y Mediciones

1. Prueba de rendimiento: comparar el tiempo de respuesta del catálogo con y sin caché (por ejemplo, 100 peticiones al mismo endpoint, con una herramienta como k6, JMeter, Locust o un script), con tabla o gráfica y conclusiones.
2. Prueba de fallos: apagar un contenedor (por ejemplo Redis) y documentar cómo responde el sistema y cómo se recupera.
3. Prueba de concurrencia: dos compras simultáneas del último artículo en existencia; documentar el resultado y por qué el inventario no queda en negativo.

## Organización del Equipo

Cada integrante es responsable de un módulo y debe tener commits propios en el repositorio.

1. Infraestructura, seguridad y despliegue.
2. Capa relacional: modelo, transacción de compra y servicio de órdenes e inventario.
3. Capa de documentos: modelo documental, validación, índices y servicio de catálogo.
4. Capa de caché: Redis, cache-aside, TTL, invalidación, carrito y medición de tiempos.
5. Integración, API y pruebas: estructura del proyecto, comunicación entre servicios, pruebas de fallos y concurrencia.

Equipos de menos integrantes combinan roles (con 4, el rol 5 absorbe parte del rol 1; con 3, se fusionan 1 con 5 y 3 con 4).

## Entregables Finales

1. Aplicación funcionando en EC2 y código fuente en repositorio Git (con historial de commits por integrante).
2. Diagrama de arquitectura (servicios, bases de datos, red y Security Groups).
3. Documento de decisiones: qué dato vive en cada base de datos y por qué (embeber o referenciar, qué se cachea y con qué TTL).
4. Modelos de datos: esquema relacional, ejemplos JSON de las colecciones, esquemas $jsonSchema, índices y estructura de claves de Redis.
5. Resultados de las pruebas de rendimiento, fallos y concurrencia, con conclusiones.

## Presentación
Máximo 10 minutos por equipo: arquitectura, decisiones de diseño, demostración en vivo y resultados de las pruebas.
Todos los integrantes deben participar y poder responder preguntas sobre cualquier parte del proyecto.

## Costos y Seguridad en AWS
Usar clases de instancia elegibles para la capa gratuita o los créditos disponibles, y confirmar las condiciones vigentes de su cuenta.
No dejar instancias ni bases de datos corriendo al terminar el proyecto.
Nunca publicar credenciales, llaves .pem ni archivos .env en el repositorio (para los archivos .env en el repo se prefiere un archivo de ejemplo sin datos, un .env_example).

## Calendarización de actividades
- 18 al 20 de noviembre: diseño de la arquitectura y de los modelos de datos, reparto de tareas, repositorio Git, EC2 con las bases de datos levantadas.
- VIERNES 20 DE NOVIEMBRE, ENTREGA 1: diagrama de arquitectura, modelos de datos (esquema relacional, ejemplos JSON y estructura de claves de Redis) y evidencia de la infraestructura funcionando.
23 al 27 de noviembre: cada integrante construye su módulo.
- VIERNES 27 DE NOVIEMBRE, ENTREGA 2: servicios funcionando por separado, con evidencia de cada uno.
- 30 de noviembre al 2 de diciembre: integración, pruebas de rendimiento, de fallos y de concurrencia, reporte y video.
- MIÉRCOLES 2 DE DICIEMBRE, ENTREGA FINAL.
- 3 y 4 de diciembre: presentaciones y demostraciones en vivo.