import pytest

from rekpi.generate import generate
from rekpi.warehouse import build


@pytest.fixture(scope="session")
def con():
    generate()
    connection = build()
    yield connection
    connection.close()
