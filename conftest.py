import functools


# The older tests return True/False (they double as scripts); treat False as a failure.
def pytest_collection_modifyitems(items):
    for item in items:
        fn = item.obj

        @functools.wraps(fn)
        def checked(*args, _fn=fn, **kwargs):
            assert _fn(*args, **kwargs) is not False, f"{_fn.__name__} returned False"

        item.obj = checked
