import pytest


def test_target_normalizes_doi_and_pure_uuid():
    from ricgraph_topics.identity import normalize_target
    assert normalize_target('DOI', 'https://doi.org/10.1234/AbC') == '10.1234/abc'
    assert normalize_target('PURE_ID_RESOUT', 'AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA') == 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'


@pytest.mark.parametrize('name,value', [('ORCID','x'), ('PURE_ID_RESOUT','not-uuid'), ('DOI','bad')])
def test_target_rejects_invalid_identities(name,value):
    from ricgraph_topics.identity import normalize_target
    with pytest.raises(ValueError):
        normalize_target(name,value)
