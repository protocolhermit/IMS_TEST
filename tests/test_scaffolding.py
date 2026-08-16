import ims_test


def test_package_version():
    assert hasattr(ims_test, "__version__")
    assert ims_test.__version__ == "0.1.0"
