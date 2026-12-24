from vol_surface.app.main import parse_args


def test_demo_is_off_by_default() -> None:
    assert parse_args([]).demo is False


def test_demo_flag() -> None:
    assert parse_args(["--demo"]).demo is True
