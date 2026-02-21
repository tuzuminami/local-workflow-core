from local_workflow_core.transform.canonical import CanonicalTransformer


def test_to_canonical_success() -> None:
    transformer = CanonicalTransformer(schema_version="1.0.0")
    result = transformer.to_canonical(
        source_system="excel",
        record_id="row-1",
        payload={"entity_type": "order", "value": 100},
    )
    assert result.source_system == "excel"
    assert result.record_id == "row-1"
    assert result.entity_type == "order"
    assert result.schema_version == "1.0.0"

