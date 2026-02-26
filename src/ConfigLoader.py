import json
import logging
import threading

logger = logging.getLogger(__name__)


class ConfigLoader:
    _instance = None
    _lock: threading.Lock = threading.Lock()
    
    def __new__(cls, *args, **kwargs):
        raise RuntimeError(
            "Direct instantiation is not allowed. Use ConfigLoader.instance() instead."
        )

    @classmethod
    def instance(cls, config_path: str = None) -> "ConfigLoader":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    if config_path is None:
                        raise ValueError(
                            "config_path must be provided on the first call to ConfigLoader.instance()."
                        )
                    logger.info("Creating ConfigLoader singleton instance.")
                    obj = super().__new__(cls)
                    obj._config_path = config_path
                    obj._config: dict = {}
                    obj._config = obj._load_config()
                    cls._instance = obj
        else:
            if config_path is not None:
                logger.warning(
                    "ConfigLoader is already initialized. "
                    "The provided config_path '%s' will be ignored.",
                    config_path,
                )
        return cls._instance

    def _load_config(self) -> dict:
        with open(self._config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        logger.debug("Config loaded from '%s'.", self._config_path)
        return data

    @property
    def config(self) -> dict:
        return self._config

    def get(self, key: str, default=None):
        return self._config.get(key, default)

    def set_system_prompt(self) -> None:
        path = self._config.get("system_prompt_path")
        if not path:
            raise RuntimeError("Config doesn't have 'system_prompt_path'!")
        with open(path, "r", encoding="utf-8") as f:
            self._config["system_prompt"] = f.read()
        logger.debug("System prompt loaded from '%s'.", path)

    def set_upload_paths(self, upload_file_paths: list[str]) -> None:
        self._config["upload_file_paths"] = upload_file_paths
        logger.debug("Upload paths set: %s", upload_file_paths)

    @classmethod
    def reset(cls) -> None:
        with cls._lock:
            cls._instance = None
        logger.debug("ConfigLoader singleton reset.")