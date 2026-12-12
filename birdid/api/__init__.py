"""Keep storage imports independent of application startup."""
__all__ = ["app"]


def __getattr__(name):
    if name == "app":
        from .main import app
        return app
    raise AttributeError(name)
