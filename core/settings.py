import json
import os

SETTINGS_FILE = "settings.json"

DEFAULT_SETTINGS = {
    "theme": "Light",
    "language": "Chinese",
    "default_output_folder": "",
    "editor_save_source": False,
    "editor_use_default": False,
    "editor_default_path": "",
    "extractor_save_source": False,
    "extractor_use_default": False,
    "extractor_default_path": "",
    "gpu_encoder": "CPU"
}

class SettingsManager:
    def __init__(self):
        self._settings = DEFAULT_SETTINGS.copy()
        self.load()

    def load(self):
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, 'r') as f:
                    data = json.load(f)
                    self._settings.update(data)
            except Exception as e:
                print(f"Failed to load settings: {e}")

    def save(self):
        try:
            with open(SETTINGS_FILE, 'w') as f:
                json.dump(self._settings, f, indent=4)
        except Exception as e:
            print(f"Failed to save settings: {e}")

    def get(self, key):
        return self._settings.get(key, DEFAULT_SETTINGS.get(key))

    def set(self, key, value):
        self._settings[key] = value
        self.save()

# Global instance
settings = SettingsManager()
