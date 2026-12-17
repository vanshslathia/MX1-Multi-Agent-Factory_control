import json
from zipfile import ZipFile

import pytest
from app.evaluation.archive import archive_evaluation
from app.evaluation.synthetic import generate_plant, plant_digest
from app.models.schemas import EvaluationRequest


@pytest.mark.parametrize("hours", [48,720])
def test_seed_and_difficulty(hours):
    light, normal, stress = [generate_plant(57, k, hours) for k in ("light","standard","stress")]
    assert normal == generate_plant(57, "standard", hours)
    other = generate_plant(58, "standard", hours)
    for key in ("orders","materials","suppliers","products","machines","employees"):
        assert normal[key] != other[key]
    assert len(normal["orders"]) == hours // 2
    for a,b,c in zip(light["orders"],normal["orders"],stress["orders"]):
        assert a["quantity"] < b["quantity"] < c["quantity"]
        assert 0 <= b["arrival_time_hr"] < b["due_time_hr"] <= hours
    assert all(l["initial_stock"] > s["initial_stock"] for l,s in zip(light["materials"],stress["materials"]))
    for shift in normal["shifts"]:
        assert sum(e["shift_id"] == shift["shift_id"] for e in normal["employees"]) == sum(
            shift[k] for k in ("operators_available","maintenance_techs_available","qa_inspectors_available"))
    with pytest.raises(ValueError):
        EvaluationRequest(difficulty="light", horizon_hours=100)


def test_generated_month_in_archive(tmp_path):
    r = archive_evaluation(directory=tmp_path, difficulty="standard", num_seeds=1, start_seed=58,
                           horizon_hours=720.0)
    pair = r["paired_runs"][0]
    with ZipFile(tmp_path / (r["evaluation_id"] + ".zip")) as z:
        plant = json.loads(z.read("inputs/plant-S58.json"))
        assert plant == generate_plant(58, "standard")
        assert plant_digest(plant) == pair["plant_sha256"]
        assert plant["orders"] == json.loads(z.read("inputs/orders-S58.json"))
        for arm in ("ai","rb"):
            log = json.loads(z.read(pair[arm+"_run_id"] + ".json"))
            assert log["kpis"]["total_orders"] == 360
            assert log["kpis"]["hard_constraint_violations"] == 0
