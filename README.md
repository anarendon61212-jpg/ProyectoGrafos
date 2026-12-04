# ProyectoGrafos

Simulador en Pygame para planificar torres defensivas y observar un convoy que busca llegar a la salida por una red de corredores. La solución usa dos grafos propios y algoritmos implementados en el proyecto.

## Requisitos e instalación

- Python 3.10 o posterior.
- Pygame 2.

En PowerShell, desde la carpeta del proyecto:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install pygame
python main.py
```

La aplicación carga `data/escenario_02.json` al inicio. Usa el botón **JSON** para seleccionar otro escenario. También se puede pasar una ruta al ejecutar:

```powershell
python main.py data/escenario_01.json
```

La velocidad del convoy aumentó un 10 % en los escenarios 01, 02 y 03.

El anillo `Rv` representa la cobertura usada para la planificación. Los anillos de color muestran el alcance de disparo de cada soldado, calculado con las estadísticas base y `Rbase × (1 + beta × altura)`. En el escenario 04, `beta=0.2` y altura `10`, así que los alcances son 15 para infantería, 60 para francotirador y 45 para artillería.

Para probar rutas sensibles al peligro y los tres transportes, ejecuta:

```powershell
python main.py data/escenario_03_practica_peligro.json
```

El convoy inicia por la ruta superior y puede desviarse por la inferior al llegar a M2 si una tropa ya amenaza los corredores superiores. Las etiquetas `P=...` muestran el peligro estimado por corredor. Prueba a enviar tropas a T1 a pie, en moto o en helicóptero; los puentes resisten dos cruces en moto y luego se reconstruyen tras 12 segundos. Cada escenario define motos finitas por vértice; una moto acompaña la orden y queda en el destino.

Para una prueba más grande con 18 nodos, tres corredores paralelos y atajos, ejecuta:

```powershell
python main.py data/escenario_04_rutas_alternativas.json
```

La ruta inicial cruza la fila central desde C1 hasta C6. Despliega artillería en T1 antes de que el convoy llegue a C2: al recalcular allí, puede evitar los corredores peligrosos `c2` y `c3` usando los atajos `d1` y `d2`.

## Controles

- Pulsa **PAUSAR/REANUDAR** para detener o continuar el reloj lógico.
- Selecciona Infantería, Francotirador o Artillería y haz clic en una torre para comprar y enviar una unidad a pie.
- Para agrupar en moto o helicóptero, elige primero el transporte, selecciona una unidad y usa `Shift`+clic en el mismo origen para agregar pasajeros (hasta dos en moto y cuatro en helicóptero). Luego haz clic en el destino.
- Para comprar un grupo desde la base, elige MOTO o HELI antes de seleccionar el tipo y destino. La primera unidad queda preparada; `Shift`+clic en BASE agrega pasajeros y un clic final en el destino envía el grupo.
- Elige **A PIE**, **MOTO** o **HELI** y haz clic en un vértice de destino. El modo a pie requiere un soldado; la moto acepta uno o dos; el helicóptero hasta cuatro.
- Pulsa `Escape` para cancelar una selección. Usa **JSON** para cargar un escenario diferente.
- Las motos son unidades finitas configuradas por vértice en `motorcycles` dentro del JSON. Debe haber una moto disponible en el origen; viaja con la orden y queda en el destino. La interfaz marca `M0` cuando una base o torre no tiene motos.

La leyenda distingue el radio de vigilancia de cada torre, los corredores cubiertos y el peligro de ataque real. También muestra la red elevada, las rutas y los tramos terrestres activos; las motos aparecen junto a la posición donde están disponibles.

## Documentación

- [Manual de usuario](docs/manual_usuario.md)
- [Manual técnico](docs/manual_tecnico.md)
- [Registro de uso de IA](docs/uso_ia.md)

Los videos de explicación y tutorial deben ser grabados por el equipo e incorporados al repositorio o entregados por el medio que indique el curso.
