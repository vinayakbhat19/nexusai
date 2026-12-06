from pathlib import Path
from nexusai.chat.long_term_memory import LongTermMemoryStore


def test_call_me_by_name_and_rl_preference(tmp_path: Path):
    store = LongTermMemoryStore(db_path=str(tmp_path / "ltm.db"))

    # Extract preferred name ("call me Hasta") and persist across instances
    extracted = store.extract_and_save("user_1", "Hey, call me Hasta from now on")
    assert extracted.get("preferred_name") == "Hasta"

    reloaded = LongTermMemoryStore(db_path=str(tmp_path / "ltm.db"))
    mem = reloaded.get_user_memory("user_1")
    assert mem["preferred_name"] == "Hasta"

    # RL preference reward updates (copy = +1.0, retry = -0.5)
    reloaded.record_feedback("user_1", style="concise", reward=1.0)
    reloaded.record_feedback("user_1", style="concise", reward=1.0)
    reloaded.record_feedback("user_1", style="detailed", reward=-0.5)
    assert reloaded.get_preferred_style("user_1") == "concise"

    # Explicit save + account fallback name
    reloaded.set_preferred_name("user_2", "Asta")
    assert "Asta" in reloaded.build_memory_prompt("user_2")
    assert "Vinayak" in reloaded.build_memory_prompt("user_3", fallback_name="Vinayak")

    # Follow-up reply to assistant nickname question
    res = reloaded.extract_and_save(
        "user_2",
        "dodi",
        previous_assistant_msg='What would you like me to call you instead of "Asta"?',
    )
    assert res["preferred_name"] == "Dodi"

    # Per-user isolation: user_2 facts/preferences never leak to user_3
    reloaded.extract_and_save("user_2", "I am graduating in May 2027")
    assert "graduating in May 2027" in reloaded.build_memory_prompt("user_2")
    assert "graduating in May 2027" not in reloaded.build_memory_prompt("user_3")
