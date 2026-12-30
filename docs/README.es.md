<p align="center"><img src="logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">Suelta una factura y la aplicación guarda la compra, su precio y su garantía.<br>Una app gratuita para Windows y Mac. Sin publicidad y sin cuenta.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/es/button-windows.svg" height="46" alt="Descargar para Windows"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/es/button-mac.svg" height="46" alt="Descargar para Mac"></a>
</p>

<p align="center"><a href="https://github.com/TGGSIO/PurchaseKeeper/releases/tag/v3.6.0-rust-beta">Versión en Rust para Windows (beta)</a></p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="versión"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="licencia MIT"></a>
</p>

<p align="center"><a href="../README.md">English</a> · <a href="README.fr.md">Français</a> · <b>Español</b> · <a href="README.de.md">Deutsch</a> · <a href="README.it.md">Italiano</a> · <a href="README.pt.md">Português</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.ar.md">العربية</a>‎ · <a href="README.fa.md">فارسی</a>‎ · <a href="README.ur.md">اردو</a>‎ · <a href="README.hi.md">हिन्दी</a> · <a href="README.bn.md">বাংলা</a> · <a href="README.ta.md">தமிழ்</a> · <a href="README.zh.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.th.md">ไทย</a> · <a href="README.id.md">Bahasa Indonesia</a> · <a href="README.tl.md">Filipino</a> · <a href="README.sw.md">Kiswahili</a></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/es/demo-sombre.webp">
    <img src="images/es/demo.webp" width="820" alt="Una factura soltada en la ventana: la compra se crea con su precio y su garantía">
  </picture>
</p>

## Contenido

- [Presentación](#presentación)
- [Funciones](#funciones)
- [Instalar](#instalar)
- [Guía de uso](#guía-de-uso)
- [Ajustes](#ajustes)
- [Formatos](#formatos)
- [Solución de problemas](#solución-de-problemas)
- [Privacidad y seguridad](#privacidad-y-seguridad)
- [Preguntas](#preguntas)
- [Para desarrolladores](#para-desarrolladores)
- [Informar de un problema](#informar-de-un-problema)
- [Apoyar el proyecto](#apoyar-el-proyecto)
- [Créditos](#créditos)
- [Licencia y aviso legal](#licencia-y-aviso-legal)

## Presentación

PurchaseKeeper guarda lo que compras: el objeto, su factura, sus fotos, su garantía y su precio. Sueltas una factura en la ventana, la app la lee y crea la compra. Todo ocurre en una sola ventana, y no hay nada más que instalar.

- **Automática**: tienda, fecha, artículos, precios y número de pedido se leen en la factura y se comprueban al céntimo.
- **Prudente**: si algo no cuadra, no se guarda nada. La aplicación te muestra lo que hay que comprobar.
- **Privada**: todo se queda en tu ordenador, cifrado con tu contraseña.
- **Gratuita y abierta**: sin publicidad, sin cuenta, sin versión de pago. Todo el código está aquí.
- **25 idiomas**: del español y el inglés al árabe, el hindi, el chino y el japonés. La lista completa está al principio de esta página.

### Novedades de la versión 3.6

- La app está disponible en **25 idiomas**.
- En árabe, persa y urdu, toda la ventana se lee de derecha a izquierda.
- En los archivos PDF, los títulos y los importes destacan mejor.

Los cambios de cada versión están en la [página de versiones](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

## Funciones

| Facturas | |
|---|---|
| Archivos | PDF, JPG y PNG, incluidas fotos y capturas de pantalla (el texto de las imágenes se lee sin conexión) |
| Varios artículos | Una compra por artículo, con el envío y el descuento repartidos |
| Varias facturas | Un archivo que contiene varias se divide |
| Comprobaciones | Total, fechas, duplicados. Un valor dudoso se marca en naranja |
| Pedidos en línea | Una captura de un pedido de AliExpress sirve cuando no hay factura |

| Compras y garantías | |
|---|---|
| Compras | Búsqueda, filtros, lista o etiquetas, fotos, números de serie |
| Garantías | Fecha de fin de cada objeto. Las que terminan pronto están en el inicio |
| Aviso | Una notificación antes de que termine una garantía, incluso con la aplicación cerrada |
| Reparaciones | Una ficha por avería, con su historial y sus documentos |
| Dosier de avería | El mensaje a la tienda, la foto y la factura en un solo PDF |
| Dosier del seguro | Un solo PDF con tus objetos, precios, fotos, números de serie y facturas originales. Contraseña opcional |
| Gastos | Por mes y por categoría, comparados con el año anterior, exportables a CSV o Excel |

| La aplicación | |
|---|---|
| Seguridad | Contraseña, cifrado, clave de emergencia |
| Copia de seguridad | Automática en cada inicio, cada semana en otro disco, o completa en un solo archivo |
| Apariencia | Claro, oscuro o como tu ordenador |
| Idiomas | 25, y puedes cambiar cuando quieras |
| Actualizaciones | Se anuncian al abrir la aplicación |

## Instalar

| Ordenador | Archivo | Necesitas |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 u 11 (64 bits) |
| Mac con chip Apple (M1 o posterior) | `PurchaseKeeper_v3.6.0_Mac_Apple.dmg` | macOS 15 o posterior |
| Mac con procesador Intel | `PurchaseKeeper_v3.6.0_Mac_Intel.dmg` | macOS 15 o posterior |

Todos los archivos están en la [página de versiones](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

### Windows

1. Descarga el archivo, ponlo en la carpeta que quieras y ábrelo. No hay nada que instalar.
2. Elige una contraseña y apunta la clave de emergencia.

> **¿«Windows protegió su PC»?** Es normal: la aplicación no está firmada, porque un certificado se paga cada año. Haz clic en «Más información» y luego en «Ejecutar de todas formas».

### Mac

1. Mira qué Mac tienes: menú Apple, «Acerca de este Mac».
2. Descarga el archivo que corresponde y ábrelo.
3. Arrastra PurchaseKeeper a Aplicaciones y ábrelo desde allí.
4. macOS lo bloquea la primera vez, porque la aplicación no está firmada por Apple. Abre Ajustes del Sistema, «Privacidad y seguridad», baja y haz clic en «Abrir igualmente».
5. Elige una contraseña y apunta la clave de emergencia.

> **Guarda tu clave de emergencia.** Sin la contraseña y sin esta clave, nadie puede abrir tus datos, ni siquiera el autor de la aplicación.

La app se inicia en el idioma de tu ordenador. Para cambiarlo, haz clic en las dos letras de abajo a la izquierda y elige tu idioma.

### Comprobar el archivo descargado

La huella SHA-256 de cada archivo está en la página de su versión. Para compararla con la tuya:

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.6.0_Mac_Apple.dmg
```

### Actualizar

La aplicación busca una versión nueva en cada inicio. Si haces clic en **Más tarde**, no vuelve a mencionar esa versión durante una semana. En Windows, haz clic en **Instalar**: se cierra, se actualiza y se vuelve a abrir. En un Mac, abre la página de descarga: arrastra la nueva aplicación a Aplicaciones. Tus datos no cambian.

Las versiones 3.1 y anteriores, y la primera 3.2.0, no saben hacerlo: sustituye tú el archivo por el nuevo, una sola vez.

### Desinstalar

- **Windows**: borra `PurchaseKeeper.exe`.
- **Mac**: arrastra PurchaseKeeper de Aplicaciones a la papelera.

Tus datos se quedan en tu ordenador: para borrarlos, elimina la carpeta indicada en [Dónde están mis datos](#dónde-están-mis-datos).

## Guía de uso

### Añadir una factura

1. Suelta uno o varios archivos en la ventana, pégalos (Ctrl+V, o Cmd+V en un Mac), o haz clic en **Añadir una factura**.
2. **Todo cuadra**: la compra se crea. Puedes verla, corregirla o deshacerla.
3. **Algo no cuadra**: la factura pasa a **Por comprobar**, y su página muestra los campos por comprobar junto al documento.

<p align="center"><img src="images/es/verification.webp" width="760" alt="Una factura dudosa: el total erróneo se marca en naranja, luego se corrige y se guarda"></p>

### Encontrar una compra

**Compras** lo muestra todo. Busca por nombre, tienda o número de serie, filtra por categoría, tienda o año, y elige la lista o las etiquetas. Haz clic en una compra para abrir su ficha: detalles, garantía y notas, fotos y facturas.

<p align="center"><img src="images/es/recherche.webp" width="760" alt="Búsqueda de una compra y cambio a etiquetas"></p>

### Seguir las garantías y las averías

**Garantías** muestra cuánto tiempo sigue cubierto cada objeto: 2 años si es nuevo, 1 año si es de segunda mano, desde la entrega, o más si la tienda ofrece más. Si algo se avería, abre una ficha en **Reparaciones**.

En **Ajustes**, **Avisar antes del final** muestra una notificación 1 semana, 1 mes o 3 meses antes, al iniciar sesión en tu ordenador, incluso con la aplicación cerrada. Está apagado hasta que eliges un plazo.

<p align="center"><img src="images/es/garanties.webp" width="760" alt="Las garantías ordenadas por fecha de fin, y luego las reparaciones"></p>

### Si se avería

1. Abre la compra y haz clic en **Si se avería**.
2. Escribe qué falla. El mensaje para la tienda ya está listo, con las fechas y los números.
3. Haz clic en **Copiar el mensaje**, o en **Crear el dosier PDF…** para reunir el mensaje, la foto y la factura en un solo PDF.

<p align="center"><img src="images/es/panne.webp" width="760" alt="Escribir qué falla y crear el PDF para la tienda"></p>

### Preparar un dosier para el seguro

En **Compras**, haz clic en **Dosier del seguro**. Un solo PDF reúne todo lo que tienes, con los precios, las fotos, los números de serie y las facturas originales. Haz clic en **Elegir** para incluir solo algunos objetos, por ejemplo después de un robo. La app también muestra lo que falta, y puedes añadir una contraseña.

Guarda una copia fuera de casa.

<p align="center"><img src="images/es/assurance.webp" width="760" alt="Crear el dosier del seguro; después se abre el PDF"></p>

### Ver tus gastos

**Gastos** muestra cada mes y cada categoría. **Exportar** crea un archivo CSV o Excel.

<p align="center"><img src="images/es/depenses.webp" width="760" alt="Los gastos por mes y por categoría, y luego el menú de exportación"></p>

### Hacer una copia de seguridad

En **Ajustes**, **Copia en otro disco** hace una copia completa cada semana en la carpeta que elijas, cuando la aplicación está abierta y el disco conectado. Se guardan las 8 últimas. **Copia de seguridad completa** crea un solo archivo con todo. **Restaurar una copia de seguridad** lo devuelve a su sitio: necesitas la contraseña que tenías al hacer la copia, o su clave de emergencia.

Una copia hecha en Windows se puede restaurar en un Mac, y al revés.

### IA local (opcional)

Con [Ollama](https://ollama.com) en tu ordenador, la app también puede proponer la marca, el modelo y la categoría de un objeto. Instálalo y ejecuta `ollama pull gemma3:4b`. Las propuestas llevan la marca "supuesto" hasta que las confirmas. Sin Ollama, todo lo demás funciona igual.

### Atajos

| Acción | Cómo |
|---|---|
| Añadir facturas | Soltar los archivos en la ventana, o Ctrl+V (Cmd+V en un Mac) |
| Moverse por una lista o un menú | Flechas arriba y abajo |
| Abrir la compra seleccionada, o confirmar | Enter |
| Cerrar un panel o un menú | Esc |
| Ampliar un documento | Ctrl (Cmd en un Mac) con la rueda del ratón |

## Ajustes

Los botones del tema y del idioma también están abajo a la izquierda de la ventana. Tus compras no se traducen.

<p align="center"><img src="images/es/reglages.webp" width="760" alt="El botón del tema y luego el del idioma, abajo a la izquierda"></p>

| Ajuste | Para qué sirve | Al principio |
|---|---|---|
| **Tema** | Claro, oscuro o como tu ordenador | Oscuro |
| **Idioma** | La aplicación se vuelve a abrir en el idioma elegido | El del ordenador |
| **Avisar antes del final** | Notificación 1 semana, 1 mes o 3 meses antes del fin de una garantía | Nunca |
| **Crear las compras automáticamente** | Si lo apagas, compruebas tú cada factura | Activado |
| **Forma de pago predeterminada** | Se usa cuando la factura no dice cómo pagaste | Sin definir |
| **«Lote de 4» en la factura** | Una ficha con la cantidad, o una ficha por objeto | Una ficha con la cantidad |
| **Bloquear automáticamente después de** | Vuelve a pedir la contraseña cuando no estás | 15 minutos |
| **Clave de emergencia** | Crea una clave nueva. La anterior deja de funcionar | |
| **Carpeta de los datos** | Mueve tus datos a otra carpeta | |
| **Copia en otro disco** | Una copia completa cada semana | Desactivado |
| **Importar compras** | Añade compras desde un archivo CSV | |
| **Buscar en cada inicio** | Busca una nueva versión de la app | Activado |

## Formatos

| Facturas | Conviene saber |
|---|---|
| PDF | La mejor opción: el texto se lee directamente |
| JPG, PNG, PDF escaneado | Se lee con reconocimiento de texto. La imagen debe estar nítida y recta |

| Archivos que crea la app | Formatos |
|---|---|
| Dosier del seguro | PDF, con o sin contraseña |
| Dosier de avería | PDF |
| Gastos | CSV o Excel, con o sin contraseña |
| Copia de seguridad completa | ZIP, cifrado |

## Solución de problemas

| Problema | Solución |
|---|---|
| Una factura se lee mal | Corrígela en su página antes de validar. Un PDF nítido de la tienda funciona mejor que una foto |
| La app dice que una factura ya está importada | No se ha creado nada dos veces: la compra ya está en la app |
| He olvidado mi contraseña | En la pantalla de bloqueo, usa tu clave de emergencia |
| La copia semanal va con retraso | Conecta el disco elegido y deja la aplicación abierta un momento |
| No hay aviso en Windows | Comprueba que PurchaseKeeper está permitido en Configuración, «Aplicaciones», «Inicio» |
| No hay aviso en un Mac | Comprueba que PurchaseKeeper está permitido en Ajustes del Sistema, «General», «Ítems de inicio» |
| La aplicación no encuentra actualizaciones | Comprueba tu conexión, o mira la [página de versiones](https://github.com/TGGSIO/PurchaseKeeper/releases/latest) |

Si el problema continúa, [avísanos](#informar-de-un-problema).

## Privacidad y seguridad

PurchaseKeeper no recopila nada: ni cuenta, ni estadísticas, ni publicidad. Tus compras, facturas y fotos nunca se envían a ningún sitio. Solo contacta con estos servicios:

| Servicio | Por qué | Cuándo |
|---|---|---|
| GitHub | Para buscar actualizaciones. Como cualquier sitio web, ve tu dirección IP | Cada vez que se abre la app, se puede desactivar |
| Ollama | Para proponer una marca o una categoría, en tu propio ordenador | Solo si lo has instalado |

- La base, las facturas, las fotos y las copias están cifradas (AES-256-GCM). La clave está protegida por tu contraseña (Argon2id).
- La contraseña no está escrita en ninguna parte.
- Si activas el aviso, las fechas de fin de tus garantías se guardan sin cifrar en `config.json`, sin nombres ni precios: la notificación aparece antes de que escribas tu contraseña. PurchaseKeeper también se añade a los programas que se inician con el ordenador.
- El registro de errores solo contiene el tipo de error y su lugar en el programa, nunca tus datos.
- Cualquiera que tenga los archivos PDF, CSV y Excel puede leerlos, salvo que les pongas una contraseña.

El cifrado no ha sido revisado por un experto independiente.

### Dónde están mis datos

- **Windows**: `%LOCALAPPDATA%\PurchaseKeeper`. Si usabas la versión 3.1 o anterior, tus datos siguen en `%LOCALAPPDATA%\InventaireDepenses`.
- **Mac**: `~/Library/Application Support/PurchaseKeeper`

Puedes elegir otra carpeta en **Ajustes**.

| Elemento | Contenido |
|---|---|
| `inventaire.db` | Compras, garantías, gastos |
| `securite.json` | Lo necesario para abrir tus datos con tu contraseña. No lo borres |
| `factures`, `photos`, `pieces` | Tus archivos, cifrados |
| `sauvegardes` | La base en cada uno de los 14 últimos inicios |

## Preguntas

<details>
<summary>¿Es gratis de verdad?</summary>

Sí. No hay publicidad ni nada que comprar.

Las donaciones son voluntarias y no desbloquean nada.

</details>

<details>
<summary>¿Lee facturas que no están en francés?</summary>

Está hecha para facturas francesas, en euros. Las demás pueden leerse mal: compruébalas antes de validar.

</details>

<details>
<summary>¿Por qué mi antivirus o Windows muestra un aviso?</summary>

Porque la app no está firmada y todavía la ha descargado poca gente. Puedes leer todo el código aquí, crear la app tú mismo, o comparar la huella de tu archivo con la de la página de la versión.

</details>

<details>
<summary>¿Hay una versión para Android, iPhone o Linux?</summary>

No, solo para Windows y Mac.

</details>

<details>
<summary>¿Puedo usarla en dos ordenadores?</summary>

Sí, pero no comparten sus datos. Para moverlo todo, haz una copia completa en uno y restáurala en el otro.

</details>

<details>
<summary>¿Puedo cambiar de idioma más tarde?</summary>

Sí. Haz clic en las dos letras de abajo a la izquierda de la ventana. La app se vuelve a abrir en el nuevo idioma.

</details>

## Para desarrolladores

La app está escrita en Python. Su ventana está hecha con [Qt for Python](https://www.qt.io/qt-for-python).

```mermaid
flowchart LR
  I["Factura<br>PDF, JPG, PNG"] --> L["Lectura del texto"]
  L --> C["Comprobaciones"]
  C -->|"todo coincide"| A["Compra y garantía"]
  C -->|"una duda"| V["Por comprobar"]
  V -->|"corregido"| A
  A --> D["Base de datos cifrada"]
```

### Ejecutar desde el código

Necesitas Python 3.14, la versión usada para fabricar la aplicación.

```powershell
# Windows
git clone https://github.com/TGGSIO/PurchaseKeeper.git
cd PurchaseKeeper
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

```bash
# Mac
git clone https://github.com/TGGSIO/PurchaseKeeper.git
cd PurchaseKeeper
python3 -m venv .venv
.venv/bin/pip install --only-binary :all: -r requirements.txt
.venv/bin/python main.py
```

Para probarla con datos de ejemplo:

```powershell
# Windows
$env:INVENTAIRE_DOSSIER = "$env:TEMP\inventaire_essai"
.venv\Scripts\python main.py --demo
```

```bash
# Mac
INVENTAIRE_DOSSIER=/tmp/inventaire_essai .venv/bin/python main.py --demo
```

### Crear la app

| Comando | Resultado |
|---|---|
| `.venv\Scripts\python construire.py` | Ejecuta las pruebas, fabrica el `.exe`, lo prueba y lo pone en `dist\` |
| `bash construire_mac.sh` | La app de Mac y su archivo `.dmg`, en un Mac |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | Crea facturas inventadas para probar |

### Pruebas

`lancer_tests.bat` ejecuta más de 700 pruebas: lectura de facturas, garantías, cifrado, copias de seguridad, archivos PDF, idiomas e interfaz. Usan carpetas temporales, así que tus datos no se tocan.

La versión de Mac se crea y se prueba en los Mac de GitHub, con `.github/workflows/mac.yml`.

### Organización del proyecto

```
main.py                    punto de entrada
construire.py              crea el .exe
construire_mac.sh          crea la app de Mac
inventaire/                base de datos, reglas, seguridad, copias
inventaire/factures/       lectura y control de las facturas
inventaire/langues/        traducciones
inventaire/ia/             IA local, opcional
inventaire/ui/             la interfaz
inventaire/simulateurs/    servicios y facturas falsos para las pruebas
ressources/                icono, fuente, imágenes, datos de reconocimiento de texto
tests/                     pruebas automáticas
```

El código y sus comentarios están en francés. Algunas partes, como el seguimiento de paquetes, ya no se muestran en la aplicación.

### Añadir un idioma

1. Copia `inventaire/langues/es.py` y traduce sus textos.
2. Añade el idioma a `LANGUES`, `_WINDOWS` y `_embarquer` en `inventaire/langues/__init__.py`.
3. Ejecuta `python -m pytest tests/test_langues.py`: indica los textos que faltan.

## Informar de un problema

Abre una [incidencia](https://github.com/TGGSIO/PurchaseKeeper/issues) e indica:

- tu versión de PurchaseKeeper y de Windows o macOS;
- qué hiciste y qué pasó.

No publiques nunca una factura real, tu contraseña ni tu clave de recuperación.

Las correcciones de las traducciones también son bienvenidas: todavía no las ha revisado ningún hablante nativo.

## Apoyar el proyecto

PurchaseKeeper es gratis, tanto si haces una donación como si no. Si te resulta útil, puedes apoyar su desarrollo:

- [GitHub Sponsors](https://github.com/sponsors/TGGSIO): con una cuenta de GitHub
- [Ko-fi](https://ko-fi.com/tggsio): sin cuenta

## Créditos

| Proyecto | Función | Licencia |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | La ventana | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | Lectura de los PDF | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | Lectura de las imágenes | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | Cifrado | Apache 2.0, BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Archivos Excel | MIT |
| [Inter](https://rsms.me/inter/) | Fuente | OFL |

## Licencia y aviso legal

El código se publica con la [licencia MIT](../LICENSE). La aplicación descargable contiene también PyMuPDF, con licencia AGPL: si distribuyes la aplicación, o una versión modificada, también debes poner a disposición todo su código fuente.

Las fechas de garantía son recordatorios, no asesoramiento jurídico. PurchaseKeeper no está vinculado a las tiendas y marcas citadas aquí. Las compras y facturas que se ven en las imágenes son ejemplos inventados.
