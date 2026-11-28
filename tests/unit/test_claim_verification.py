from rag.verify import Assessment, sanitize_draft, split_claims, validate_assessment

EVIDENCE = {
    "case-1": {
        "summary": "Built a reproducible Python classifier and reported recall.",
        "type": "case_study",
    },
}


def assessed(status, *, evidence_id="case-1", quote="Built a reproducible Python classifier"):
    return Assessment(claim_id=0, status=status, evidence_id=evidence_id, support_quote=quote, reason="test")


def test_split_compound_claim_and_remove_unsafe_sentence():
    original = (
        "I built a Python classifier and I deployed it to 12 banks. "
        "For this project I would calculate a confusion matrix."
    )
    claims = split_claims(original)
    assert len(claims) == 3
    verdicts = [
        validate_assessment(claims[0], assessed("supported"), EVIDENCE),
        validate_assessment(claims[1], assessed("supported"), EVIDENCE),
        validate_assessment(claims[2], assessed("proposed"), EVIDENCE),
    ]
    assert verdicts[1].status == "partly_supported"
    assert sanitize_draft(verdicts) == ("For this project I would calculate a confusion matrix.", [])


def test_guard_rejects_invented_quote_and_wrong_id():
    claim = split_claims("I built a classifier [case-1].")[0]
    invented = assessed("supported", quote="built the exact same Azure stack")
    assert validate_assessment(claim, invented, EVIDENCE).status == "unsupported"
    wrong_id = assessed("supported", evidence_id="unretrieved")
    assert validate_assessment(claim, wrong_id, EVIDENCE).status == "unsupported"
    assert validate_assessment(claim, None, EVIDENCE).status == "unsupported"


def test_supported_claim_gets_citation_and_past_work_cannot_be_proposed():
    claim = split_claims("I built a reproducible Python classifier.")[0]
    verdict = validate_assessment(claim, assessed("supported"), EVIDENCE)
    assert sanitize_draft([verdict]) == ("I built a reproducible Python classifier. [case-1]", ["case-1"])
    assert validate_assessment(claim, assessed("proposed"), EVIDENCE).status == "unsupported"
