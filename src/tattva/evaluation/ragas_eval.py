"""Optional Ragas ``Faithfulness`` scorer for Component 5 / A/B benchmarking.

Requires the ``eval`` extra (``pip install -e ".[eval]"``). Core pipeline
evaluation works without Ragas installed.
"""

from __future__ import annotations

from tattva.evaluation.models import EvidenceBundle
from tattva.notes.models import StructuredNote


def compute_ragas_faithfulness(
    note: StructuredNote,
    evidence_bundle: EvidenceBundle,
    *,
    model_name: str | None = None,
) -> dict[str, float]:
    """Return per-item Ragas Faithfulness scores ``{item_id: score}``."""
    try:
        from langchain_community.chat_models import ChatLiteLLM  # type: ignore[import-not-found]
        from ragas import EvaluationDataset, SingleTurnSample, evaluate  # type: ignore[import-not-found]
        from ragas.llms import LangchainLLMWrapper  # type: ignore[import-not-found]
        from ragas.metrics import Faithfulness  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "Ragas evaluation requires the optional 'eval' dependencies. "
            'Install with: pip install -e ".[eval]"'
        ) from exc

    from tattva.llm.client import LiteLLMClient

    client = LiteLLMClient(model=model_name) if model_name else LiteLLMClient.from_env(role="judge")
    llm = LangchainLLMWrapper(ChatLiteLLM(model=client.model, temperature=0.0))

    samples: list[SingleTurnSample] = []
    item_ids: list[str] = []
    for item in evidence_bundle.items:
        item_ids.append(item.item_id)
        samples.append(
            SingleTurnSample(
                user_input=f"Verify {item.item_kind} from {note.title or note.video_id}",
                response=item.statement,
                retrieved_contexts=[p.text for p in item.evidence_passages],
            )
        )

    dataset = EvaluationDataset(samples=samples)
    result = evaluate(dataset=dataset, metrics=[Faithfulness(llm=llm)])
    df = result.to_pandas()
    scores: dict[str, float] = {}
    for idx, item_id in enumerate(item_ids):
        val = df.iloc[idx].get("faithfulness")
        if val is not None and val == val:  # skip NaN
            scores[item_id] = round(float(val), 4)
    return scores
