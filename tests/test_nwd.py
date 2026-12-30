import pytest

import src as nwd

# recall we are within the repo when running the test

std = {
    "csvdir": "tests/",
    "datefmt": "%Y-%m-%d",
    "born_yr": 1981,
    "retire_age": 67,
    "savepdf": False,
}


@pytest.mark.parametrize(
    "csvname",
    [
        "nwd_example",
        "nwd_example_nosuper",
        "nwd_example_nocash",
        "nwd_example_noshares",
        "nwd_example_noexpend",
        "nwd_example_noincome",
        "nwd_example_nominor",
    ],
)
@pytest.mark.parametrize("anon", [True, False])
def test_simple(csvname, anon):
    cfg = nwd.Config(
        **std,
        csv=csvname + ".csv",
        anon=anon,
    )
    nwd.dashboard(cfg)


@pytest.mark.parametrize("fund", ["VDHG", "VAS"])
@pytest.mark.parametrize("anon", [True, False])
def test_share4(fund, anon):
    cfg = nwd.Config(
        **std,
        csv="nwd_example_share.csv",
        anon=anon,
        layout="share4",
    )
    cfg.share_focus = {"expend_col": "Stake", "fund": fund}
    nwd.dashboard(cfg)


def test_fund_irr():
    import pandas as pd

    from src.main import fund_irr

    # $100 in at the start, worth $110 a year later: 10% p.a.
    data = pd.DataFrame({"Days": [0.0, 1.0], "spend": [100, 0], "val": [100, 110]})
    assert fund_irr(data, "val", "spend") == pytest.approx(0.10, abs=1e-6)

    # plus a $5 dividend at the end: 15% p.a.
    data["div"] = [0, 5]
    assert fund_irr(data, "val", "spend", "div") == pytest.approx(0.15, abs=1e-6)


def test_fund_yield():
    import pandas as pd

    from src.main import fund_yield

    # quarterly $10 dividends on rows with no recorded value; latest value $1000
    data = pd.DataFrame(
        {
            "Days": [0.0, 0.1, 0.35, 0.6, 0.85, 1.1, 1.2],
            "val": [900, 0, 0, 0, 0, 0, 1000],
            "div": [0, 10, 10, 10, 10, 10, 0],
        }
    )
    assert fund_yield(data, "val", "div") == pytest.approx(0.04)


@pytest.mark.parametrize(
    ("divs_2025", "prev_years", "full"),
    [
        (2, True, False),  # 2 of 4 quarterly payments so far: faint
        (4, True, True),  # all 4 received: fully coloured
        (4, False, False),  # no earlier years to compare with: faint
    ],
)
def test_dividend_bar_complete(divs_2025, prev_years, full):
    import matplotlib.pyplot as plt
    import pandas as pd

    from src.main import panel_fund_dividends

    rows = []
    years = [2024, 2025] if prev_years else [2025]
    for yr in years:
        for q in range(4 if yr < 2025 else divs_2025):
            rows.append({"Year": yr, "Days": yr - years[0] + q / 4, "div": 100})
    data = pd.DataFrame(rows)
    cfg = nwd.Config(**std)
    cfg.since_yr, cfg.until_yr = years[0], 2025
    cfg.anon = False

    fig, ax = plt.subplots()
    panel_fund_dividends(cfg, ax, data, "div")
    alpha = {round(p.get_x() + p.get_width() / 2 + years[0] - 0.5): p.get_alpha()
             for p in ax.patches}
    plt.close(fig)
    assert (alpha[2025] == 1.0) == full


def test_expr_expend():
    from src.main import _expr_expend, _expr_expend_count, _expr_expend_price

    assert _expr_expend("10 x 5.5") == 55.0
    assert _expr_expend_count("$10x5.5") == 10
    assert _expr_expend_price("10 x 5.5") == 5.5
    assert _expr_expend(250) == 250
    with pytest.raises(ValueError, match="count x price"):
        _expr_expend("2 x 3 x 4")


def test_fund_annual_returns():
    import pandas as pd

    from src.main import fund_annual_returns

    # 10 units at $100 at the end of 2024; 10 more bought in 2025 at $110,
    # $5/unit dividend in 2025 recorded on a row with no value; ends at $121
    data = pd.DataFrame(
        {
            "Year": [2024, 2025, 2025, 2025],
            "val": [1000, 2200, 0, 2420],
            "units": [10, 20, 20, 20],
            "div": [0, 0, 100, 0],
        }
    )
    cfg = nwd.Config(**std)
    cfg.years_uniq = {2024: True, 2025: True}
    annual = fund_annual_returns(cfg, data, "val", "units", "div")
    assert annual.loc[2025, "growth"] == pytest.approx(0.21)  # $100 -> $121
    assert annual.loc[2025, "yield"] == pytest.approx(0.05)  # $5 on $100
    assert annual.loc[2025, "total"] == pytest.approx(0.26)
