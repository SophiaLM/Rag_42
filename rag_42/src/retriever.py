"""Búsqueda de preguntas sobre un dataset RAG usando un índice invertido."""
from tqdm import tqdm

from src.index import InvertedIndex, search
from src.models import MinimalSearchResults, RagDataset, StudentSearchResults


def search_dataset(
    index: InvertedIndex,
    dataset: RagDataset,
    k: int,
) -> StudentSearchResults:
    """Busca cada pregunta del dataset y devuelve el StudentSearchResults.

    Args:
        index: Índice invertido ya cargado en memoria.
        dataset: Conjunto de preguntas a consultar.
        k: Número máximo de fuentes a recuperar por pregunta.

    Returns:
        Objeto StudentSearchResults con los resultados de todas las preguntas.
    """
    results: list[MinimalSearchResults] = []

    for item in tqdm(dataset.rag_questions, desc="Searching dataset"):
        sources = search(index, item.question, k)
        results.append(
            MinimalSearchResults(
                question_id=item.question_id,
                question=item.question,
                retrieved_sources=sources,
            )
        )

    return StudentSearchResults(search_results=results, k=k)
