from tripmate_ai.app import main


def test_main(capsys, monkeypatch):
    monkeypatch.setenv("APP_ENV", "testing")
    main()
    assert capsys.readouterr().out.strip() == "Environment: testing"
