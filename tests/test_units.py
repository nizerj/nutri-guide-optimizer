import pytest

from nutri_guide.units import convert_to_grams


def test_mass_conversions():
    assert convert_to_grams(250, "g") == 250.0
    assert convert_to_grams(1.5, "kg") == 1500.0
    assert convert_to_grams(1000, "mg") == 1.0
    assert convert_to_grams(1, "oz") == pytest.approx(28.3495, rel=1e-4)
    assert convert_to_grams(1, "lb") == pytest.approx(453.592, rel=1e-4)


def test_volume_conversions_with_density():
    # 1 cup of water = 236.588 ml * 1.0 g/ml
    assert convert_to_grams(1, "cup", density_g_per_ml=1.0) == pytest.approx(236.588, rel=1e-4)
    # 1 cup of rolled oats at 0.38 g/ml ~= 89.9034 g
    assert convert_to_grams(1, "cup", density_g_per_ml=0.38) == pytest.approx(89.9034, rel=1e-4)
    # 1 tbsp olive oil at 0.91 g/ml
    assert convert_to_grams(1, "tbsp", density_g_per_ml=0.91) == pytest.approx(13.456, rel=1e-3)


def test_invalid_unit_and_negative_amount():
    with pytest.raises(ValueError, match="Unsupported unit"):
        convert_to_grams(10, "bushel")
    with pytest.raises(ValueError, match="non-negative"):
        convert_to_grams(-5, "g")
