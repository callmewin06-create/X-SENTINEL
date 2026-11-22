from x_sentinel.security.secrets import scan_text_for_secrets


def test_compose_reference_is_not_a_password_but_plaintext_and_defaults_are():
    base='mssql+pyodbc://sa:{}@platform-db:1433/db'
    assert not scan_text_for_secrets(base.format('${MSSQL_SA_PASSWORD}'),ignore_synthetic=False)
    assert scan_text_for_secrets(base.format('ActualCredential987!'),ignore_synthetic=False)
    assert scan_text_for_secrets(base.format('${MSSQL_SA_PASSWORD:-ActualCredential987!}'),ignore_synthetic=False)
