\# allatu-grabber — SPEC



Herramienta Windows que descarga episodios con Widevine de "¡Allá tú!"

(Mediaset Infinity) y vigila el listado buscando a un concursante concreto.



\## Objetivo de match

Concursante "Marc" de Lleida. Match = \\bmarc\\b en la descripción Y

(lleida o lérida) en la descripción. Normalizar con NFKD, quitar acentos,

minúsculas. Score 2 si ambas aparecen en la misma frase, 1 si aparecen

separadas. La localidad sola no basta.



\## Fuentes verificadas

- Listado: https://www.mediasetinfinity.es/programas-tv/alla-tu/2026/episodios/

&#x20; (el HTML de portada solo trae los ~22 y ?page=N NO pagina; el listado paginado real es el feed JSON theplatform cuya URL viene en el atributo data-cs-override-id de la pagina, paginado con startIndex/itemsPerPage; la entrada 101+ devuelve un lote distinto).


\- Enlace de episodio: /programas-tv/alla-tu/<año>/episodios/programa-<n>-<id>/player/

&#x20; GUID = el sufijo <id> tras programa-<n>-. NUNCA deduplicar por número.

\- Sin títulos: el texto es la descripción. Fecha en dd/mm/aaaa junto al enlace.

\- CDN de imágenes: img-prod-api2.mediasetplay.mediaset.it

\- Host de API a verificar en vivo: familia mediasetplay.mediaset.it / api.mediaset.net



\## Stack

Python 3.12, layout src/, paquete allatu\_grabber, ejecución con

python -m allatu\_grabber. httpx, yt-dlp (como módulo), pywidevine,

APScheduler, winotify, pydantic-settings, structlog. Binarios externos:

ffmpeg, ffprobe, mp4decrypt.



\## Módulos

\[los de tu spec, con estos cambios]

\- match.py: opera sobre descripción; ver "Objetivo de match".

\- listing.py: recorre la ruta paginada y para al llegar a GUIDs ya vistos.

\- mediaset.py: aísla todo endpoint no verificado, con docstring "VERIFICAR EN VIVO".

