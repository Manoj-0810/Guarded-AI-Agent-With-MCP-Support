import pytest
import os

def pytest_configure(config):
    config.addinivalue_line('markers', 'integration: requires live DB/Redis')
