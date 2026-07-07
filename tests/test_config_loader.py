from src.config_loader import load_accounts, load_securities, load_settings
from src.models import Account, Security


def test_load_accounts_returns_dict_keyed_by_id():
    accounts = load_accounts()
    assert "MF_CAMS_01" in accounts
    assert isinstance(accounts["MF_CAMS_01"], Account)
    assert accounts["MF_CAMS_01"].currency == "INR"


def test_load_accounts_includes_all_six():
    accounts = load_accounts()
    expected = {"MF_CAMS_01", "MF_KFIN_01", "RSU_BROKER_01", "ESPP_BROKER_01", "EPF_MAIN", "NPS_TIER1"}
    assert expected.issubset(set(accounts.keys()))


def test_load_accounts_retirement_liquidity():
    accounts = load_accounts()
    assert accounts["EPF_MAIN"].liquidity == "Retirement"
    assert accounts["NPS_TIER1"].liquidity == "Retirement"
    assert accounts["MF_CAMS_01"].liquidity == "Liquid"


def test_load_securities_returns_dict_keyed_by_id():
    securities = load_securities()
    assert "EPF_CORPUS" in securities
    assert isinstance(securities["EPF_CORPUS"], Security)
    assert securities["EPF_CORPUS"].asset_class == "RetirementDebt"


def test_load_securities_includes_real_funds():
    securities = load_securities()
    # User added Tata Small Cap Fund
    assert "TATA_SMALL_CAP_G" in securities
    assert securities["TATA_SMALL_CAP_G"].type == "MutualFund"
    assert securities["TATA_SMALL_CAP_G"].employer_stock is False


def test_load_securities_employer_stock():
    securities = load_securities()
    assert "EMPLOYER_STOCK" in securities
    assert securities["EMPLOYER_STOCK"].employer_stock is True


def test_load_settings_has_target_allocation():
    settings = load_settings()
    assert "target_allocation" in settings
    assert "IndiaEquity" in settings["target_allocation"]
    total = sum(settings["target_allocation"].values())
    assert abs(total - 1.0) < 0.001


def test_load_settings_has_tax_rules():
    settings = load_settings()
    assert "tax_rules" in settings
    assert settings["tax_rules"]["equity_stcg_months"] == 12


def test_load_settings_has_fx_rates():
    settings = load_settings()
    assert "fx_rates" in settings


def test_load_settings_has_manual_prices():
    settings = load_settings()
    assert "manual_prices" in settings
    assert "EMPLOYER_STOCK" in settings["manual_prices"]
    assert settings["manual_prices"]["EMPLOYER_STOCK"]["price_usd"] == 212
