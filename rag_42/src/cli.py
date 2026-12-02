"""Interfaz de línea de comandos (Fire) del sistema RAG."""
import sys
from pathlib import Path

from src.cli_utils import load_index, parse_int
from src.corpus import project_root
from src.index import MAX_SOURCE_LEN, build_and_save
from src.index import search as run_search
from src.io_utils import load_dataset, save_model
from src.retriever import search_dataset as run_search_dataset


def index(max_chunk_size: int = 2000) -> None:
    """Indexa el corpus de data/raw/ y guarda el índice en data/processed/.

    Si `max_chunk_size` no es un entero mayor o igual que 1, imprime un
    aviso y termina sin traceback.

    Args:
        max_chunk_size: Tamaño máximo de cada chunk, en caracteres
            (entero mayor o igual que 1). Por encima de
            `MAX_SOURCE_LEN` (2000) se avisa y se recorta.
    """
    size = parse_int(max_chunk_size, "max_chunk_size", 1)
    if size is None:
        return

    if size > MAX_SOURCE_LEN:
        print(
            f"Aviso: max_chunk_size={size} supera el límite de "
            f"{MAX_SOURCE_LEN}; se recortará a {MAX_SOURCE_LEN}.",
            file=sys.stderr,
        )

    root = project_root()
    index_obj = build_and_save(
        root / "data/raw/vllm-0.10.1",
        size,
        root / "data/processed",
    )
    print(f"Indexed {index_obj.n_docs} chunks")


def search(query: str, k: int = 10,
           index_directory: str = "data/processed") -> None:
    """Imprime las fuentes más relevantes para una consulta.

    Cada línea tiene el formato `N. ruta [inicio:fin]`. Con `k=0`, una
    consulta vacía o sin coincidencias no se imprime nada. Si `k` no es
    válido o el índice no se puede cargar, se imprime un aviso.

    Args:
        query: Pregunta o texto a buscar.
        k: Número máximo de fuentes a mostrar (entero mayor o igual
            que 0).
        index_directory: Carpeta del índice, relativa a la raíz del
            proyecto.
    """
    k_value = parse_int(k, "k", 0)
    if k_value is None:
        return

    idx = load_index(index_directory)
    if idx is None:
        return

    sources = run_search(idx, str(query), k_value)
    for rank, source in enumerate(sources, start=1):
        print(
            f"{rank}. {source.file_path} "
            f"[{source.first_character_index}:{source.last_character_index}]"
        )


def search_dataset(dataset_path: str, k: int = 10,
                   save_directory: str = "data/output/search_results",
                   index_directory: str = "data/processed") -> None:
    """Busca todas las preguntas de un dataset y guarda el resultado.

    El StudentSearchResults se escribe en `save_directory` con el mismo
    nombre que el dataset de entrada. El scope por dataset (por ejemplo
    `UnansweredQuestions`) lo aporta quien invoca dentro de
    `save_directory`; el comando no añade subcarpetas. Ante cualquier
    fallo (`k` inválido, índice ausente o dañado, dataset ilegible o
    error de escritura) imprime un aviso y termina sin traceback.

    Args:
        dataset_path: Ruta del JSON con las preguntas.
        k: Número de fuentes a recuperar por pregunta (entero mayor o
            igual que 0).
        save_directory: Carpeta donde se guarda el JSON de resultados.
        index_directory: Carpeta del índice, relativa a la raíz del
            proyecto.
    """
    k_value = parse_int(k, "k", 0)
    if k_value is None:
        return

    idx = load_index(index_directory)
    if idx is None:
        return

    try:
        dataset = load_dataset(dataset_path)
    except (OSError, ValueError) as exc:
        reason = str(exc).splitlines()[0] if str(exc) else type(exc).__name__
        print(f"No se pudo leer el dataset {dataset_path}: {reason}")
        return

    results = run_search_dataset(idx, dataset, k_value)

    out_path = Path(save_directory) / Path(dataset_path).name
    try:
        save_model(results, out_path)
    except OSError as exc:
        print(f"No se pudo guardar el resultado en {out_path}: {exc}")
        return
    print(f"Resultados guardados en {out_path}")


def evaluate(student_search_results_path: str, dataset_path: str,
             k: int = 10) -> None:
    """Imprime Recall@1/3/5/10 comparando tu salida con el ground truth."""
