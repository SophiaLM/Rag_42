"""Utilidades de la CLI: carga del índice y validación de argumentos."""
import json

from src.corpus import project_root
from src.index import InvertedIndex


def load_index(index_directory: str) -> InvertedIndex | None:
    """Carga el índice invertido guardado en disco, avisando si no puede.

    Args:
        index_directory: Carpeta del índice, relativa a la raíz del
            proyecto (una ruta absoluta se respeta tal cual).

    Returns:
        El índice cargado, o None (tras imprimir un aviso) si faltan
        `index.json` o `chunks.json`, o si su contenido está dañado.
    """
    path = project_root() / index_directory

    for name in ("index.json", "chunks.json"):
        if not (path / name).exists():
            print(f"No hay índice en {path}: falta {name}. "
                  "Ejecuta primero el comando `index`.")
            return None

    try:
        return InvertedIndex.load(path)
    except (FileNotFoundError, json.JSONDecodeError,
            ValueError, KeyError) as exc:
        print(f"El índice de {path} no se pudo leer ({exc!r}). "
              "Vuelve a ejecutar `index`.")
        return None


def parse_int(value: object, name: str, minimum: int) -> int | None:
    """Convierte un argumento de la CLI a entero con un mínimo.

    Fire puede entregar el valor como texto o como número decimal aunque
    la firma diga `int`, así que se valida aquí, en la frontera de la
    CLI, antes de usarlo.

    Args:
        value: Valor recibido de la línea de comandos.
        name: Nombre del argumento, para el mensaje de aviso.
        minimum: Valor mínimo aceptado (incluido).

    Returns:
        El valor como entero mayor o igual que `minimum`, o None (tras
        imprimir un aviso) si no es un entero válido o es menor.
    """
    parsed: int | None = None
    if isinstance(value, int) and not isinstance(value, bool):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = int(value.strip())
        except ValueError:
            pass

    if parsed is None:
        print(f"`--{name}` debe ser un número entero, no {value!r}.")
        return None
    if parsed < minimum:
        print(f"`--{name}` debe ser al menos {minimum}, no {parsed}.")
        return None
    return parsed
