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

## Controles

- Pulsa **PAUSAR/REANUDAR** para detener o continuar el reloj lógico.
- Selecciona Infantería, Francotirador o Artillería y haz clic en una torre para comprar y enviar una unidad.
- Haz clic en una unidad en la base, una torre o un vértice de tránsito para seleccionarla. Con `Shift` y otro clic en el mismo origen agrega soldados al grupo (hasta cuatro para helicóptero y dos para moto).
- Elige **A PIE**, **MOTO** o **HELI** y haz clic en un vértice de destino. El modo a pie requiere un soldado; la moto acepta uno o dos; el helicóptero hasta cuatro.
- Pulsa `Escape` para cancelar una selección. Usa **JSON** para cargar un escenario diferente.

El mapa muestra el MST en dorado, los corredores cubiertos en verde, el convoy y los transportes. El panel indica el avance y la cobertura total planificada.

## Documentación

- [Manual de usuario](docs/manual_usuario.md)
- [Manual técnico](docs/manual_tecnico.md)
- [Registro de uso de IA](docs/uso_ia.md)

Los videos de explicación y tutorial deben ser grabados por el equipo e incorporados al repositorio o entregados por el medio que indique el curso.
