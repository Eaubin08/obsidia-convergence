
from ..x46_x48_scientific.automatic_chain import (
    x45r_x48_automatic_evaluation,
)

from .source_bound_morphology import (
    _lexical_context,
)


def x45r_x49_automatic_evaluation(
    language,
    seed,
    family,
    depth,
    count,
    series,
    max_attempts,
    candidate_budget=512,
):

    if type(count) is not int or not 1 <= count <= 256:
        raise ValueError("X49_BATCH_LIMIT")

    if (
        type(candidate_budget) is not int
        or not 1 <= candidate_budget <= 512
    ):
        raise ValueError("X49_DOSSIER_BUDGET_INVALID")

    # One verified read-only lexical context per batch.

    with _lexical_context() as lexical:

        return x45r_x48_automatic_evaluation(
            language=language,
            seed=seed,
            family=family,
            depth=depth,
            count=count,
            series=series,
            max_attempts=max_attempts,
            _morphology_context=lexical,
            _morphology_budget=candidate_budget,
        )
