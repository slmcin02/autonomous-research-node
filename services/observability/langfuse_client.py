class LangfuseClient:
    def trace(self, name: str, payload: dict) -> None:
        # local no-op compatible shim
        _ = (name, payload)
