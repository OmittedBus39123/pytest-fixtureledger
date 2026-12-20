import time
import pytest


@pytest.fixture(scope="session")
def catalog():
    time.sleep(0.04)
    return ("red", "blue")


@pytest.fixture
def cart(catalog):
    time.sleep(0.01)
    return list(catalog)


@pytest.mark.parametrize("index", range(8))
def test_cart(cart, index):
    assert cart[index % 2] in ("red", "blue")
