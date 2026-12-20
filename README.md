# circo.py

Programa en Python que, al correrlo, no muestra nada por un momento... y luego
empiezan gritos de mujer y van saliendo 30 ventanas con caras perturbadoras
repartidas por toda la pantalla, cada una con un título distinto.

Los gritos no son un audio descargado: el programa los **sintetiza** con
matemáticas (senos, ruido, formantes de la vocal "A" y saturación) al iniciar.
Solo usa la librería estándar de Python (`tkinter`, `math`, `wave`).

## Cómo correrlo

```bash
python3 circo.py
```

Para salir: da clic en cualquier ventana y presiona **ESC**.

En Windows, renómbralo a `circo.pyw` para que no aparezca la consola negra.

## Archivos

- `circo.py`: el programa.
- `fotos/`: las imágenes. Cada una está en `.png` y en `.gif`, por si tu Python trae un Tk viejo que no lee PNG.
