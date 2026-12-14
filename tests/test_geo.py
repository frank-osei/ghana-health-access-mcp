from ghana_health_mcp.geo import haversine_km, is_valid_coordinate


def test_accra_to_kumasi_is_about_200_km():
    # Accra (5.6037, -0.1870) to Kumasi (6.6885, -1.6244), straight line.
    distance = haversine_km(5.6037, -0.1870, 6.6885, -1.6244)
    assert 190 < distance < 210


def test_same_point_is_zero_and_order_does_not_matter():
    assert haversine_km(5.6, -0.19, 5.6, -0.19) == 0
    a = haversine_km(5.6, -0.19, 9.4, -0.84)
    b = haversine_km(9.4, -0.84, 5.6, -0.19)
    assert abs(a - b) < 1e-9


def test_coordinate_validation():
    assert is_valid_coordinate(5.6, -0.19)
    assert not is_valid_coordinate(95, 0)
    assert not is_valid_coordinate(0, 200)
