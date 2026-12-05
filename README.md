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

La partida comienza en pausa para planificar; pulsa **Iniciar combate**.

| Acción | Control |
|---|---|
| Reclutar infantería, francotirador o artillería | `1`, `2`, `3` y clic en una torre |
| Transporte a pie, moto o helicóptero | `Q`, `W`, `E` |
| Mover soldados | Clic en el origen y luego en el destino |
| Agregar pasajeros | `Shift`+clic en el mismo origen |
| Pausar / velocidad | `Espacio` / `V` |
| Cambiar capa / ver árbol MST | `Tab` / `T` |
| Ayuda / cancelar selección | `H` / `Esc` |

Pasa el ratón sobre torres y aristas para ver ocupación, alcances, tiempos y peligro. La pestaña **Análisis** muestra el árbol mínimo, las torres elegidas y la ruta del convoy; la **bitácora** explica cada cambio. Las motos disponibles se indican como `Moto xN`.

## Documentación

- [Manual de usuario](docs/manual_usuario.md)
- [Manual técnico](docs/manual_tecnico.md)
- [Registro de uso de IA](docs/uso_ia.md)

Los videos de explicación y tutorial deben ser grabados por el equipo e incorporados al repositorio o entregados por el medio que indique el curso.
