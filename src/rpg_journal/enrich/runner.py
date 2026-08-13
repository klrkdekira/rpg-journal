"""LLM Enrichment runner and task orchestrator."""

from rpg_journal.config import Config
from rpg_journal.enrich.cache import EnrichCache, compute_cache_key
from rpg_journal.enrich.client import get_openai_client
from rpg_journal.errors import DiagnosticCollector
from rpg_journal.ir.models import IR, DialogueBeat, ThoughtBeat


def enrich_ir(
    ir: IR,
    config: Config,
    offline: bool = False,
    collector: DiagnosticCollector | None = None,
) -> IR:
    """Enrich IR using LLM API or cache.

    Skips any fields marked with provenance[field] == "human".
    Sets provenance[field] = "llm" for newly enriched fields.
    """
    cache = EnrichCache(config.enrich.cache_dir)
    client = None

    if not offline:
        try:
            client = get_openai_client(config)
        except Exception as e:
            if collector:
                collector.warning("W-LLM-CLIENT", f"Could not initialize LLM client: {e}")

    # Task: Attribute dialogue beats where speaker_id is null
    char_map = {c.id: c.name for c in ir.characters}
    char_list_str = ", ".join(f"{cid} ({name})" for cid, name in char_map.items())

    for chapter in ir.chapters:
        for scene in chapter.scenes:
            for beat in scene.beats:
                if isinstance(beat, (DialogueBeat, ThoughtBeat)):
                    if beat.speaker_id is not None:
                        continue
                    if beat.provenance.get("speaker_id") == "human":
                        continue

                    # Construct prompt and cache key
                    prompt_payload = (
                        f"Cast: {char_list_str}\n"
                        f"Context: {scene.title or ''}\n"
                        f"Beat text: {beat.text}\n"
                        f"Attribution hint: {getattr(beat, 'attribution_hint', None)}"
                    )
                    key = compute_cache_key("attribute", "v1", prompt_payload)

                    cached_res = cache.get(key)
                    guessed_id = None

                    if cached_res:
                        guessed_id = cached_res.get("speaker_id")
                    elif client and not offline:
                        try:
                            # Prompt OpenAI model
                            system_prompt = (
                                "You are a RPG narrative analyzer. Determine speaker from cast. "
                                "Respond with JSON containing 'speaker_id'."
                            )
                            response = client.chat.completions.create(
                                model=config.enrich.model,
                                messages=[
                                    {"role": "system", "content": system_prompt},
                                    {"role": "user", "content": prompt_payload},
                                ],
                                response_format={"type": "json_object"},
                                max_tokens=150,
                            )
                            res_text = response.choices[0].message.content or "{}"
                            import json

                            res_data = json.loads(res_text)
                            guessed_id = res_data.get("speaker_id")
                            cache.set(key, res_data, config.enrich.model)
                        except Exception as e:
                            if collector:
                                collector.warning(
                                    "W-LLM-ENRICH",
                                    f"LLM attribution failed for beat '{beat.id}': {e}",
                                )

                    if guessed_id and guessed_id in char_map:
                        beat.speaker_id = guessed_id
                        beat.provenance["speaker_id"] = "llm"

    return ir
